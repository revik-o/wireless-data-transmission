const BUS_VARIABLE_NAMES: [&str; 2] = ["DBUS_SESSION_BUS_ADDRESS", "DBUS_STARTER_ADDRESS"];

pub fn environment_belongs_to_bus(environment: &[u8], bus_address: &str) -> bool {
    environment
        .split(|byte| *byte == 0)
        .filter_map(|entry| std::str::from_utf8(entry).ok())
        .any(|entry| {
            BUS_VARIABLE_NAMES.iter().any(|name| {
                entry
                    .strip_prefix(name)
                    .and_then(|rest| rest.strip_prefix('='))
                    .and_then(|value| value.strip_prefix(bus_address))
                    .is_some_and(|remainder| remainder.is_empty() || remainder.starts_with(','))
            })
        })
}

#[cfg(test)]
mod tests {
    use super::environment_belongs_to_bus;

    const ADDRESS: &str = "unix:path=/tmp/s5-runtime.1/bus";

    fn environment(entries: &[&str]) -> Vec<u8> {
        entries.join("\0").into_bytes()
    }

    #[test]
    fn matches_the_session_variable_with_the_exact_address() {
        let entries = environment(&[
            "HOME=/x",
            "DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/s5-runtime.1/bus",
        ]);

        assert!(environment_belongs_to_bus(&entries, ADDRESS));
    }

    #[test]
    fn matches_an_address_followed_by_a_guid_as_activated_services_receive_theirs() {
        let entries = environment(&[
            "DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/s5-runtime.1/bus,guid=0123abcd",
        ]);

        assert!(environment_belongs_to_bus(&entries, ADDRESS));
    }

    #[test]
    fn matches_the_starter_address_variable() {
        let entries =
            environment(&["DBUS_STARTER_ADDRESS=unix:path=/tmp/s5-runtime.1/bus,guid=0123abcd"]);

        assert!(environment_belongs_to_bus(&entries, ADDRESS));
    }

    #[test]
    fn rejects_another_bus_whose_path_only_starts_with_the_same_text() {
        let entries = environment(&["DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/s5-runtime.1/bus2"]);

        assert!(!environment_belongs_to_bus(&entries, ADDRESS));
    }

    #[test]
    fn rejects_unrelated_variables_and_the_owner_bus() {
        let entries = environment(&[
            "SOME_OTHER=unix:path=/tmp/s5-runtime.1/bus",
            "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus",
        ]);

        assert!(!environment_belongs_to_bus(&entries, ADDRESS));
    }
}
