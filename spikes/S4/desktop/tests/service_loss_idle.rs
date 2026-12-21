mod support;

use std::time::Duration;

use support::{Scenario, expect_initial_state, expect_no_event, next_event};
use wdt_spike_s4_telephony::mock::InvalidStateErrorStyle;
use wdt_spike_s4_telephony::{CallState, TelephonyEvent};

const IDLE_WINDOW: Duration = Duration::from_secs(2);
const CLOCK_TICKS_PER_SECOND: u64 = 100;
const MAXIMUM_IDLE_CPU_TICKS: u64 = CLOCK_TICKS_PER_SECOND / 5;

fn process_cpu_ticks() -> u64 {
    let statistics = std::fs::read_to_string("/proc/self/stat").expect("read process statistics");
    let after_name = statistics
        .rsplit_once(')')
        .expect("process name terminator")
        .1;
    let fields: Vec<&str> = after_name.split_whitespace().collect();
    let user: u64 = fields[11].parse().expect("user ticks");
    let system: u64 = fields[12].parse().expect("system ticks");
    user + system
}

#[tokio::test(flavor = "multi_thread")]
async fn watcher_stays_idle_after_the_service_is_gone() {
    let scenario = Scenario::start().await;
    let mock = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    let audio_gateway = mock
        .add_audio_gateway("ag0", "AA:BB:CC:DD:EE:FF")
        .await
        .expect("add audio gateway");
    let call = mock
        .add_call(&audio_gateway, "call0", CallState::Active, "+380501234567")
        .await
        .expect("add call");
    let mut events = scenario.client.subscribe();
    expect_initial_state(&mut events, &audio_gateway, &call).await;
    mock.shut_down().await.expect("shut down mock");
    assert_eq!(next_event(&mut events).await, TelephonyEvent::ServiceGone);

    let ticks_before = process_cpu_ticks();
    expect_no_event(&mut events).await;
    tokio::time::sleep(IDLE_WINDOW).await;
    let ticks_used = process_cpu_ticks() - ticks_before;

    assert!(
        ticks_used <= MAXIMUM_IDLE_CPU_TICKS,
        "used {ticks_used} ticks (limit {MAXIMUM_IDLE_CPU_TICKS}, {CLOCK_TICKS_PER_SECOND} per second) while idle for {IDLE_WINDOW:?}"
    );
    let returned = scenario
        .start_mock(InvalidStateErrorStyle::NamedError)
        .await;
    assert_eq!(
        next_event(&mut events).await,
        TelephonyEvent::ServiceAppeared
    );
    returned.shut_down().await.expect("shut down mock");
    let stopped = scenario.bus.stop().await;
    assert!(!std::path::Path::new(&format!("/proc/{stopped}")).exists());
}
