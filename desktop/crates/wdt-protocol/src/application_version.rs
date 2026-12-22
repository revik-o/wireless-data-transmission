use serde::{Deserialize, Serialize};

use crate::{ProtocolError, ProtocolLimits};

#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct ApplicationVersion(String);

impl ApplicationVersion {
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        ProtocolError::invalid_unless(
            (1..=ProtocolLimits::MAXIMUM_VERSION_TEXT_BYTES).contains(&text.len()) && is_semantic_version(&text),
            "application version is not a semantic version of 1 to 64 bytes",
        )?;
        Ok(Self(text))
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for ApplicationVersion {
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        Self::new(text)
    }
}

fn is_semantic_version(text: &str) -> bool {
    let (without_build, build) = text
        .split_once('+')
        .map_or((text, None), |(left, right)| (left, Some(right)));
    let (core, prerelease) = without_build
        .split_once('-')
        .map_or((without_build, None), |(left, right)| (left, Some(right)));
    let core_numbers: Vec<&str> = core.split('.').collect();
    core_numbers.len() == 3
        && core_numbers.iter().all(|number| is_numeric_identifier(number))
        && prerelease.is_none_or(|identifiers| identifiers.split('.').all(is_prerelease_identifier))
        && build.is_none_or(|identifiers| identifiers.split('.').all(is_alphanumeric_identifier))
}

fn is_numeric_identifier(text: &str) -> bool {
    !text.is_empty() && text.bytes().all(|byte| byte.is_ascii_digit()) && (text == "0" || !text.starts_with('0'))
}

fn is_alphanumeric_identifier(text: &str) -> bool {
    !text.is_empty() && text.bytes().all(|byte| byte.is_ascii_alphanumeric() || byte == b'-')
}

fn is_prerelease_identifier(text: &str) -> bool {
    let is_all_digits = !text.is_empty() && text.bytes().all(|byte| byte.is_ascii_digit());
    if is_all_digits {
        is_numeric_identifier(text)
    } else {
        is_alphanumeric_identifier(text)
    }
}

#[cfg(test)]
mod tests {
    use super::ApplicationVersion;

    #[test]
    fn accepts_release_prerelease_and_build_forms() {
        for text in ["2.0.0", "0.0.0", "2.0.0-rc.1+build.5", "1.2.3-alpha", "1.2.3+20260101"] {
            assert!(ApplicationVersion::new(text.to_owned()).is_ok(), "{text}");
        }
    }

    #[test]
    fn rejects_leading_zeros_missing_parts_and_empty_identifiers() {
        for text in ["02.0.0", "2.0", "2.0.0-", "2.0.0-01", "2.0.0+", "v2.0.0", "2.0.0.0", ""] {
            assert!(ApplicationVersion::new(text.to_owned()).is_err(), "{text}");
        }
    }

    #[test]
    fn rejects_text_longer_than_sixty_four_bytes() {
        assert!(ApplicationVersion::new(format!("1.0.0-{}", "a".repeat(60))).is_err());
    }
}
