#![allow(dead_code)]

use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::{Mutex, MutexGuard};
use std::time::{Duration, Instant};

use wdt_spike_s5_linux::bus_environment_match::environment_belongs_to_bus;

static SESSION_LOCK: Mutex<()> = Mutex::new(());
const START_TIMEOUT: Duration = Duration::from_secs(20);
const TERMINATION_GRACE: Duration = Duration::from_secs(4);
const SESSION_RELEASE_DEADLINE: Duration = Duration::from_secs(15);
const TERMINATION_GRACE_AFTER_SIGNAL: Duration = Duration::from_millis(700);
const CHECK_INTERVAL: Duration = Duration::from_millis(50);
const X_SOCKET_FOLDER: &str = "/tmp/.X11-unix";
const SPARE_DISPLAY_FIRST: u32 = 70;
const SPARE_DISPLAY_LAST: u32 = 120;

const CORE_DUMP_DISABLING_SCRIPT: &str = "ulimit -c 0; exec \"$@\"";

#[derive(bon::Builder)]
pub struct PrivateSession {
    runtime_directory: PathBuf,
    configuration_directory: PathBuf,
    bus_address: String,
    bus_process: Child,
    #[builder(default)]
    children: Vec<Child>,
    session_lock: MutexGuard<'static, ()>,
}

fn private_command(
    program: impl AsRef<std::ffi::OsStr>,
    runtime_directory: &Path,
    configuration_directory: &Path,
    bus_address: &str,
) -> Command {
    let mut command = Command::new("sh");
    command
        .args(["-c", CORE_DUMP_DISABLING_SCRIPT, "sh"])
        .arg(program)
        .env_clear()
        .env("PATH", std::env::var_os("PATH").unwrap_or_default())
        .env("LANG", "C.UTF-8")
        .env("HOME", configuration_directory)
        .env("XDG_CONFIG_HOME", configuration_directory.join("config"))
        .env("XDG_DATA_HOME", configuration_directory.join("data"))
        .env("XDG_CACHE_HOME", configuration_directory.join("cache"))
        .env("XDG_STATE_HOME", configuration_directory.join("state"))
        .env("XDG_RUNTIME_DIR", runtime_directory)
        .env("DBUS_SESSION_BUS_ADDRESS", bus_address)
        .env("S5_PRIVATE_BUS_ADDRESS", bus_address)
        .env("KWIN_WAYLAND_NO_PERMISSION_CHECKS", "1");
    command
}

pub fn wait_until(description: &str, mut condition: impl FnMut() -> bool) {
    let deadline = Instant::now() + START_TIMEOUT;
    while !condition() {
        assert!(
            Instant::now() < deadline,
            "timed out waiting for {description}"
        );
        std::thread::sleep(CHECK_INTERVAL);
    }
}

fn unique_directory(prefix: &str) -> PathBuf {
    let nanoseconds = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|elapsed| elapsed.as_nanos())
        .unwrap_or_default();
    let directory =
        std::env::temp_dir().join(format!("{prefix}.{}-{nanoseconds}", std::process::id()));
    std::fs::create_dir(&directory).expect("create the private directory");
    std::fs::set_permissions(&directory, std::fs::Permissions::from_mode(0o700))
        .expect("restrict the private directory");
    directory
}

fn existing_x_displays() -> Vec<String> {
    std::fs::read_dir(X_SOCKET_FOLDER)
        .map(|entries| {
            entries
                .filter_map(Result::ok)
                .map(|entry| entry.file_name().to_string_lossy().into_owned())
                .collect()
        })
        .unwrap_or_default()
}

fn parent_process_identifier(process_identifier: u32) -> Option<u32> {
    let statistics = std::fs::read_to_string(format!("/proc/{process_identifier}/stat")).ok()?;
    let after_name = statistics.rsplit_once(") ")?.1;
    after_name.split(' ').nth(1)?.parse().ok()
}

fn display_lock_belongs_to(display_number: &str, parent_process_identifier_wanted: u32) -> bool {
    let Ok(lock_content) = std::fs::read_to_string(format!("/tmp/.X{display_number}-lock")) else {
        return false;
    };
    let Ok(lock_holder) = lock_content.trim().parse::<u32>() else {
        return false;
    };
    lock_holder == parent_process_identifier_wanted
        || parent_process_identifier(lock_holder) == Some(parent_process_identifier_wanted)
}

impl PrivateSession {
    pub fn start() -> Self {
        let session_lock = SESSION_LOCK
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        let runtime_directory = unique_directory("s5-runtime");
        let configuration_directory = unique_directory("s5-configuration");
        let socket = runtime_directory.join("bus");
        let bus_address = format!("unix:path={}", socket.display());
        assert!(
            std::env::var("DBUS_SESSION_BUS_ADDRESS").ok().as_deref() != Some(bus_address.as_str()),
            "the private bus must differ from the session bus"
        );
        let mut bus_command = private_command(
            "dbus-daemon",
            &runtime_directory,
            &configuration_directory,
            &bus_address,
        );
        let bus_process = bus_command
            .args(["--session", "--nofork"])
            .arg(format!("--address={bus_address}"))
            .stdout(Stdio::null())
            .spawn()
            .expect("start the private bus");
        wait_until("the private bus socket", || socket.exists());
        Self::builder()
            .runtime_directory(runtime_directory)
            .configuration_directory(configuration_directory)
            .bus_address(bus_address)
            .bus_process(bus_process)
            .session_lock(session_lock)
            .build()
    }

    pub fn bus_address(&self) -> &str {
        &self.bus_address
    }

    pub fn runtime_directory(&self) -> &Path {
        &self.runtime_directory
    }

    pub fn configuration_directory(&self) -> &Path {
        &self.configuration_directory
    }

    pub fn command(&self, program: impl AsRef<std::ffi::OsStr>) -> Command {
        private_command(
            program,
            &self.runtime_directory,
            &self.configuration_directory,
            &self.bus_address,
        )
    }

    pub fn adopt(&mut self, child: Child) {
        self.children.push(child);
    }

    pub fn start_kwin(&mut self, socket_name: &str, with_xwayland: bool) -> Option<String> {
        let displays_before = existing_x_displays();
        let mut command = self.command("kwin_wayland");
        command
            .args(["--virtual", "--socket", socket_name])
            .args(["--width", "1024", "--height", "768", "--no-lockscreen"])
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        if with_xwayland {
            command.arg("--xwayland");
        }
        self.children
            .push(command.spawn().expect("start kwin_wayland"));
        let socket = self.runtime_directory.join(socket_name);
        wait_until("the kwin socket", || socket.exists());
        if !with_xwayland {
            return None;
        }
        let kwin_process_identifier = self.children.last().map(Child::id).unwrap_or_default();
        let mut owned_display = None;
        wait_until("the xwayland display of our kwin", || {
            owned_display = existing_x_displays()
                .into_iter()
                .filter(|name| !displays_before.contains(name) && name.starts_with('X'))
                .find(|name| display_lock_belongs_to(&name[1..], kwin_process_identifier));
            owned_display.is_some()
        });
        owned_display.map(|name| format!(":{}", &name[1..]))
    }

    pub fn start_xephyr(&mut self, host_display: &str) -> String {
        let used = existing_x_displays();
        let number = (SPARE_DISPLAY_FIRST..SPARE_DISPLAY_LAST)
            .find(|number| {
                !used.contains(&format!("X{number}"))
                    && !Path::new(&format!("/tmp/.X{number}-lock")).exists()
            })
            .expect("a spare display number");
        let display = format!(":{number}");
        let mut command = self.command("Xephyr");
        command
            .env("DISPLAY", host_display)
            .args([
                display.as_str(),
                "-screen",
                "640x480",
                "-nolisten",
                "tcp",
                "-noreset",
            ])
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        self.children.push(command.spawn().expect("start Xephyr"));
        wait_until("the Xephyr socket", || {
            Path::new(&format!("{X_SOCKET_FOLDER}/X{number}")).exists()
        });
        display
    }
}

fn terminate(child: &mut Child) {
    let _ = Command::new("kill").arg(child.id().to_string()).status();
    let deadline = Instant::now() + TERMINATION_GRACE;
    while Instant::now() < deadline {
        if matches!(child.try_wait(), Ok(Some(_))) {
            return;
        }
        std::thread::sleep(CHECK_INTERVAL);
    }
    let _ = child.kill();
    let _ = child.wait();
}

pub fn command_line_names_runtime_directory(command_line: &[u8], runtime_directory: &Path) -> bool {
    let runtime_text = runtime_directory.to_string_lossy();
    if !runtime_directory.is_absolute() || runtime_directory.parent().is_none() {
        return false;
    }
    let command_line_text = String::from_utf8_lossy(command_line);
    command_line_text.split('\0').any(|argument| {
        argument
            .match_indices(runtime_text.as_ref())
            .any(|(start, matched)| {
                let remainder = &argument[start + matched.len()..];
                remainder.is_empty() || remainder.starts_with('/')
            })
    })
}

pub fn process_belongs_to_session(
    environment: &[u8],
    command_line: &[u8],
    bus_address: &str,
    runtime_directory: &Path,
) -> bool {
    environment_belongs_to_bus(environment, bus_address)
        || command_line_names_runtime_directory(command_line, runtime_directory)
}

fn session_process_identifiers(bus_address: &str, runtime_directory: &Path) -> Vec<u32> {
    let Ok(entries) = std::fs::read_dir("/proc") else {
        return Vec::new();
    };
    entries
        .filter_map(Result::ok)
        .filter_map(|entry| entry.file_name().to_string_lossy().parse::<u32>().ok())
        .filter(|process_identifier| *process_identifier != std::process::id())
        .filter(|process_identifier| {
            let environment =
                std::fs::read(format!("/proc/{process_identifier}/environ")).unwrap_or_default();
            let command_line =
                std::fs::read(format!("/proc/{process_identifier}/cmdline")).unwrap_or_default();
            process_belongs_to_session(&environment, &command_line, bus_address, runtime_directory)
        })
        .collect()
}

fn mount_points_under(runtime_directory: &Path) -> Vec<PathBuf> {
    let prefix = format!("{}/", runtime_directory.display());
    std::fs::read_to_string("/proc/self/mounts")
        .unwrap_or_default()
        .lines()
        .filter_map(|line| line.split(' ').nth(1))
        .filter(|mount_point| mount_point.starts_with(&prefix))
        .map(PathBuf::from)
        .collect()
}

fn unmount_everything_under(runtime_directory: &Path) {
    for mount_point in mount_points_under(runtime_directory) {
        let _ = Command::new("fusermount3")
            .args(["-u", "-z"])
            .arg(&mount_point)
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status();
    }
}

fn send_signal(signal: &str, process_identifier: u32) {
    let _ = Command::new("kill")
        .arg(format!("-{signal}"))
        .arg(process_identifier.to_string())
        .stderr(Stdio::null())
        .status();
}

fn stop_remaining_session_processes(bus_address: &str, runtime_directory: &Path) {
    let deadline = Instant::now() + SESSION_RELEASE_DEADLINE;
    let mut signal = "TERM";
    while Instant::now() < deadline {
        unmount_everything_under(runtime_directory);
        let remaining = session_process_identifiers(bus_address, runtime_directory);
        if remaining.is_empty() {
            return;
        }
        for process_identifier in remaining {
            send_signal(signal, process_identifier);
        }
        std::thread::sleep(TERMINATION_GRACE_AFTER_SIGNAL);
        signal = "KILL";
    }
}

pub fn session_leftovers(bus_address: &str, runtime_directory: &Path) -> Vec<u32> {
    session_process_identifiers(bus_address, runtime_directory)
}

pub fn mounts_left_under(runtime_directory: &Path) -> Vec<PathBuf> {
    mount_points_under(runtime_directory)
}

impl Drop for PrivateSession {
    fn drop(&mut self) {
        for child in self.children.iter_mut().rev() {
            terminate(child);
        }
        terminate(&mut self.bus_process);
        stop_remaining_session_processes(&self.bus_address, &self.runtime_directory);
        unmount_everything_under(&self.runtime_directory);
        let _ = std::fs::remove_dir_all(&self.runtime_directory);
        let _ = std::fs::remove_dir_all(&self.configuration_directory);
    }
}
