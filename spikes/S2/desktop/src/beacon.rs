use serde::{Deserialize, Serialize};

use crate::discovery_constants::FINGERPRINT_LENGTH;
use crate::error::DiscoveryError;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct Beacon {
    #[builder(into)]
    pub device_name: String,
    #[builder(into)]
    pub fingerprint: String,
    #[serde(rename = "port")]
    pub tcp_port: u16,
}

impl Beacon {
    pub fn validate(&self) -> Result<(), DiscoveryError> {
        let is_valid = self.fingerprint.len() == FINGERPRINT_LENGTH
            && self
                .fingerprint
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte));
        if is_valid {
            Ok(())
        } else {
            Err(DiscoveryError::InvalidFingerprint)
        }
    }
}
