use futures::StreamExt;
use tokio::sync::mpsc;
use zbus::fdo::{DBusProxy, ManagedObjects, ObjectManagerProxy};
use zbus::match_rule::MatchRule;
use zbus::message::Type as MessageType;
use zbus::{Connection, MessageStream};

use crate::event::TelephonyEvent;
use crate::names::{CALL_INTERFACE, MANAGER_PATH, SERVICE_NAME};
use crate::observation::Observation;
use crate::owner_decision::{OwnerChange, classify_owner_change, snapshot_failure_is_harmless};
use crate::proxy::list_modem_paths;
use crate::service_owner::current_owner;
use crate::tracker::Tracker;

pub(crate) async fn run(connection: Connection, sender: mpsc::Sender<TelephonyEvent>) {
    if let Err(failure) = watch(&connection, &sender).await {
        let _ = sender
            .send(TelephonyEvent::WatcherFailed {
                reason: failure.to_string(),
            })
            .await;
    }
}

async fn watch(connection: &Connection, sender: &mpsc::Sender<TelephonyEvent>) -> zbus::Result<()> {
    let bus = DBusProxy::new(connection).await?;
    let mut owner_changes = bus
        .receive_name_owner_changed_with_args(&[(0, SERVICE_NAME)])
        .await?;
    let rule = MatchRule::builder()
        .msg_type(MessageType::Signal)
        .path_namespace(MANAGER_PATH)
        .build()?;
    let mut signals = MessageStream::for_match_rule(rule, connection, None).await?;
    let mut tracker = Tracker::default();
    let mut owner = current_owner(&bus).await?;
    if let Some(announced) = &owner
        && !announce_service(connection, &bus, announced, sender, &mut tracker).await?
    {
        return Ok(());
    }
    loop {
        tokio::select! {
            () = sender.closed() => return Ok(()),
            change = owner_changes.next() => {
                let Some(change) = change else { return Ok(()) };
                let arguments = change.args()?;
                let old_owner = arguments.old_owner().as_ref().map(ToString::to_string);
                let new_owner = arguments.new_owner().as_ref().map(ToString::to_string);
                let decision = classify_owner_change(
                    owner.as_deref(),
                    old_owner.as_deref(),
                    new_owner.as_deref(),
                );
                if matches!(decision, OwnerChange::Disappeared | OwnerChange::Replaced) {
                    tracker.reset();
                    if sender.send(TelephonyEvent::ServiceGone).await.is_err() {
                        return Ok(());
                    }
                }
                if decision != OwnerChange::Ignore {
                    owner = new_owner;
                }
                if matches!(decision, OwnerChange::Appeared | OwnerChange::Replaced)
                    && let Some(announced) = &owner
                    && !announce_service(connection, &bus, announced, sender, &mut tracker).await?
                {
                    return Ok(());
                }
            }
            message = signals.next() => {
                let Some(message) = message else { return Ok(()) };
                let message = message?;
                let from_owner = owner.as_deref().is_some_and(|unique_name| {
                    message.header().sender().map(|sender_name| sender_name.as_str())
                        == Some(unique_name)
                });
                if !from_owner {
                    continue;
                }
                let Some(observation) = Observation::from_signal(&message) else { continue };
                for event in tracker.apply(observation) {
                    if sender.send(event).await.is_err() {
                        return Ok(());
                    }
                }
            }
        }
    }
}

async fn announce_service(
    connection: &Connection,
    bus: &DBusProxy<'_>,
    announced_owner: &str,
    sender: &mpsc::Sender<TelephonyEvent>,
    tracker: &mut Tracker,
) -> zbus::Result<bool> {
    if sender.send(TelephonyEvent::ServiceAppeared).await.is_err() {
        return Ok(false);
    }
    let observations = match snapshot(connection).await {
        Ok(observations) => observations,
        Err(failure) => {
            let current = current_owner(bus).await?;
            if snapshot_failure_is_harmless(announced_owner, current.as_deref()) {
                return Ok(true);
            }
            return Err(failure);
        }
    };
    for observation in observations {
        for event in tracker.apply(observation) {
            if sender.send(event).await.is_err() {
                return Ok(false);
            }
        }
    }
    Ok(true)
}

async fn snapshot(connection: &Connection) -> zbus::Result<Vec<Observation>> {
    let mut observations = Vec::new();
    for modem_path in list_modem_paths(connection).await? {
        let objects: ManagedObjects = ObjectManagerProxy::builder(connection)
            .destination(SERVICE_NAME)
            .path(modem_path.clone())
            .build()
            .await?
            .get_managed_objects()
            .await?;
        observations.push(Observation::ModemAdded {
            path: modem_path.clone(),
        });
        for (object_path, interfaces) in objects {
            if !interfaces
                .keys()
                .any(|name| name.as_str() == CALL_INTERFACE)
            {
                continue;
            }
            observations.push(Observation::InterfacesAdded {
                path: object_path,
                interfaces: interfaces
                    .into_iter()
                    .map(|(name, properties)| (name.to_string(), properties))
                    .collect(),
            });
        }
    }
    Ok(observations)
}
