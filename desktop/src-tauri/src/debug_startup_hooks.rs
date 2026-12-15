use std::time::Duration;

use crate::NodeStartBehavior;

#[derive(Clone, Debug, PartialEq, Eq, bon::Builder)]
pub struct DebugStartupHooks {
    #[builder(default)]
    node_start_behavior: NodeStartBehavior,
    #[builder(default = DebugStartupHooks::PRODUCTION_WATCHDOG_TIMEOUT)]
    watchdog_timeout: Duration,
    #[builder(default)]
    window_creation_delay: Duration,
}

impl DebugStartupHooks {
    pub const NODE_START_VARIABLE: &'static str = "WDT_DEBUG_NODE_START";
    pub const WATCHDOG_MILLISECONDS_VARIABLE: &'static str = "WDT_DEBUG_WATCHDOG_MILLISECONDS";
    pub const WINDOW_DELAY_MILLISECONDS_VARIABLE: &'static str = "WDT_DEBUG_WINDOW_DELAY_MILLISECONDS";
    pub const PRODUCTION_WATCHDOG_TIMEOUT: Duration = Duration::from_secs(20);

    #[cfg(test)]
    pub fn production() -> Self {
        Self::builder().build()
    }

    pub fn from_process_environment() -> Self {
        Self::read(&process_environment_value)
    }

    pub fn read(environment_value: &dyn Fn(&str) -> Option<String>) -> Self {
        let node_start_behavior = environment_value(Self::NODE_START_VARIABLE)
            .and_then(|text| {
                let parsed = NodeStartBehavior::parse(&text);
                if parsed.is_none() {
                    tracing::warn!(text, "ignoring an unreadable debug node start setting");
                }
                parsed
            })
            .unwrap_or_default();
        let watchdog_timeout = environment_value(Self::WATCHDOG_MILLISECONDS_VARIABLE)
            .and_then(|text| text.parse::<u64>().ok())
            .map_or(Self::PRODUCTION_WATCHDOG_TIMEOUT, Duration::from_millis);
        let window_creation_delay = environment_value(Self::WINDOW_DELAY_MILLISECONDS_VARIABLE)
            .and_then(|text| text.parse::<u64>().ok())
            .map_or(Duration::ZERO, Duration::from_millis);
        Self::builder()
            .node_start_behavior(node_start_behavior)
            .watchdog_timeout(watchdog_timeout)
            .window_creation_delay(window_creation_delay)
            .build()
    }

    pub fn node_start_behavior(&self) -> &NodeStartBehavior {
        &self.node_start_behavior
    }

    pub fn watchdog_timeout(&self) -> Duration {
        self.watchdog_timeout
    }

    #[cfg(test)]
    pub fn window_creation_delay(&self) -> Duration {
        self.window_creation_delay
    }

    pub fn wait_before_window_creation(&self) {
        std::thread::sleep(self.window_creation_delay);
    }
}

#[cfg(debug_assertions)]
fn process_environment_value(name: &str) -> Option<String> {
    std::env::var(name).ok()
}

#[cfg(not(debug_assertions))]
fn process_environment_value(_name: &str) -> Option<String> {
    None
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;
    use std::time::Duration;

    use super::DebugStartupHooks;
    use crate::NodeStartBehavior;

    fn hooks_from(pairs: &[(&str, &str)]) -> DebugStartupHooks {
        let variables: HashMap<String, String> = pairs
            .iter()
            .map(|(name, value)| ((*name).to_owned(), (*value).to_owned()))
            .collect();
        DebugStartupHooks::read(&|name| variables.get(name).cloned())
    }

    #[test]
    fn without_variables_the_hooks_equal_production() {
        assert_eq!(hooks_from(&[]), DebugStartupHooks::production());
        assert_eq!(
            DebugStartupHooks::production().watchdog_timeout(),
            Duration::from_secs(20)
        );
    }

    #[test]
    fn the_variables_set_the_node_behavior_and_the_watchdog_timeout() {
        let hooks = hooks_from(&[
            ("WDT_DEBUG_NODE_START", "fail:nodeStartFailed"),
            ("WDT_DEBUG_WATCHDOG_MILLISECONDS", "750"),
        ]);

        assert_eq!(
            hooks.node_start_behavior(),
            &NodeStartBehavior::FailsWith("nodeStartFailed".to_owned())
        );
        assert_eq!(hooks.watchdog_timeout(), Duration::from_millis(750));
    }

    #[test]
    fn unreadable_values_fall_back_to_production() {
        let hooks = hooks_from(&[
            ("WDT_DEBUG_NODE_START", "banana"),
            ("WDT_DEBUG_WATCHDOG_MILLISECONDS", "soon"),
        ]);

        assert_eq!(hooks, DebugStartupHooks::production());
    }

    #[test]
    fn the_window_creation_delay_is_read_in_milliseconds_and_defaults_to_none() {
        let delayed = hooks_from(&[("WDT_DEBUG_WINDOW_DELAY_MILLISECONDS", "300")]);

        assert_eq!(delayed.window_creation_delay(), Duration::from_millis(300));
        assert_eq!(hooks_from(&[]).window_creation_delay(), Duration::ZERO);
        assert_eq!(
            hooks_from(&[("WDT_DEBUG_WINDOW_DELAY_MILLISECONDS", "later")]).window_creation_delay(),
            Duration::ZERO
        );
    }

    #[test]
    fn waiting_before_window_creation_lasts_at_least_the_delay() {
        let hooks = DebugStartupHooks::builder()
            .window_creation_delay(Duration::from_millis(30))
            .build();
        let started = std::time::Instant::now();

        hooks.wait_before_window_creation();

        assert!(started.elapsed() >= Duration::from_millis(30));
    }

    #[cfg(debug_assertions)]
    #[test]
    fn the_process_environment_is_read_in_debug_builds() {
        assert_eq!(
            DebugStartupHooks::from_process_environment().watchdog_timeout(),
            Duration::from_secs(20)
        );
    }
}
