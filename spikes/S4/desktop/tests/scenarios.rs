mod support;

use support::{Scenario, expect_initial_state, expect_no_event, next_event};
use wdt_spike_s4_telephony::mock::InvalidStateErrorStyle;
use wdt_spike_s4_telephony::{CallState, TelephonyError, TelephonyEvent};

const CALLER_NUMBER: &str = "+380501234567";

#[tokio::test(flavor = "multi_thread")]
async fn private_bus_is_a_separate_daemon_that_does_not_carry_the_session_service() {
    let scenario = Scenario::start().await;
    let session_address = std::env::var("DBUS_SESSION_BUS_ADDRESS").unwrap_or_default();
    assert_ne!(scenario.bus.address(), session_address);
    assert!(scenario.bus.address().contains("wdt-s4-bus-"));
    assert_eq!(
        scenario.client.service_owner().await.expect("owner query"),
        None
    );
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    assert!(
        scenario
            .client
            .service_owner()
            .await
            .expect("owner query")
            .is_some()
    );
    mock.shut_down().await.expect("shut down mock");
    let stopped = scenario.bus.stop().await;
    assert!(!std::path::Path::new(&format!("/proc/{stopped}")).exists());
}

#[tokio::test(flavor = "multi_thread")]
async fn service_appearing_after_the_client_started_is_reported() {
    let scenario = Scenario::start().await;
    let mut events = scenario.client.subscribe();
    expect_no_event(&mut events).await;
    let _mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::ServiceAppeared
    );
}

#[tokio::test(flavor = "multi_thread")]
async fn incoming_call_is_reported_once_with_number_and_state() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let mut events = scenario.client.subscribe();
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::ServiceAppeared
    );
    let audio_gateway = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add audio gateway");
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::AudioGatewayAdded {
            path: audio_gateway.clone()
        }
    );
    let call = mock
        .add_call(&audio_gateway, "call0", CallState::Incoming, CALLER_NUMBER)
        .await
        .expect("add call");
    let TelephonyEvent::CallAdded { call: snapshot } = next_event(&mut events).await else {
        panic!("expected CallAdded as the next event, a duplicate gateway event would fail here");
    };
    assert_eq!(snapshot.path, call);
    assert_eq!(snapshot.state, CallState::Incoming);
    assert_eq!(snapshot.line_identification, CALLER_NUMBER);
}

#[tokio::test(flavor = "multi_thread")]
async fn state_change_by_the_phone_is_reported() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let audio_gateway = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add audio gateway");
    let call = mock
        .add_call(&audio_gateway, "call0", CallState::Active, CALLER_NUMBER)
        .await
        .expect("add call");
    let mut events = scenario.client.subscribe();
    expect_initial_state(&mut events, &audio_gateway, &call).await;
    mock.set_call_state(&call, CallState::Held)
        .await
        .expect("change state");
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::CallStateChanged {
            path: call,
            state: CallState::Held
        }
    );
}

#[tokio::test(flavor = "multi_thread")]
async fn subscribing_after_the_service_filled_up_replays_the_current_state() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let audio_gateway = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add audio gateway");
    let call = mock
        .add_call(&audio_gateway, "call0", CallState::Incoming, CALLER_NUMBER)
        .await
        .expect("add call");
    let mut events = scenario.client.subscribe();
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::ServiceAppeared
    );
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::AudioGatewayAdded {
            path: audio_gateway
        }
    );
    let TelephonyEvent::CallAdded { call: snapshot } = next_event(&mut events).await else {
        panic!("expected CallAdded");
    };
    assert_eq!(snapshot.path, call);
    assert_eq!(snapshot.state, CallState::Incoming);
    assert_eq!(snapshot.line_identification, CALLER_NUMBER);
    expect_no_event(&mut events).await;
}

#[tokio::test(flavor = "multi_thread")]
async fn answer_moves_the_call_to_active() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let audio_gateway = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add audio gateway");
    let call = mock
        .add_call(&audio_gateway, "call0", CallState::Incoming, CALLER_NUMBER)
        .await
        .expect("add call");
    let mut events = scenario.client.subscribe();
    expect_initial_state(&mut events, &audio_gateway, &call).await;
    scenario.client.answer(&call).await.expect("answer");
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::CallStateChanged {
            path: call,
            state: CallState::Active
        }
    );
}

async fn answering_an_active_call_fails_with_invalid_state(style: InvalidStateErrorStyle) {
    let scenario = Scenario::start().await;
    let mock = scenario.start_mock(style).await;
    let audio_gateway = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add audio gateway");
    let call = mock
        .add_call(&audio_gateway, "call0", CallState::Incoming, CALLER_NUMBER)
        .await
        .expect("add call");
    scenario.client.answer(&call).await.expect("first answer");
    let second = scenario.client.answer(&call).await;
    assert!(
        matches!(second, Err(TelephonyError::InvalidState)),
        "second answer gave {second:?}"
    );
}

#[tokio::test(flavor = "multi_thread")]
async fn answering_an_active_call_fails_with_invalid_state_when_the_error_has_its_own_name() {
    answering_an_active_call_fails_with_invalid_state(InvalidStateErrorStyle::NamedError).await;
}

#[tokio::test(flavor = "multi_thread")]
async fn answering_an_active_call_fails_with_invalid_state_when_failed_carries_the_text() {
    answering_an_active_call_fails_with_invalid_state(InvalidStateErrorStyle::FailedWithText).await;
}

#[tokio::test(flavor = "multi_thread")]
async fn a_bus_failure_is_not_mistaken_for_invalid_state() {
    let scenario = Scenario::start().await;
    let _mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let missing_call =
        zbus::OwnedObjectPath::try_from("/org/pipewire/Telephony/ag9/call9").expect("valid path");
    let outcome = scenario.client.answer(&missing_call).await;
    assert!(
        matches!(outcome, Err(TelephonyError::Bus(_))),
        "answer on a missing call gave {outcome:?}"
    );
}

#[tokio::test(flavor = "multi_thread")]
async fn hang_up_ends_and_removes_the_call() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let audio_gateway = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add audio gateway");
    let call = mock
        .add_call(&audio_gateway, "call0", CallState::Incoming, CALLER_NUMBER)
        .await
        .expect("add call");
    let mut events = scenario.client.subscribe();
    expect_initial_state(&mut events, &audio_gateway, &call).await;
    scenario.client.hang_up(&call).await.expect("hang up");
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::CallStateChanged {
            path: call.clone(),
            state: CallState::Disconnected
        }
    );
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::CallRemoved { path: call }
    );
    mock.remove_audio_gateway(&audio_gateway)
        .await
        .expect("remove gateway after its call hung up");
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::AudioGatewayRemoved {
            path: audio_gateway
        }
    );
}

#[tokio::test(flavor = "multi_thread")]
async fn audio_gateway_removal_reports_its_calls_then_itself() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let audio_gateway = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add audio gateway");
    let call = mock
        .add_call(&audio_gateway, "call0", CallState::Active, CALLER_NUMBER)
        .await
        .expect("add call");
    let mut events = scenario.client.subscribe();
    expect_initial_state(&mut events, &audio_gateway, &call).await;
    mock.remove_audio_gateway(&audio_gateway)
        .await
        .expect("remove audio gateway");
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::CallRemoved { path: call }
    );
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::AudioGatewayRemoved {
            path: audio_gateway
        }
    );
    expect_no_event(&mut events).await;
}

#[tokio::test(flavor = "multi_thread")]
async fn service_disappearing_is_reported_and_its_return_is_reported_again() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let mut events = scenario.client.subscribe();
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::ServiceAppeared
    );
    mock.shut_down().await.expect("shut down mock");
    assert_eq!(next_event(&mut events).await, TelephonyEvent::ServiceGone);
    expect_no_event(&mut events).await;
    let returned = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::ServiceAppeared
    );
    returned.shut_down().await.expect("shut down mock");
    assert_eq!(next_event(&mut events).await, TelephonyEvent::ServiceGone);
}

#[tokio::test(flavor = "multi_thread")]
async fn listing_modems_uses_the_dictionary_shape_of_the_real_service() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let first = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add first gateway");
    let second = mock
        .add_audio_gateway("ag1", "11:22:33:44:55:66")
        .await
        .expect("add second gateway");
    assert_eq!(
        scenario
            .client
            .audio_gateway_paths()
            .await
            .expect("list modems"),
        vec![first, second]
    );
    let introspection = scenario
        .client
        .introspect_manager()
        .await
        .expect("introspect manager");
    let interface_names = wdt_spike_s4_telephony::introspection::interface_names(&introspection);
    assert!(interface_names.contains(&"org.ofono.Manager".to_owned()));
    assert!(interface_names.contains(&"org.freedesktop.DBus.ObjectManager".to_owned()));
    assert!(
        introspection.contains("a{oa{sv}}"),
        "GetModems must be a dictionary like the PipeWire 1.4.2 service: {introspection}"
    );
    assert!(
        !introspection.contains("a(oa{sv})"),
        "GetModems must not be the ofono array of structures: {introspection}"
    );
}
