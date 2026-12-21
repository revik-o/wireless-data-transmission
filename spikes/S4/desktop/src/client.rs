use futures::Stream;
use tokio::sync::mpsc;
use tokio_stream::wrappers::ReceiverStream;
use zbus::Connection;
use zbus::OwnedObjectPath;
use zbus::fdo::{DBusProxy, IntrospectableProxy};

use crate::error::TelephonyError;
use crate::event::TelephonyEvent;
use crate::names::{MANAGER_PATH, SERVICE_NAME};
use crate::proxy::{TelephonyCallProxy, list_modem_paths};
use crate::service_owner::current_owner;
use crate::watcher;

const EVENT_QUEUE_CAPACITY: usize = 256;

#[derive(Clone)]
pub struct TelephonyClient {
    connection: Connection,
}

impl TelephonyClient {
    pub async fn connect(bus_address: &str) -> Result<Self, TelephonyError> {
        let connection = zbus::connection::Builder::address(bus_address)
            .build()
            .await?;
        Ok(Self { connection })
    }

    pub async fn connect_session() -> Result<Self, TelephonyError> {
        let connection = Connection::session().await?;
        Ok(Self { connection })
    }

    pub fn subscribe(&self) -> impl Stream<Item = TelephonyEvent> + Unpin + use<> {
        let (sender, receiver) = mpsc::channel(EVENT_QUEUE_CAPACITY);
        tokio::spawn(watcher::run(self.connection.clone(), sender));
        ReceiverStream::new(receiver)
    }

    pub async fn service_owner(&self) -> Result<Option<String>, TelephonyError> {
        let bus = DBusProxy::new(&self.connection).await?;
        Ok(current_owner(&bus).await?)
    }

    pub async fn audio_gateway_paths(&self) -> Result<Vec<OwnedObjectPath>, TelephonyError> {
        Ok(list_modem_paths(&self.connection).await?)
    }

    pub async fn introspect_manager(&self) -> Result<String, TelephonyError> {
        let introspectable = IntrospectableProxy::builder(&self.connection)
            .destination(SERVICE_NAME)
            .path(MANAGER_PATH)
            .build()
            .await?;
        Ok(introspectable
            .introspect()
            .await
            .map_err(zbus::Error::from)?)
    }

    pub async fn answer(&self, call: &OwnedObjectPath) -> Result<(), TelephonyError> {
        self.call_proxy(call)
            .await?
            .answer()
            .await
            .map_err(TelephonyError::from_call_failure)
    }

    pub async fn hang_up(&self, call: &OwnedObjectPath) -> Result<(), TelephonyError> {
        self.call_proxy(call)
            .await?
            .hangup()
            .await
            .map_err(TelephonyError::from_call_failure)
    }

    async fn call_proxy(
        &self,
        call: &OwnedObjectPath,
    ) -> Result<TelephonyCallProxy<'static>, TelephonyError> {
        Ok(TelephonyCallProxy::builder(&self.connection)
            .path(call.clone())
            .build()
            .await?)
    }
}
