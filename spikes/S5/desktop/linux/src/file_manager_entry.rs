use std::path::PathBuf;

pub const COMMAND_NAME: &str = "wdt-desktop";
pub const SEND_FLAG: &str = "--send";
pub const END_OF_FLAGS: &str = "--";
const NAUTILUS_LOCATIONS_VARIABLE: &str = "NAUTILUS_SCRIPT_SELECTED_URIS";
const CAJA_LOCATIONS_VARIABLE: &str = "CAJA_SCRIPT_SELECTED_URIS";
const ENTRY_NAME: &str = "wdt-send";
const ENTRY_LABELS: [(&str, &str); 3] = [
    ("", "Send with WDT"),
    ("ru", "Отправить через WDT"),
    ("uk", "Надіслати через WDT"),
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FileManager {
    Nautilus,
    Dolphin,
    Nemo,
    ThunarSendTo,
    ThunarCustomAction,
    Caja,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum EntryBase {
    DataHome,
    ConfigurationHome,
}

#[derive(Clone, Debug, PartialEq, Eq, bon::Builder)]
pub struct EntryFile {
    pub base: EntryBase,
    pub relative_path: PathBuf,
    pub contents: String,
    pub is_executable: bool,
}

impl FileManager {
    pub const ALL: [FileManager; 6] = [
        FileManager::Nautilus,
        FileManager::Dolphin,
        FileManager::Nemo,
        FileManager::ThunarSendTo,
        FileManager::ThunarCustomAction,
        FileManager::Caja,
    ];

    pub fn entry_file(self) -> EntryFile {
        match self {
            FileManager::Nautilus => script_entry(
                "nautilus/scripts",
                EntryBase::DataHome,
                NAUTILUS_LOCATIONS_VARIABLE,
            ),
            FileManager::Caja => script_entry(
                "caja/scripts",
                EntryBase::ConfigurationHome,
                CAJA_LOCATIONS_VARIABLE,
            ),
            FileManager::Dolphin => EntryFile::builder()
                .base(EntryBase::DataHome)
                .relative_path(PathBuf::from(format!(
                    "kio/servicemenus/{ENTRY_NAME}.desktop"
                )))
                .contents(service_menu_contents())
                .is_executable(true)
                .build(),
            FileManager::Nemo => EntryFile::builder()
                .base(EntryBase::DataHome)
                .relative_path(PathBuf::from(format!(
                    "nemo/actions/{ENTRY_NAME}.nemo_action"
                )))
                .contents(nemo_action_contents())
                .is_executable(false)
                .build(),
            FileManager::ThunarSendTo => EntryFile::builder()
                .base(EntryBase::DataHome)
                .relative_path(PathBuf::from(format!("Thunar/sendto/{ENTRY_NAME}.desktop")))
                .contents(thunar_send_to_contents())
                .is_executable(false)
                .build(),
            FileManager::ThunarCustomAction => EntryFile::builder()
                .base(EntryBase::ConfigurationHome)
                .relative_path(PathBuf::from("Thunar/uca.xml"))
                .contents(thunar_custom_action_contents())
                .is_executable(false)
                .build(),
        }
    }
}

fn label_lines(key: &str) -> String {
    ENTRY_LABELS
        .iter()
        .map(|(language, label)| {
            if language.is_empty() {
                format!("{key}={label}\n")
            } else {
                format!("{key}[{language}]={label}\n")
            }
        })
        .collect()
}

fn script_entry(folder: &str, base: EntryBase, selected_locations_variable: &str) -> EntryFile {
    EntryFile::builder()
        .base(base)
        .relative_path(PathBuf::from(folder).join(ENTRY_LABELS[0].1))
        .contents(script_contents(selected_locations_variable))
        .is_executable(true)
        .build()
}

fn script_contents(selected_locations_variable: &str) -> String {
    format!(
        "#!/bin/bash\n\
         locations=()\n\
         while IFS= read -r location; do\n\
         \x20   [ -n \"$location\" ] && locations+=(\"$location\")\n\
         done <<< \"${{{selected_locations_variable}}}\"\n\
         exec {COMMAND_NAME} {SEND_FLAG} {END_OF_FLAGS} \"${{locations[@]}}\"\n"
    )
}

fn service_menu_contents() -> String {
    format!(
        "[Desktop Entry]\n\
         Type=Application\n\
         {labels}\
         MimeType=application/octet-stream;inode/directory;\n\
         Actions=sendWithWdt;\n\
         X-KDE-Priority=TopLevel\n\
         X-KDE-StartupNotify=false\n\
         \n\
         [Desktop Action sendWithWdt]\n\
         {labels}\
         Icon=document-send\n\
         Exec={COMMAND_NAME} {SEND_FLAG} {END_OF_FLAGS} %F\n",
        labels = label_lines("Name")
    )
}

fn nemo_action_contents() -> String {
    format!(
        "[Nemo Action]\n\
         {labels}\
         Icon-Name=document-send\n\
         Selection=any\n\
         Extensions=any;\n\
         Quote=double\n\
         Exec={COMMAND_NAME} {SEND_FLAG} {END_OF_FLAGS} %F\n",
        labels = label_lines("Name")
    )
}

fn thunar_send_to_contents() -> String {
    format!(
        "[Desktop Entry]\n\
         Type=Application\n\
         Version=1.0\n\
         {labels}\
         Icon=document-send\n\
         Exec={COMMAND_NAME} {SEND_FLAG} {END_OF_FLAGS} %F\n",
        labels = label_lines("Name")
    )
}

fn thunar_custom_action_contents() -> String {
    format!(
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n\
         <actions>\n\
         <action>\n\
         \x20   <icon>document-send</icon>\n\
         \x20   <name>{label}</name>\n\
         \x20   <unique-id>wdt-send-1</unique-id>\n\
         \x20   <command>{COMMAND_NAME} {SEND_FLAG} {END_OF_FLAGS} %F</command>\n\
         \x20   <description>{label}</description>\n\
         \x20   <patterns>*</patterns>\n\
         \x20   <directories/>\n\
         \x20   <audio-files/>\n\
         \x20   <image-files/>\n\
         \x20   <other-files/>\n\
         \x20   <text-files/>\n\
         \x20   <video-files/>\n\
         </action>\n\
         </actions>\n",
        label = ENTRY_LABELS[0].1
    )
}

#[cfg(test)]
mod tests {
    use super::{EntryBase, FileManager};

    #[test]
    fn every_entry_calls_the_one_command_line_with_the_end_of_flags_marker() {
        for file_manager in FileManager::ALL {
            let contents = file_manager.entry_file().contents;

            assert!(
                contents.contains("wdt-desktop --send --"),
                "{file_manager:?}"
            );
        }
    }

    #[test]
    fn desktop_entry_based_files_carry_russian_and_ukrainian_labels() {
        for file_manager in [
            FileManager::Dolphin,
            FileManager::Nemo,
            FileManager::ThunarSendTo,
        ] {
            let contents = file_manager.entry_file().contents;

            assert!(
                contents.contains("Name=Send with WDT\n"),
                "{file_manager:?}"
            );
            assert!(contents.contains("Name[ru]=Отправить через WDT\n"));
            assert!(contents.contains("Name[uk]=Надіслати через WDT\n"));
        }
    }

    #[test]
    fn scripts_and_service_menus_are_executable_and_other_files_are_not() {
        let executable: Vec<bool> = FileManager::ALL
            .iter()
            .map(|file_manager| file_manager.entry_file().is_executable)
            .collect();

        assert_eq!(executable, [true, true, false, false, false, true]);
    }

    #[test]
    fn nautilus_and_caja_scripts_live_in_different_bases() {
        assert_eq!(FileManager::Nautilus.entry_file().base, EntryBase::DataHome);
        assert_eq!(
            FileManager::Caja.entry_file().base,
            EntryBase::ConfigurationHome
        );
    }

    #[test]
    fn scripts_read_the_percent_encoded_locations_of_their_own_file_manager() {
        let nautilus = FileManager::Nautilus.entry_file().contents;
        let caja = FileManager::Caja.entry_file().contents;

        assert!(nautilus.contains("<<< \"${NAUTILUS_SCRIPT_SELECTED_URIS}\""));
        assert!(caja.contains("<<< \"${CAJA_SCRIPT_SELECTED_URIS}\""));
        assert!(nautilus.ends_with("exec wdt-desktop --send -- \"${locations[@]}\"\n"));
    }
}
