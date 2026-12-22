use crate::lexical_scan::LexicalScanner;
use crate::{ControlMessage, ProtocolError, ProtocolLimits};

impl ControlMessage {
    pub fn decode(body: &[u8]) -> Result<Self, ProtocolError> {
        let allowed = ProtocolLimits::MINIMUM_CONTROL_JSON_BYTES..=ProtocolLimits::MAXIMUM_CONTROL_JSON_BYTES;
        ProtocolError::violation_unless(allowed.contains(&body.len()))?;
        let scan = LexicalScanner::scan(body, true)?;
        let type_name = scan.type_name.unwrap_or_default();
        let is_known_type = scan.type_name_is_well_formed && Self::TYPE_NAMES.contains(&type_name.as_str());
        if !is_known_type {
            return Err(ProtocolError::UnsupportedMessageType);
        }
        ProtocolError::malformed_unless(!scan.breaks_lexical_rules)?;
        let message = Self::decode_known_type(&type_name, body).ok_or(ProtocolError::UnsupportedMessageType)??;
        message.check_cross_field_rules()?;
        Ok(message)
    }

    pub fn encode(&self) -> Result<Vec<u8>, ProtocolError> {
        let encoded = serde_json::to_vec(self).map_err(|error| ProtocolError::EncodingFailed(error.to_string()))?;
        ProtocolError::violation_unless(encoded.len() <= ProtocolLimits::MAXIMUM_CONTROL_JSON_BYTES)?;
        Ok(encoded)
    }

    pub fn decode_first_record_of_session(body: &[u8]) -> Result<Self, ProtocolError> {
        ProtocolError::violation_unless(body.len() <= ProtocolLimits::MAXIMUM_DEVICE_HELLO_BYTES)?;
        match Self::decode(body) {
            Ok(message @ Self::DeviceHello(_)) => Ok(message),
            _ => Err(ProtocolError::ProtocolViolation),
        }
    }
}

#[cfg(test)]
mod tests {
    use crate::{
        BoundedInteger, ChunkRejection, ChunkRejectionReason, ControlMessage, ProtocolError, TransferContinue,
        UuidIdentifier,
    };

    const CONTINUE_BODY: &[u8] =
        br#"{"type":"transferContinue","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"}"#;

    #[test]
    fn decodes_and_encodes_a_known_message_without_changes() {
        let decoded = ControlMessage::decode(CONTINUE_BODY).unwrap();

        let expected = ControlMessage::TransferContinue(TransferContinue {
            transfer_identifier: UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap(),
        });
        assert_eq!(decoded, expected);
        assert_eq!(decoded.encode().unwrap(), CONTINUE_BODY);
    }

    #[test]
    fn answers_a_lexical_failure_of_an_unknown_type_as_unsupported() {
        let body = br#"{"type":"futureMessage","a":null}"#;

        assert_eq!(ControlMessage::decode(body), Err(ProtocolError::UnsupportedMessageType));
    }

    #[test]
    fn answers_a_lexical_failure_of_a_known_type_as_malformed() {
        let body = br#"{"type":"transferContinue","a":1.0}"#;

        assert_eq!(ControlMessage::decode(body), Err(ProtocolError::MalformedMessage));
    }

    #[test]
    fn treats_a_repeated_type_member_as_a_protocol_violation() {
        let body = br#"{"type":"transferContinue","type":"transferContinue"}"#;

        assert_eq!(ControlMessage::decode(body), Err(ProtocolError::ProtocolViolation));
    }

    #[test]
    fn refuses_a_first_record_that_is_not_a_device_hello() {
        assert_eq!(
            ControlMessage::decode_first_record_of_session(CONTINUE_BODY),
            Err(ProtocolError::ProtocolViolation)
        );
    }

    #[test]
    fn builds_a_message_with_its_builder_and_writes_camel_case_members() {
        let message = ControlMessage::ChunkRejection(
            ChunkRejection::builder()
                .transfer_identifier(UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap())
                .entry_index(BoundedInteger::new(3).unwrap())
                .chunk_index(BoundedInteger::new(512).unwrap())
                .reason(ChunkRejectionReason::DigestMismatch)
                .build(),
        );

        let encoded = String::from_utf8(message.encode().unwrap()).unwrap();

        assert_eq!(
            encoded,
            r#"{"type":"chunkRejection","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","entryIndex":3,"chunkIndex":512,"reason":"digestMismatch"}"#
        );
    }

    #[test]
    fn refuses_a_body_longer_than_the_control_json_limit() {
        let body = vec![b' '; 65_519];

        assert_eq!(ControlMessage::decode(&body), Err(ProtocolError::ProtocolViolation));
    }

    #[test]
    fn dispatches_every_listed_type_name_and_no_other() {
        for type_name in ControlMessage::TYPE_NAMES {
            assert!(
                ControlMessage::decode_known_type(type_name, b"{}").is_some(),
                "{type_name}"
            );
        }
        assert!(ControlMessage::decode_known_type("futureMessage", b"{}").is_none());
    }

    #[test]
    fn treats_a_type_with_an_unpaired_surrogate_as_an_unknown_type() {
        let body = br#"{"type":"transfer\ud800Continue","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"}"#;

        assert_eq!(ControlMessage::decode(body), Err(ProtocolError::UnsupportedMessageType));
    }

    #[test]
    fn rejects_an_enum_field_written_as_an_object_or_an_array() {
        for reason in [r#"{"digestMismatch":{}}"#, r#"["digestMismatch"]"#, r#"{"x":{}}"#] {
            let body = format!(
                r#"{{"type":"chunkRejection","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","entryIndex":0,"chunkIndex":0,"reason":{reason}}}"#
            );

            assert_eq!(
                ControlMessage::decode(body.as_bytes()),
                Err(ProtocolError::MalformedMessage),
                "{reason}"
            );
        }
    }

    #[test]
    fn rejects_an_error_code_written_as_an_object() {
        let body = br#"{"type":"error","code":{"internalError":{}}}"#;

        assert_eq!(ControlMessage::decode(body), Err(ProtocolError::MalformedMessage));
    }

    #[test]
    fn rejects_a_unit_enum_that_is_not_a_string_when_decoded_alone() {
        use crate::ChunkRejectionReason;

        assert!(serde_json::from_str::<ChunkRejectionReason>(r#"{"x":{}}"#).is_err());
        assert!(serde_json::from_str::<ChunkRejectionReason>(r#""writeFailed""#).is_ok());
    }
}
