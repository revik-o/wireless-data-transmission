mod support;

use support::{PrivateSession, mounts_left_under, session_leftovers};

const FORBIDDEN_VARIABLES: [&str; 6] = [
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "WAYLAND_SOCKET",
    "SESSION_MANAGER",
    "XAUTHORITY",
    "XDG_DATA_DIRS",
];

fn output_of(session: &PrivateSession, program: &str, arguments: &[&str]) -> String {
    let output = session.command(program).args(arguments).output().unwrap();
    assert!(output.status.success());
    String::from_utf8_lossy(&output.stdout).into_owned()
}

#[test]
fn a_child_never_sees_the_display_or_session_variables_of_the_caller() {
    let session = PrivateSession::start();

    let environment = output_of(&session, "env", &[]);

    assert!(
        environment.contains("XDG_RUNTIME_DIR="),
        "the private runtime directory is set"
    );
    for forbidden in FORBIDDEN_VARIABLES {
        assert!(
            !environment
                .lines()
                .any(|line| line.starts_with(&format!("{forbidden}="))),
            "{forbidden} reached the child"
        );
    }
}

#[test]
fn a_child_sees_only_the_private_bus() {
    let session = PrivateSession::start();

    let environment = output_of(&session, "env", &[]);

    let session_bus_line = format!("DBUS_SESSION_BUS_ADDRESS={}", session.bus_address());
    assert_eq!(
        environment
            .lines()
            .filter(|line| line.starts_with("DBUS_SESSION_BUS_ADDRESS="))
            .collect::<Vec<_>>(),
        [session_bus_line.as_str()]
    );
}

#[test]
fn a_child_cannot_write_a_core_dump() {
    let session = PrivateSession::start();

    let limit = output_of(&session, "sh", &["-c", "ulimit -c"]);

    assert_eq!(limit.trim(), "0");
}

#[test]
fn dropping_a_session_stops_activated_services_and_unmounts_and_removes_the_runtime_folder() {
    let session = PrivateSession::start();
    let bus_address = session.bus_address().to_owned();
    let runtime_directory = session.runtime_directory().to_path_buf();

    let ping = session
        .command("busctl")
        .args([
            "--user",
            "call",
            "org.freedesktop.portal.Documents",
            "/org/freedesktop/portal/documents",
            "org.freedesktop.DBus.Peer",
            "Ping",
        ])
        .output()
        .unwrap();
    assert!(
        ping.status.success(),
        "{}",
        String::from_utf8_lossy(&ping.stderr)
    );
    assert!(
        !session_leftovers(&bus_address, &runtime_directory).is_empty(),
        "the activated service must be running before the drop"
    );

    drop(session);

    assert_eq!(
        session_leftovers(&bus_address, &runtime_directory),
        Vec::<u32>::new()
    );
    assert!(mounts_left_under(&runtime_directory).is_empty());
    assert!(!runtime_directory.exists());
}
