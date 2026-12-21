use std::time::Duration;

use futures::{Stream, StreamExt};
use wdt_spike_s4_telephony::mock::{InvalidStateErrorStyle, MockTelephonyService};
use wdt_spike_s4_telephony::{TelephonyClient, TelephonyEvent};
use zbus::OwnedObjectPath;

use super::PrivateBus;

const EVENT_TIMEOUT: Duration = Duration::from_secs(5);
const QUIET_PERIOD: Duration = Duration::from_millis(400);

pub struct Scenario {
    pub bus: PrivateBus,
    pub client: TelephonyClient,
}

impl Scenario {
    pub async fn start() -> Self {
        let bus = PrivateBus::start().await;
        let client = TelephonyClient::connect(bus.address())
            .await
            .expect("connect client to the private bus");
        Self { bus, client }
    }

    pub async fn start_mock(&self, style: InvalidStateErrorStyle) -> MockTelephonyService {
        MockTelephonyService::start(self.bus.address(), style)
            .await
            .expect("start mock service")
    }
}

pub async fn next_event(
    stream: &mut (impl Stream<Item = TelephonyEvent> + Unpin),
) -> TelephonyEvent {
    tokio::time::timeout(EVENT_TIMEOUT, stream.next())
        .await
        .expect("an event arrived in time")
        .expect("the stream stayed open")
}

pub async fn expect_no_event(stream: &mut (impl Stream<Item = TelephonyEvent> + Unpin)) {
    let outcome = tokio::time::timeout(QUIET_PERIOD, stream.next()).await;
    assert!(outcome.is_err(), "unexpected event: {outcome:?}");
}

pub async fn expect_initial_state(
    stream: &mut (impl Stream<Item = TelephonyEvent> + Unpin),
    audio_gateway: &OwnedObjectPath,
    call: &OwnedObjectPath,
) {
    assert_eq!(next_event(stream).await, TelephonyEvent::ServiceAppeared);
    assert_eq!(
        next_event(stream).await,
        TelephonyEvent::AudioGatewayAdded {
            path: audio_gateway.clone()
        }
    );
    let TelephonyEvent::CallAdded { call: snapshot } = next_event(stream).await else {
        panic!("expected CallAdded after the gateway");
    };
    assert_eq!(&snapshot.path, call);
}
