use serde::{Deserialize, Deserializer, Serialize};
use wdt_protocol::{BoundedInteger, UuidIdentifier};

use crate::{HandshakeFailureKind, SessionError};

const MAXIMUM_PAYLOAD_BYTES: usize = 256;

pub type StreamIndex = BoundedInteger<1, 3>;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum ConnectionPurpose {
    Control,
    TransferData,
    Presence,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct ConnectionIntent {
    pub connection_purpose: ConnectionPurpose,
    #[serde(default, deserialize_with = "present_value", skip_serializing_if = "Option::is_none")]
    pub transfer_identifier: Option<UuidIdentifier>,
    #[serde(default, deserialize_with = "present_value", skip_serializing_if = "Option::is_none")]
    pub stream_index: Option<StreamIndex>,
}

fn present_value<'de, Source, Value>(source: Source) -> Result<Option<Value>, Source::Error>
where
    Source: Deserializer<'de>,
    Value: Deserialize<'de>,
{
    Value::deserialize(source).map(Some)
}

impl ConnectionIntent {
    pub fn control() -> Self {
        Self::builder().connection_purpose(ConnectionPurpose::Control).build()
    }

    pub fn encode(&self) -> Result<Vec<u8>, SessionError> {
        serde_json::to_vec(self).map_err(|_| SessionError::Handshake(HandshakeFailureKind::HandshakePayloadInvalid))
    }

    pub fn decode(payload: &[u8]) -> Result<Self, SessionError> {
        let invalid = || SessionError::Handshake(HandshakeFailureKind::HandshakePayloadInvalid);
        if !(1..=MAXIMUM_PAYLOAD_BYTES).contains(&payload.len()) {
            return Err(SessionError::Handshake(HandshakeFailureKind::HandshakeMessageLength));
        }
        let is_object = payload.iter().find(|byte| !byte.is_ascii_whitespace()) == Some(&b'{');
        if !is_object {
            return Err(invalid());
        }
        let intent: Self = serde_json::from_slice(payload).map_err(|_| invalid())?;
        let carries_transfer = intent.transfer_identifier.is_some() && intent.stream_index.is_some();
        let carries_nothing = intent.transfer_identifier.is_none() && intent.stream_index.is_none();
        let is_consistent = match intent.connection_purpose {
            ConnectionPurpose::TransferData => carries_transfer,
            ConnectionPurpose::Control | ConnectionPurpose::Presence => carries_nothing,
        };
        if is_consistent { Ok(intent) } else { Err(invalid()) }
    }
}

#[cfg(test)]
mod tests {
    use super::{ConnectionIntent, ConnectionPurpose};

    const IDENTIFIER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";

    #[test]
    fn round_trips_a_transfer_data_intent() {
        let text =
            format!(r#"{{"connectionPurpose":"transferData","transferIdentifier":"{IDENTIFIER}","streamIndex":2}}"#);

        let intent = ConnectionIntent::decode(text.as_bytes()).unwrap();

        assert_eq!(intent.connection_purpose, ConnectionPurpose::TransferData);
        assert_eq!(intent.encode().unwrap(), text.as_bytes());
    }

    #[test]
    fn refuses_null_quoted_integers_and_fractions() {
        for member in [r#""streamIndex":null"#, r#""streamIndex":"1""#, r#""streamIndex":1.0"#] {
            let text =
                format!(r#"{{"connectionPurpose":"transferData","transferIdentifier":"{IDENTIFIER}",{member}}}"#);

            assert!(ConnectionIntent::decode(text.as_bytes()).is_err(), "{member}");
        }
    }

    #[test]
    fn ignores_an_unknown_member() {
        assert!(ConnectionIntent::decode(br#"{"connectionPurpose":"presence","future":[1]}"#).is_ok());
    }
}
