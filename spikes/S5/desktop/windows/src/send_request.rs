use std::ffi::{OsStr, OsString};
use std::path::{Path, PathBuf};

use crate::file_location::{self, LocationKind};
use crate::requested_location::{RejectedLocation, RejectionReason, RequestedLocation};
use crate::spike_error::SpikeError;

const SEND_SUBCOMMAND: &str = "send";
const END_OF_FLAGS: &str = "--";

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SendRequest {
    locations: Vec<RequestedLocation>,
}

impl SendRequest {
    pub fn from_arguments(
        arguments: impl IntoIterator<Item = OsString>,
        working_directory: &Path,
    ) -> Result<Self, SpikeError> {
        let mut arguments = arguments.into_iter().skip(1);
        if arguments.next().as_deref() != Some(OsStr::new(SEND_SUBCOMMAND)) {
            return Err(SpikeError::NotASendRequest);
        }
        if arguments.next().as_deref() != Some(OsStr::new(END_OF_FLAGS)) {
            return Err(SpikeError::MissingEndOfFlags);
        }
        let locations: Vec<RequestedLocation> = arguments
            .map(|argument| Self::resolve(&argument, working_directory))
            .collect();
        if locations.is_empty() {
            return Err(SpikeError::NoLocationOffered);
        }
        Ok(Self { locations })
    }

    pub fn locations(&self) -> &[RequestedLocation] {
        &self.locations
    }

    fn resolve(argument: &OsStr, working_directory: &Path) -> RequestedLocation {
        let rejected = |reason| {
            RequestedLocation::Rejected(RejectedLocation::new(
                argument.to_string_lossy().into_owned(),
                reason,
            ))
        };
        let Some(text) = argument.to_str().filter(|text| !text.is_empty()) else {
            return rejected(RejectionReason::NameCouldNotBeRead);
        };
        match file_location::classify(text) {
            LocationKind::OtherScheme => rejected(RejectionReason::NotLocal),
            LocationKind::FileUri(after_scheme) => file_location::decode_file_uri(after_scheme)
                .map(PathBuf::from)
                .map(RequestedLocation::Path)
                .unwrap_or_else(|| rejected(RejectionReason::NameCouldNotBeRead)),
            LocationKind::PlainPath if file_location::is_absolute(text) => {
                RequestedLocation::Path(PathBuf::from(text))
            }
            LocationKind::PlainPath => RequestedLocation::Path(working_directory.join(text)),
        }
    }
}

#[cfg(test)]
mod tests {
    use std::ffi::OsString;
    use std::path::{Path, PathBuf};

    use super::SendRequest;
    use crate::requested_location::{RejectedLocation, RejectionReason, RequestedLocation};
    use crate::spike_error::SpikeError;

    const WORKING_DIRECTORY: &str = "working-folder";

    fn parse(arguments: &[&str]) -> Result<SendRequest, SpikeError> {
        SendRequest::from_arguments(
            arguments.iter().map(OsString::from),
            Path::new(WORKING_DIRECTORY),
        )
    }

    fn send(locations: &[&str]) -> Vec<RequestedLocation> {
        let mut arguments = vec!["wdt-desktop.exe", "send", "--"];
        arguments.extend_from_slice(locations);
        parse(&arguments).unwrap().locations().to_vec()
    }

    fn path(text: &str) -> RequestedLocation {
        RequestedLocation::Path(PathBuf::from(text))
    }

    fn rejected(text: &str, reason: RejectionReason) -> RequestedLocation {
        RequestedLocation::Rejected(RejectedLocation::new(text, reason))
    }

    #[test]
    fn keeps_absolute_paths_with_spaces_in_order() {
        assert_eq!(
            send(&["C:\\Users\\Ana\\My Notes\\a b.txt", "D:\\c.txt"]),
            [path("C:\\Users\\Ana\\My Notes\\a b.txt"), path("D:\\c.txt")]
        );
    }

    #[test]
    fn keeps_universal_naming_and_long_paths_unchanged() {
        assert_eq!(
            send(&["\\\\server\\share\\a.txt", "\\\\?\\C:\\very\\long\\a.txt"]),
            [
                path("\\\\server\\share\\a.txt"),
                path("\\\\?\\C:\\very\\long\\a.txt")
            ]
        );
    }

    #[test]
    fn keeps_non_ascii_names_unchanged() {
        assert_eq!(
            send(&["C:\\Users\\Ana\\Отчёт за квартал.pdf", "C:\\日本語.txt"]),
            [
                path("C:\\Users\\Ana\\Отчёт за квартал.pdf"),
                path("C:\\日本語.txt")
            ]
        );
    }

    #[test]
    fn resolves_relative_names_against_the_working_directory() {
        let working_directory = Path::new(WORKING_DIRECTORY);
        assert_eq!(
            send(&["report.txt", "sub\\folder"]),
            [
                RequestedLocation::Path(working_directory.join("report.txt")),
                RequestedLocation::Path(working_directory.join("sub\\folder"))
            ]
        );
    }

    #[test]
    fn treats_names_that_start_with_dashes_as_locations_after_the_end_of_flags() {
        let working_directory = Path::new(WORKING_DIRECTORY);
        assert_eq!(
            send(&["--report", "-rf", "--"]),
            [
                RequestedLocation::Path(working_directory.join("--report")),
                RequestedLocation::Path(working_directory.join("-rf")),
                RequestedLocation::Path(working_directory.join("--"))
            ]
        );
    }

    #[test]
    fn decodes_file_locations_with_percent_escapes() {
        assert_eq!(
            send(&[
                "file:///C:/Users/Ana/My%20Notes/%D0%9E%D1%82%D1%87%D1%91%D1%82.txt",
                "file://localhost/D:/plain.txt",
                "file://server/share/a%20b.txt"
            ]),
            [
                path("C:\\Users\\Ana\\My Notes\\Отчёт.txt"),
                path("D:\\plain.txt"),
                path("\\\\server\\share\\a b.txt")
            ]
        );
    }

    #[test]
    fn rejects_other_schemes_as_not_local_and_keeps_their_text() {
        let locations = send(&["smb://server/share/a.txt", "trash:///a", "recent:///b"]);
        assert_eq!(
            locations,
            [
                rejected("smb://server/share/a.txt", RejectionReason::NotLocal),
                rejected("trash:///a", RejectionReason::NotLocal),
                rejected("recent:///b", RejectionReason::NotLocal)
            ]
        );
    }

    #[test]
    fn rejects_malformed_file_locations_and_empty_arguments_as_unreadable_names() {
        let locations = send(&["file:///C:/%zz", "file:///C:/%FF", "file://nopath", ""]);
        assert_eq!(
            locations,
            [
                rejected("file:///C:/%zz", RejectionReason::NameCouldNotBeRead),
                rejected("file:///C:/%FF", RejectionReason::NameCouldNotBeRead),
                rejected("file://nopath", RejectionReason::NameCouldNotBeRead),
                rejected("", RejectionReason::NameCouldNotBeRead)
            ]
        );
    }

    #[test]
    fn keeps_rejected_locations_between_accepted_ones_in_order() {
        assert_eq!(
            send(&["C:\\a", "sftp://host/b", "C:\\c"]),
            [
                path("C:\\a"),
                rejected("sftp://host/b", RejectionReason::NotLocal),
                path("C:\\c")
            ]
        );
    }

    #[test]
    fn rejects_input_without_the_send_subcommand() {
        for arguments in [
            vec!["wdt-desktop.exe"],
            vec!["wdt-desktop.exe", "C:\\a"],
            vec!["wdt-desktop.exe", "--", "C:\\a"],
            vec!["wdt-desktop.exe", "sendx", "--", "C:\\a"],
        ] {
            assert!(
                matches!(parse(&arguments), Err(SpikeError::NotASendRequest)),
                "{arguments:?}"
            );
        }
    }

    #[test]
    fn rejects_a_send_subcommand_without_the_end_of_flags() {
        for arguments in [
            vec!["wdt-desktop.exe", "send"],
            vec!["wdt-desktop.exe", "send", "C:\\a"],
            vec!["wdt-desktop.exe", "send", "--other", "--", "C:\\a"],
        ] {
            assert!(
                matches!(parse(&arguments), Err(SpikeError::MissingEndOfFlags)),
                "{arguments:?}"
            );
        }
    }

    #[test]
    fn rejects_a_request_without_locations() {
        assert!(matches!(
            parse(&["wdt-desktop.exe", "send", "--"]),
            Err(SpikeError::NoLocationOffered)
        ));
    }

    #[test]
    fn passes_many_locations_through() {
        let arguments: Vec<OsString> = ["wdt-desktop.exe", "send", "--"]
            .into_iter()
            .map(OsString::from)
            .chain((0..5000).map(|number| OsString::from(format!("C:\\data\\file {number}.bin"))))
            .collect();
        let request = SendRequest::from_arguments(arguments, Path::new("C:\\")).unwrap();

        assert_eq!(request.locations().len(), 5000);
        assert_eq!(request.locations()[4999], path("C:\\data\\file 4999.bin"));
    }

    #[cfg(unix)]
    #[test]
    fn rejects_a_name_that_is_not_valid_text_as_unreadable_and_keeps_the_rest() {
        use std::os::unix::ffi::OsStringExt;

        let unreadable = OsString::from_vec(b"C:\\bad-\xff-name".to_vec());
        let request = SendRequest::from_arguments(
            [
                OsString::from("wdt-desktop.exe"),
                OsString::from("send"),
                OsString::from("--"),
                OsString::from("C:\\a"),
                unreadable,
            ],
            Path::new("C:\\"),
        )
        .unwrap();

        assert_eq!(
            request.locations(),
            [
                path("C:\\a"),
                rejected("C:\\bad-\u{FFFD}-name", RejectionReason::NameCouldNotBeRead)
            ]
        );
    }

    #[cfg(windows)]
    #[test]
    fn rejects_an_unpaired_surrogate_as_unreadable_and_keeps_the_rest() {
        use std::os::windows::ffi::OsStringExt;

        let unreadable: Vec<u16> = "C:\\bad-".encode_utf16().chain([0xD800, 0x0062]).collect();
        let request = SendRequest::from_arguments(
            [
                OsString::from("wdt-desktop.exe"),
                OsString::from("send"),
                OsString::from("--"),
                OsString::from("C:\\a"),
                OsString::from_wide(&unreadable),
            ],
            Path::new("C:\\"),
        )
        .unwrap();

        assert_eq!(
            request.locations(),
            [
                path("C:\\a"),
                rejected("C:\\bad-\u{FFFD}b", RejectionReason::NameCouldNotBeRead)
            ]
        );
    }
}
