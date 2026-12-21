mod support;

use std::os::unix::ffi::OsStrExt;
use std::process::{Child, Stdio};

use support::{PrivateSession, wait_until};
use wdt_spike_s5_linux::delivery_record::{DeliveryRecordFile, DeliverySource};

const STUB: &str = env!("CARGO_BIN_EXE_wdt-desktop");

struct Fixture {
    session: PrivateSession,
    data_home: std::path::PathBuf,
}

impl Fixture {
    fn start() -> Self {
        let session = PrivateSession::start();
        let data_home = session.configuration_directory().join("stub-data");
        std::fs::create_dir_all(&data_home).unwrap();
        Self { session, data_home }
    }

    fn records(&self) -> Vec<wdt_spike_s5_linux::delivery_record::DeliveryRecord> {
        DeliveryRecordFile::in_data_home(&self.data_home)
            .read_all()
            .unwrap()
    }

    fn send(&self, arguments: &[&std::ffi::OsStr], with_private_bus_marker: bool) {
        let mut command = self.session.command(STUB);
        command
            .env("XDG_DATA_HOME", &self.data_home)
            .arg("--send")
            .arg("--");
        if !with_private_bus_marker {
            command.env_remove("S5_PRIVATE_BUS_ADDRESS");
        }
        let status = command.args(arguments).status().unwrap();
        assert!(status.success());
    }

    fn start_primary(&mut self) -> Child {
        let mut command = self.session.command(STUB);
        let mut child = command
            .env("XDG_DATA_HOME", &self.data_home)
            .arg("--primary")
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        let mut line = String::new();
        let mut output = std::io::BufReader::new(child.stdout.take().unwrap());
        std::io::BufRead::read_line(&mut output, &mut line).unwrap();
        assert_eq!(line.trim(), "ready");
        child
    }
}

#[test]
fn a_launch_without_a_running_instance_handles_its_own_paths() {
    let fixture = Fixture::start();

    fixture.send(&["/data/My Files/a b.txt".as_ref()], true);

    let records = fixture.records();
    assert_eq!(records.len(), 1);
    assert_eq!(records[0].source(), DeliverySource::Direct);
    assert_eq!(records[0].paths()[0].display_text, "/data/My Files/a b.txt");
}

#[test]
fn a_second_launch_hands_its_paths_to_the_running_instance() {
    let mut fixture = Fixture::start();
    let mut primary = fixture.start_primary();

    fixture.send(
        &[
            "/data/Отчёт.txt".as_ref(),
            "file:///data/with%20space.txt".as_ref(),
            "relative.txt".as_ref(),
        ],
        true,
    );

    wait_until("the forwarded record", || !fixture.records().is_empty());
    let records = fixture.records();
    assert_eq!(records.len(), 1);
    assert_eq!(records[0].source(), DeliverySource::Forwarded);
    let texts: Vec<&str> = records[0]
        .paths()
        .iter()
        .map(|path| path.display_text.as_str())
        .collect();
    assert_eq!(texts[0], "/data/Отчёт.txt");
    assert_eq!(texts[1], "/data/with space.txt");
    assert!(texts[2].ends_with("/relative.txt"));
    assert!(texts[2].starts_with(records[0].working_directory()));
    primary.kill().unwrap();
    primary.wait().unwrap();
}

#[test]
fn a_path_that_is_not_utf8_is_changed_on_the_way_through_the_bus() {
    let mut fixture = Fixture::start();
    let mut primary = fixture.start_primary();
    let undecodable = std::ffi::OsStr::from_bytes(b"/data/bad-\xff-name.txt");

    fixture.send(&[undecodable], true);

    wait_until("the forwarded record", || !fixture.records().is_empty());
    let records = fixture.records();
    assert_eq!(records[0].source(), DeliverySource::Forwarded);
    assert_eq!(
        records[0].paths()[0].bytes_hexadecimal,
        "2f646174612f6261642defbfbd2d6e616d652e747874"
    );
    primary.kill().unwrap();
    primary.wait().unwrap();
}

#[test]
fn a_launch_without_the_private_bus_marker_never_reaches_the_bus() {
    let mut fixture = Fixture::start();
    let mut primary = fixture.start_primary();

    fixture.send(&["/data/proof-alive.txt".as_ref()], true);
    wait_until("the proof record", || !fixture.records().is_empty());
    assert_eq!(fixture.records()[0].source(), DeliverySource::Forwarded);

    fixture.send(&["/data/not-forwarded.txt".as_ref()], false);

    let records = fixture.records();
    assert_eq!(records.len(), 2);
    assert_eq!(records[1].source(), DeliverySource::Direct);
    assert_eq!(
        records[1].paths()[0].display_text,
        "/data/not-forwarded.txt"
    );
    primary.kill().unwrap();
    primary.wait().unwrap();
}
