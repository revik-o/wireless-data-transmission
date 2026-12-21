use std::ffi::OsString;
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::path::{Path, PathBuf};

use crate::spike_error::SpikeError;

const SEND_FLAG: &str = "--send";
const END_OF_FLAGS: &str = "--";
const FILE_LOCATION_PREFIX: &str = "file://";
const LOCAL_HOST_NAME: &str = "localhost";

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SendRequest {
    offered_paths: Vec<PathBuf>,
}

impl SendRequest {
    pub fn from_arguments(
        arguments: impl IntoIterator<Item = OsString>,
        working_directory: &Path,
    ) -> Result<Self, SpikeError> {
        let mut arguments = arguments.into_iter();
        if arguments.next().as_deref() != Some(SEND_FLAG.as_ref()) {
            return Err(SpikeError::MissingSendFlag);
        }
        let mut flags_ended = false;
        let mut offered_paths = Vec::new();
        for argument in arguments {
            if !flags_ended && argument == END_OF_FLAGS {
                flags_ended = true;
                continue;
            }
            if !flags_ended && argument.as_bytes().starts_with(b"--") {
                return Err(SpikeError::UnknownFlag(
                    argument.to_string_lossy().into_owned(),
                ));
            }
            offered_paths.push(Self::resolve(argument, working_directory)?);
        }
        if offered_paths.is_empty() {
            return Err(SpikeError::NoPathOffered);
        }
        Ok(Self { offered_paths })
    }

    pub fn offered_paths(&self) -> &[PathBuf] {
        &self.offered_paths
    }

    fn resolve(argument: OsString, working_directory: &Path) -> Result<PathBuf, SpikeError> {
        let bytes = argument.as_bytes();
        if bytes.is_empty() {
            return Err(SpikeError::EmptyPathArgument);
        }
        if bytes.starts_with(FILE_LOCATION_PREFIX.as_bytes()) {
            return Self::decode_file_location(bytes);
        }
        if Self::has_scheme(bytes) {
            return Err(SpikeError::UnsupportedLocation(
                argument.to_string_lossy().into_owned(),
            ));
        }
        Ok(working_directory.join(argument))
    }

    fn has_scheme(bytes: &[u8]) -> bool {
        let Some(separator) = bytes.windows(3).position(|window| window == b"://") else {
            return false;
        };
        separator > 0
            && bytes[0].is_ascii_alphabetic()
            && bytes[..separator]
                .iter()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'+' | b'-' | b'.'))
    }

    fn decode_file_location(bytes: &[u8]) -> Result<PathBuf, SpikeError> {
        let malformed =
            || SpikeError::MalformedFileLocation(String::from_utf8_lossy(bytes).into_owned());
        let remainder = &bytes[FILE_LOCATION_PREFIX.len()..];
        let path_start = remainder
            .iter()
            .position(|byte| *byte == b'/')
            .ok_or_else(malformed)?;
        let host = &remainder[..path_start];
        if !host.is_empty() && host != LOCAL_HOST_NAME.as_bytes() {
            return Err(malformed());
        }
        let decoded = Self::percent_decode(&remainder[path_start..]).ok_or_else(malformed)?;
        Ok(PathBuf::from(OsString::from_vec(decoded)))
    }

    fn percent_decode(encoded: &[u8]) -> Option<Vec<u8>> {
        let mut decoded = Vec::with_capacity(encoded.len());
        let mut position = 0;
        while position < encoded.len() {
            if encoded[position] == b'%' {
                let high = Self::hexadecimal_value(*encoded.get(position + 1)?)?;
                let low = Self::hexadecimal_value(*encoded.get(position + 2)?)?;
                let byte = high * 16 + low;
                if byte == 0 {
                    return None;
                }
                decoded.push(byte);
                position += 3;
            } else {
                decoded.push(encoded[position]);
                position += 1;
            }
        }
        Some(decoded)
    }

    fn hexadecimal_value(digit: u8) -> Option<u8> {
        match digit {
            b'0'..=b'9' => Some(digit - b'0'),
            b'a'..=b'f' => Some(digit - b'a' + 10),
            b'A'..=b'F' => Some(digit - b'A' + 10),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use std::ffi::OsString;
    use std::os::unix::ffi::OsStringExt;
    use std::path::{Path, PathBuf};

    use super::SendRequest;
    use crate::spike_error::SpikeError;

    fn parse(arguments: &[&str]) -> Result<SendRequest, SpikeError> {
        SendRequest::from_arguments(
            arguments.iter().map(OsString::from),
            Path::new("/working/folder"),
        )
    }

    fn offered(arguments: &[&str]) -> Vec<PathBuf> {
        parse(arguments).unwrap().offered_paths().to_vec()
    }

    #[test]
    fn keeps_absolute_paths_with_spaces_in_order() {
        assert_eq!(
            offered(&["--send", "/home/user/My Notes/a b.txt", "/home/user/c.txt"]),
            [
                PathBuf::from("/home/user/My Notes/a b.txt"),
                PathBuf::from("/home/user/c.txt")
            ]
        );
    }

    #[test]
    fn keeps_non_ascii_names_unchanged() {
        assert_eq!(
            offered(&[
                "--send",
                "/home/user/Отчёт за квартал.pdf",
                "/home/user/日本語.txt"
            ]),
            [
                PathBuf::from("/home/user/Отчёт за квартал.pdf"),
                PathBuf::from("/home/user/日本語.txt")
            ]
        );
    }

    #[test]
    fn keeps_non_utf8_names_byte_for_byte() {
        let argument = OsString::from_vec(b"/home/user/bad-\xff-name".to_vec());
        let request = SendRequest::from_arguments(
            [OsString::from("--send"), argument.clone()],
            Path::new("/"),
        )
        .unwrap();

        assert_eq!(request.offered_paths(), [PathBuf::from(argument)]);
    }

    #[test]
    fn resolves_relative_names_against_the_working_directory() {
        assert_eq!(
            offered(&["--send", "report.txt", "sub/folder"]),
            [
                PathBuf::from("/working/folder/report.txt"),
                PathBuf::from("/working/folder/sub/folder")
            ]
        );
    }

    #[test]
    fn treats_names_that_start_with_dashes_as_paths_after_the_end_of_flags() {
        assert_eq!(
            offered(&["--send", "--", "--report", "-rf"]),
            [
                PathBuf::from("/working/folder/--report"),
                PathBuf::from("/working/folder/-rf")
            ]
        );
    }

    #[test]
    fn rejects_unknown_flags_before_the_end_of_flags() {
        assert!(matches!(
            parse(&["--send", "--background", "/a"]),
            Err(SpikeError::UnknownFlag(flag)) if flag == "--background"
        ));
    }

    #[test]
    fn rejects_input_without_the_send_flag() {
        assert!(matches!(parse(&["/a"]), Err(SpikeError::MissingSendFlag)));
    }

    #[test]
    fn rejects_a_request_without_paths() {
        assert!(matches!(
            parse(&["--send", "--"]),
            Err(SpikeError::NoPathOffered)
        ));
    }

    #[test]
    fn rejects_empty_path_arguments() {
        assert!(matches!(
            parse(&["--send", ""]),
            Err(SpikeError::EmptyPathArgument)
        ));
    }

    #[test]
    fn decodes_file_locations_with_percent_escapes() {
        assert_eq!(
            offered(&[
                "--send",
                "file:///home/user/My%20Notes/%D0%9E%D1%82%D1%87%D1%91%D1%82.txt",
                "file://localhost/home/user/plain.txt"
            ]),
            [
                PathBuf::from("/home/user/My Notes/Отчёт.txt"),
                PathBuf::from("/home/user/plain.txt")
            ]
        );
    }

    #[test]
    fn decodes_a_file_location_with_an_escaped_newline() {
        assert_eq!(
            offered(&["--send", "file:///home/user/line%0Abreak.txt"]),
            [PathBuf::from("/home/user/line\nbreak.txt")]
        );
    }

    #[test]
    fn rejects_file_locations_of_another_host_and_bad_escapes() {
        for location in [
            "file://server/share/a.txt",
            "file:///home/user/%zz.txt",
            "file:///home/user/%4",
            "file:///home/user/%00.txt",
            "file://nopath",
        ] {
            assert!(
                matches!(
                    parse(&["--send", location]),
                    Err(SpikeError::MalformedFileLocation(_))
                ),
                "{location}"
            );
        }
    }

    #[test]
    fn rejects_remote_locations() {
        for location in [
            "smb://server/share/a.txt",
            "sftp://host/a",
            "x-nautilus-desktop:///a",
        ] {
            assert!(
                matches!(
                    parse(&["--send", location]),
                    Err(SpikeError::UnsupportedLocation(_))
                ),
                "{location}"
            );
        }
    }

    #[test]
    fn accepts_a_name_that_contains_a_colon_and_slashes_without_a_scheme() {
        assert_eq!(
            offered(&["--send", "/home/user/a:b//c"]),
            [PathBuf::from("/home/user/a:b//c")]
        );
    }

    #[test]
    fn passes_many_paths_through() {
        let arguments: Vec<OsString> = std::iter::once(OsString::from("--send"))
            .chain(
                (0..5000).map(|number| OsString::from(format!("/data/file number {number}.bin"))),
            )
            .collect();
        let request = SendRequest::from_arguments(arguments, Path::new("/")).unwrap();

        assert_eq!(request.offered_paths().len(), 5000);
        assert_eq!(
            request.offered_paths()[4999],
            PathBuf::from("/data/file number 4999.bin")
        );
    }
}
