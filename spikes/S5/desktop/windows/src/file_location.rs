const FILE_SCHEME: &str = "file";
const LOCAL_HOST_NAME: &str = "localhost";
const MINIMUM_SCHEME_LENGTH: usize = 2;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LocationKind<'text> {
    FileUri(&'text str),
    OtherScheme,
    PlainPath,
}

pub fn classify(text: &str) -> LocationKind<'_> {
    let Some((scheme, remainder)) = text.split_once(':') else {
        return LocationKind::PlainPath;
    };
    if !is_scheme(scheme) {
        return LocationKind::PlainPath;
    }
    if scheme.eq_ignore_ascii_case(FILE_SCHEME) {
        LocationKind::FileUri(remainder)
    } else {
        LocationKind::OtherScheme
    }
}

pub fn is_absolute(text: &str) -> bool {
    let bytes = text.as_bytes();
    let is_universal_naming_path = text.starts_with("\\\\") || text.starts_with("//");
    let is_drive_path = bytes.len() >= 3
        && bytes[0].is_ascii_alphabetic()
        && bytes[1] == b':'
        && matches!(bytes[2], b'\\' | b'/');
    is_universal_naming_path || is_drive_path
}

pub fn decode_file_uri(after_scheme: &str) -> Option<String> {
    let after_slashes = after_scheme.strip_prefix("//")?;
    let path_start = after_slashes.find('/')?;
    let (host, encoded_path) = after_slashes.split_at(path_start);
    let decoded_path = percent_decode(encoded_path)?;
    if host.is_empty() || host.eq_ignore_ascii_case(LOCAL_HOST_NAME) {
        let without_leading_slash = decoded_path.strip_prefix('/')?;
        is_absolute(without_leading_slash).then(|| without_leading_slash.replace('/', "\\"))
    } else {
        Some(format!("\\\\{host}{}", decoded_path.replace('/', "\\")))
    }
}

fn is_scheme(candidate: &str) -> bool {
    let mut characters = candidate.chars();
    candidate.len() >= MINIMUM_SCHEME_LENGTH
        && characters
            .next()
            .is_some_and(|first| first.is_ascii_alphabetic())
        && characters.all(|character| {
            character.is_ascii_alphanumeric() || matches!(character, '+' | '-' | '.')
        })
}

fn percent_decode(encoded: &str) -> Option<String> {
    let bytes = encoded.as_bytes();
    let mut decoded = Vec::with_capacity(bytes.len());
    let mut position = 0;
    while position < bytes.len() {
        if bytes[position] == b'%' {
            let high = hexadecimal_value(*bytes.get(position + 1)?)?;
            let low = hexadecimal_value(*bytes.get(position + 2)?)?;
            decoded.push(high * 16 + low);
            position += 3;
        } else {
            decoded.push(bytes[position]);
            position += 1;
        }
    }
    String::from_utf8(decoded)
        .ok()
        .filter(|text| !text.contains('\0'))
}

fn hexadecimal_value(digit: u8) -> Option<u8> {
    match digit {
        b'0'..=b'9' => Some(digit - b'0'),
        b'a'..=b'f' => Some(digit - b'a' + 10),
        b'A'..=b'F' => Some(digit - b'A' + 10),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::{LocationKind, classify, decode_file_uri, is_absolute};

    #[test]
    fn drive_letters_are_not_schemes() {
        assert_eq!(classify("C:\\Users\\Ana"), LocationKind::PlainPath);
        assert_eq!(classify("C://Users"), LocationKind::PlainPath);
        assert_eq!(classify("\\\\?\\C:\\Users"), LocationKind::PlainPath);
        assert_eq!(classify("report.txt"), LocationKind::PlainPath);
    }

    #[test]
    fn schemes_are_found_without_regard_to_case() {
        assert_eq!(classify("FILE:///C:/a"), LocationKind::FileUri("///C:/a"));
        assert_eq!(classify("smb://host/a"), LocationKind::OtherScheme);
        assert_eq!(classify("mailto:a@b.c"), LocationKind::OtherScheme);
        assert_eq!(classify("trash:///"), LocationKind::OtherScheme);
    }

    #[test]
    fn absolute_shapes_are_drive_paths_and_universal_naming_paths() {
        for text in [
            "C:\\a",
            "d:/a",
            "\\\\server\\share\\a",
            "//server/share",
            "\\\\?\\C:\\a",
        ] {
            assert!(is_absolute(text), "{text}");
        }
        for text in ["a.txt", "sub\\a", "\\a", "C:a", "C:"] {
            assert!(!is_absolute(text), "{text}");
        }
    }

    #[test]
    fn local_hosts_give_drive_paths() {
        assert_eq!(
            decode_file_uri("///C:/Users/Ana/My%20Notes/a.txt").as_deref(),
            Some("C:\\Users\\Ana\\My Notes\\a.txt")
        );
        assert_eq!(
            decode_file_uri("//LocalHost/D:/x").as_deref(),
            Some("D:\\x")
        );
    }

    #[test]
    fn other_hosts_give_universal_naming_paths() {
        assert_eq!(
            decode_file_uri("//server/share/My%20Notes/a.txt").as_deref(),
            Some("\\\\server\\share\\My Notes\\a.txt")
        );
    }

    #[test]
    fn malformed_locations_give_nothing() {
        for text in [
            "///C:/%zz",
            "///C:/%4",
            "///C:/%00",
            "///C:/%FF",
            "//nopath",
            "/C:/no-authority",
            "///no/drive",
            "C:/not-a-uri",
        ] {
            assert_eq!(decode_file_uri(text), None, "{text}");
        }
    }
}
