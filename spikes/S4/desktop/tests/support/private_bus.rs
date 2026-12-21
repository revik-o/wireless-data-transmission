use std::path::PathBuf;
use std::process::Stdio;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::Duration;

use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::{Child, Command};

static BUS_COUNTER: AtomicU32 = AtomicU32::new(0);

#[derive(bon::Builder)]
pub struct PrivateBus {
    address: String,
    directory: PathBuf,
    daemon: Child,
    process_identifier: u32,
}

impl PrivateBus {
    pub async fn start() -> Self {
        let directory = std::env::temp_dir().join(format!(
            "wdt-s4-bus-{}-{}",
            std::process::id(),
            BUS_COUNTER.fetch_add(1, Ordering::SeqCst)
        ));
        std::fs::create_dir_all(&directory).expect("create bus directory");
        let configuration_path = directory.join("bus.conf");
        std::fs::write(
            &configuration_path,
            format!(
                "<!DOCTYPE busconfig PUBLIC \"-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN\" \"http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd\">\n\
                 <busconfig><type>session</type><listen>unix:path={}</listen><auth>EXTERNAL</auth>\
                 <policy context=\"default\"><allow send_destination=\"*\" eavesdrop=\"true\"/>\
                 <allow eavesdrop=\"true\"/><allow own=\"*\"/></policy></busconfig>\n",
                directory.join("bus").display()
            ),
        )
        .expect("write bus configuration");
        let mut daemon = Command::new("dbus-daemon")
            .arg(format!("--config-file={}", configuration_path.display()))
            .arg("--nofork")
            .arg("--print-address")
            .stdout(Stdio::piped())
            .kill_on_drop(true)
            .spawn()
            .expect("spawn dbus-daemon");
        let process_identifier = daemon.id().expect("daemon process identifier");
        let standard_output = daemon.stdout.take().expect("daemon standard output");
        let mut lines = BufReader::new(standard_output).lines();
        let printed = tokio::time::timeout(Duration::from_secs(5), lines.next_line())
            .await
            .expect("daemon printed its address in time")
            .expect("read daemon address")
            .expect("daemon address line");
        Self::builder()
            .address(printed)
            .directory(directory)
            .daemon(daemon)
            .process_identifier(process_identifier)
            .build()
    }

    pub fn address(&self) -> &str {
        &self.address
    }

    pub async fn stop(mut self) -> u32 {
        self.daemon
            .kill()
            .await
            .expect("stop the daemon we started");
        self.process_identifier
    }
}

impl Drop for PrivateBus {
    fn drop(&mut self) {
        let _ = self.daemon.start_kill();
        let _ = std::fs::remove_dir_all(&self.directory);
    }
}
