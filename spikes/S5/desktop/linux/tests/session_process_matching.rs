mod support;

use std::path::Path;

use support::{command_line_names_runtime_directory, process_belongs_to_session};

const ADDRESS: &str = "unix:path=/tmp/s5-runtime.1/bus";
const RUNTIME_DIRECTORY: &str = "/tmp/s5-runtime.1";

fn entries(items: &[&str]) -> Vec<u8> {
    items.join("\0").into_bytes()
}

fn belongs(environment: &[&str], command_line: &[&str]) -> bool {
    process_belongs_to_session(
        &entries(environment),
        &entries(command_line),
        ADDRESS,
        Path::new(RUNTIME_DIRECTORY),
    )
}

#[test]
fn matches_the_exact_bus_address() {
    assert!(belongs(
        &["DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/s5-runtime.1/bus"],
        &[]
    ));
}

#[test]
fn matches_a_bus_address_followed_by_a_guid() {
    assert!(belongs(
        &["DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/s5-runtime.1/bus,guid=0123abcd"],
        &[]
    ));
}

#[test]
fn matches_a_process_that_only_has_the_starter_address() {
    assert!(belongs(
        &["DBUS_STARTER_ADDRESS=unix:path=/tmp/s5-runtime.1/bus,guid=0123abcd"],
        &[]
    ));
}

#[test]
fn rejects_another_bus_address_sharing_a_prefix() {
    assert!(!belongs(
        &[
            "DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/s5-runtime.1/bus2",
            "DBUS_STARTER_ADDRESS=unix:path=/tmp/s5-runtime.10/bus,guid=0123abcd"
        ],
        &[]
    ));
}

#[test]
fn matches_a_command_line_inside_the_runtime_directory_and_the_exact_path() {
    assert!(belongs(
        &[],
        &["fusermount3", "-u", "/tmp/s5-runtime.1/mount"]
    ));
    assert!(belongs(&[], &["tool", "--folder=/tmp/s5-runtime.1/data"]));
    assert!(belongs(&[], &["tool", "/tmp/s5-runtime.1"]));
}

#[test]
fn rejects_a_runtime_path_sharing_a_prefix() {
    assert!(!belongs(&[], &["tool", "/tmp/s5-runtime.10/mount"]));
    assert!(!belongs(&[], &["tool", "--folder=/tmp/s5-runtime.1x"]));
}

#[test]
fn rejects_an_empty_relative_or_root_runtime_directory() {
    for unsafe_directory in ["", "/", "relative/path", "tmp"] {
        assert!(!command_line_names_runtime_directory(
            b"tool\0/tmp/anything\0/",
            Path::new(unsafe_directory)
        ));
    }
}
