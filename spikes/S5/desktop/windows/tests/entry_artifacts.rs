use std::collections::BTreeSet;
use std::fs;
use std::path::PathBuf;

const INSTALL_DIRECTORY_IN_REGISTRATION_FILE: &str =
    "C:\\Users\\Example\\AppData\\Local\\Wireless Data Transmission";
const ENGLISH_LABEL: &str = "Send with WDT";
const CURRENT_USER_ROOT: &str = "HKEY_CURRENT_USER\\";
const BYTE_ORDER_MARK: char = '\u{FEFF}';

type RegistryValue = (String, String, String);

fn artifact(name: &str) -> String {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("artifacts")
        .join(name);
    fs::read_to_string(path)
        .unwrap()
        .trim_start_matches(BYTE_ORDER_MARK)
        .to_owned()
}

fn quoted_tokens(text: &str) -> Vec<String> {
    let mut tokens = Vec::new();
    let mut remainder = text.trim_start();
    while let Some(opening) = remainder
        .chars()
        .next()
        .filter(|character| matches!(character, '"' | '\''))
    {
        let Some(length) = remainder[1..].find(opening) else {
            break;
        };
        tokens.push(remainder[1..=length].to_owned());
        remainder = remainder[length + 2..].trim_start();
    }
    tokens
}

fn installer_values() -> BTreeSet<RegistryValue> {
    artifact("shell_entries.nsh")
        .lines()
        .filter_map(|line| line.trim().strip_prefix("WriteRegStr HKCU "))
        .map(|rest| {
            let tokens = quoted_tokens(rest);
            let [key, name, data] = tokens.as_slice() else {
                panic!("three quoted values expected in {rest}");
            };
            let data = data
                .replace("$INSTDIR", INSTALL_DIRECTORY_IN_REGISTRATION_FILE)
                .replace("$0", ENGLISH_LABEL);
            (key.clone(), name.clone(), data)
        })
        .collect()
}

fn unescape_registration_string(text: &str) -> String {
    let mut result = String::new();
    let mut characters = text.chars();
    while let Some(character) = characters.next() {
        if character == '\\' {
            result.extend(characters.next());
        } else {
            result.push(character);
        }
    }
    result
}

fn registration_file_values() -> BTreeSet<RegistryValue> {
    let mut values = BTreeSet::new();
    let mut current_key = String::new();
    for line in artifact("context_menu.reg").lines() {
        if let Some(section) = line
            .strip_prefix('[')
            .and_then(|rest| rest.strip_suffix(']'))
        {
            current_key = section.strip_prefix(CURRENT_USER_ROOT).unwrap().to_owned();
        } else if let Some((name, data)) = line.split_once("=\"") {
            let name = if name == "@" {
                String::new()
            } else {
                name.trim_matches('"').to_owned()
            };
            let data = unescape_registration_string(data.strip_suffix('"').unwrap());
            values.insert((current_key.clone(), name, data));
        }
    }
    values
}

#[test]
fn the_registration_file_and_the_installer_fragment_write_the_same_values() {
    let from_installer = installer_values();

    assert_eq!(from_installer.len(), 11);
    assert_eq!(from_installer, registration_file_values());
}

#[test]
fn every_command_runs_send_with_the_end_of_flags_and_one_quoted_placeholder() {
    let commands: Vec<String> = installer_values()
        .into_iter()
        .filter(|(key, _, _)| key.ends_with("\\command"))
        .map(|(_, _, data)| data)
        .collect();

    assert_eq!(commands.len(), 3);
    for command in commands {
        let arguments = command
            .strip_prefix(&format!(
                "\"{INSTALL_DIRECTORY_IN_REGISTRATION_FILE}\\wdt-desktop.exe\" send -- "
            ))
            .unwrap();
        assert!(matches!(arguments, "\"%1\"" | "\"%V\""), "{command}");
    }
}

#[test]
fn the_background_entry_uses_the_folder_placeholder_and_no_selection_model() {
    let values = installer_values();
    let background = "Software\\Classes\\Directory\\Background\\shell\\WDTSend";

    assert!(
        values
            .iter()
            .any(|(key, _, data)| key == &format!("{background}\\command")
                && data.ends_with("\"%V\""))
    );
    assert!(
        !values
            .iter()
            .any(|(key, name, _)| key == background && name == "MultiSelectModel")
    );
}

#[test]
fn the_uninstall_section_removes_exactly_the_keys_the_install_section_writes() {
    let written: BTreeSet<String> = installer_values()
        .into_iter()
        .map(|(key, _, _)| key.trim_end_matches("\\command").to_owned())
        .collect();
    let removed: BTreeSet<String> = artifact("shell_entries.nsh")
        .lines()
        .filter_map(|line| line.trim().strip_prefix("DeleteRegKey HKCU "))
        .flat_map(quoted_tokens)
        .collect();

    assert_eq!(written, removed);
}

#[test]
fn the_send_to_shortcut_is_created_and_deleted_under_the_same_name() {
    let fragment = artifact("shell_entries.nsh");
    let lines: Vec<&str> = fragment.lines().map(str::trim).collect();

    assert!(lines.contains(
        &"CreateShortCut \"$SENDTO\\Wireless Data Transmission.lnk\" \"$INSTDIR\\wdt-desktop.exe\" \"send --\" \"$INSTDIR\\wdt-desktop.exe\" 0"
    ));
    assert!(lines.contains(&"Delete \"$SENDTO\\Wireless Data Transmission.lnk\""));
}
