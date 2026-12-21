use std::io::ErrorKind;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};

use wdt_spike_s5_linux::file_manager_entry::FileManager;
use wdt_spike_s5_linux::private_home::PrivateHome;

const SINGLE_STRING_LIMIT_BYTES: usize = 131_072;

struct InstalledEntries {
    root: PathBuf,
    private_home: PrivateHome,
}

impl InstalledEntries {
    fn install(label: &str) -> Self {
        let root =
            std::env::temp_dir().join(format!("s5-validation-{label}-{}", std::process::id()));
        let private_home = PrivateHome::create(&root).unwrap();
        Self { root, private_home }
    }

    fn path_of(&self, file_manager: FileManager) -> PathBuf {
        self.private_home.install(file_manager).unwrap()
    }
}

impl Drop for InstalledEntries {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.root);
    }
}

fn run(program: &str, leading_arguments: &[&str], argument: &Path) -> Output {
    Command::new(program)
        .env_clear()
        .env("PATH", std::env::var_os("PATH").unwrap_or_default())
        .args(leading_arguments)
        .arg(argument)
        .output()
        .unwrap()
}

fn write_broken_file(entries: &InstalledEntries, name: &str, contents: &str) -> PathBuf {
    let path = entries.root.join(name);
    std::fs::write(&path, contents).unwrap();
    path
}

#[test]
fn the_desktop_entry_validator_accepts_the_dolphin_and_thunar_entries_and_rejects_a_broken_file() {
    let entries = InstalledEntries::install("desktop");
    let broken = write_broken_file(
        &entries,
        "broken.desktop",
        "[Desktop Entry]\nType=Application\n",
    );

    assert!(!run("desktop-file-validate", &[], &broken).status.success());
    for file_manager in [FileManager::Dolphin, FileManager::ThunarSendTo] {
        let output = run("desktop-file-validate", &[], &entries.path_of(file_manager));
        assert!(
            output.status.success(),
            "{file_manager:?}: {}",
            String::from_utf8_lossy(&output.stdout)
        );
    }
}

#[test]
fn the_nemo_action_is_not_a_desktop_file_and_the_validator_does_not_apply() {
    let entries = InstalledEntries::install("nemo");

    let output = run(
        "desktop-file-validate",
        &[],
        &entries.path_of(FileManager::Nemo),
    );

    assert!(!output.status.success());
}

#[test]
fn the_thunar_custom_action_file_is_well_formed_xml_and_a_broken_one_is_rejected() {
    let entries = InstalledEntries::install("xml");
    let broken = write_broken_file(&entries, "broken.xml", "<actions><action></actions>");

    assert!(!run("xmllint", &["--noout"], &broken).status.success());
    let output = run(
        "xmllint",
        &["--noout"],
        &entries.path_of(FileManager::ThunarCustomAction),
    );
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
}

#[test]
fn the_nautilus_and_caja_scripts_pass_the_shell_syntax_check_and_a_broken_one_is_rejected() {
    let entries = InstalledEntries::install("script");
    let broken = write_broken_file(&entries, "broken.sh", "if then\n");

    assert!(!run("bash", &["-n"], &broken).status.success());
    for file_manager in [FileManager::Nautilus, FileManager::Caja] {
        let output = run("bash", &["-n"], &entries.path_of(file_manager));
        assert!(output.status.success(), "{file_manager:?}");
    }
}

#[test]
fn a_list_of_locations_longer_than_one_environment_string_cannot_reach_the_script() {
    let fits = "a".repeat(SINGLE_STRING_LIMIT_BYTES / 2);
    let too_long = "a".repeat(SINGLE_STRING_LIMIT_BYTES + 1);

    let accepted = Command::new("true")
        .env_clear()
        .env("PATH", std::env::var_os("PATH").unwrap_or_default())
        .env("NAUTILUS_SCRIPT_SELECTED_URIS", fits)
        .status();
    let refused = Command::new("true")
        .env_clear()
        .env("PATH", std::env::var_os("PATH").unwrap_or_default())
        .env("NAUTILUS_SCRIPT_SELECTED_URIS", too_long)
        .status();

    assert!(accepted.unwrap().success());
    assert_eq!(refused.unwrap_err().kind(), ErrorKind::ArgumentListTooLong);
}
