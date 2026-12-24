use crate::lexical_scan::LexicalScanner;
use crate::{ControlMessage, MalformedControlMessage, ProtocolError, ProtocolLimits, ReceivedControlMessage};

const ERROR_TYPE_NAME: &str = "error";

impl ControlMessage {
    pub fn receive(body: &[u8]) -> Result<ReceivedControlMessage, ProtocolError> {
        let allowed = ProtocolLimits::MINIMUM_CONTROL_JSON_BYTES..=ProtocolLimits::MAXIMUM_CONTROL_JSON_BYTES;
        ProtocolError::violation_unless(allowed.contains(&body.len()))?;
        let scan = LexicalScanner::scan(body, true)?;
        let Some(type_name) = scan.type_name.filter(|name| Self::TYPE_NAMES.contains(&name.as_str())) else {
            return Ok(ReceivedControlMessage::UnsupportedType);
        };
        let valid_message = (!scan.breaks_lexical_rules)
            .then(|| Self::decode_known_type(&type_name, body))
            .flatten()
            .and_then(Result::ok)
            .filter(|message| message.check_cross_field_rules().is_ok());
        Ok(match valid_message {
            Some(message) => ReceivedControlMessage::Valid(message),
            None => ReceivedControlMessage::Malformed(MalformedControlMessage {
                is_error_message: type_name == ERROR_TYPE_NAME,
                transfer_identifier: scan.transfer_identifier,
            }),
        })
    }

    pub fn decode(body: &[u8]) -> Result<Self, ProtocolError> {
        match Self::receive(body)? {
            ReceivedControlMessage::Valid(message) => Ok(message),
            ReceivedControlMessage::Malformed(_) => Err(ProtocolError::MalformedMessage),
            ReceivedControlMessage::UnsupportedType => Err(ProtocolError::UnsupportedMessageType),
        }
    }

    pub fn encode(&self) -> Result<Vec<u8>, ProtocolError> {
        let refused = |reason: &str| ProtocolError::EncodingFailed(reason.to_owned());
        self.check_cross_field_rules()
            .map_err(|_| refused("a cross-field rule is broken"))?;
        let encoded = serde_json::to_vec(self).map_err(|error| ProtocolError::EncodingFailed(error.to_string()))?;
        if encoded.len() > ProtocolLimits::MAXIMUM_CONTROL_JSON_BYTES {
            return Err(refused("the message is longer than the control JSON limit"));
        }
        Ok(encoded)
    }

    pub fn decode_first_record_of_responder(body: &[u8]) -> Result<Self, ProtocolError> {
        ProtocolError::violation_unless(body.len() <= ProtocolLimits::MAXIMUM_FIRST_RECORD_BYTES)?;
        match Self::receive(body)? {
            ReceivedControlMessage::Valid(message @ (Self::DeviceHello(_) | Self::Error(_))) => Ok(message),
            ReceivedControlMessage::Malformed(malformed) if malformed.is_error_message => {
                Ok(Self::Error(malformed.into_internal_error()))
            }
            _ => Err(ProtocolError::ProtocolViolation),
        }
    }

    pub fn decode_first_record_of_initiator(body: &[u8]) -> Result<Self, ProtocolError> {
        match Self::decode_first_record_of_responder(body)? {
            message @ Self::DeviceHello(_) => Ok(message),
            _ => Err(ProtocolError::ProtocolViolation),
        }
    }
}

#[cfg(test)]
mod tests {
    use crate::{
        BoundedInteger, BoundedVector, CallCommand, CallCommandName, ChunkRejection, ChunkRejectionReason,
        ClipboardItem, ClipboardItemKind, ClipboardText, ControlMessage, DeviceName, ErrorCode,
        MalformedControlMessage, ManifestBatch, PairingFailureReason, PairingResult, ProtocolError,
        ReceivedControlMessage, SafeJsonInteger, TransferContinue, TransferDecision, TransferDecisionKind,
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
    fn reports_a_malformed_message_with_its_kind_and_readable_identifier() {
        let identifier = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
        for (type_name, fault, is_error_message) in [
            ("error", r#""code":"cancelled","extra":1e999"#, true),
            ("transferContinue", r#""extra":"\ud800""#, false),
        ] {
            let body = format!(r#"{{"type":"{type_name}","transferIdentifier":"{identifier}",{fault}}}"#);

            assert_eq!(
                ControlMessage::receive(body.as_bytes()),
                Ok(ReceivedControlMessage::Malformed(MalformedControlMessage {
                    is_error_message,
                    transfer_identifier: Some(UuidIdentifier::new(identifier.to_owned()).unwrap()),
                })),
                "{body}"
            );
        }
    }

    #[test]
    fn treats_a_repeated_type_member_as_a_protocol_violation() {
        let body = br#"{"type":"transferContinue","type":"transferContinue"}"#;

        assert_eq!(ControlMessage::decode(body), Err(ProtocolError::ProtocolViolation));
    }

    #[test]
    fn refuses_to_encode_a_message_that_breaks_a_cross_field_rule_as_a_local_failure() {
        let identifier = || UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap();
        let broken = [
            ControlMessage::PairingResult(PairingResult {
                trusted: true,
                failure_reason: Some(PairingFailureReason::Busy),
            }),
            ControlMessage::CallCommand(
                CallCommand::builder()
                    .call_identifier(identifier())
                    .command(CallCommandName::ReplyWithMessage)
                    .build(),
            ),
            ControlMessage::ManifestBatch(
                ManifestBatch::builder()
                    .transfer_identifier(identifier())
                    .entries(BoundedVector::new(Vec::new()).unwrap())
                    .manifest_complete(false)
                    .build(),
            ),
            ControlMessage::TransferDecision(
                TransferDecision::builder()
                    .transfer_identifier(identifier())
                    .decision(TransferDecisionKind::Declined)
                    .trust_sender(true)
                    .maximum_parallel_streams(BoundedInteger::new(1).unwrap())
                    .build(),
            ),
        ];

        for message in broken {
            assert!(
                matches!(message.encode(), Err(ProtocolError::EncodingFailed(_))),
                "{message:?}"
            );
        }
    }

    #[test]
    fn refuses_to_encode_a_message_longer_than_the_control_json_limit_as_a_local_failure() {
        let item = ClipboardItem::builder()
            .clipboard_item_identifier(UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap())
            .content_kind(ClipboardItemKind::Text)
            .created_at_epoch_milliseconds(SafeJsonInteger::new(1).unwrap())
            .source_device_name(DeviceName::new("Laptop".to_owned()).unwrap())
            .text(ClipboardText::new("a".repeat(65_518)).unwrap())
            .build();

        let outcome = ControlMessage::ClipboardItem(item).encode();

        assert!(matches!(outcome, Err(ProtocolError::EncodingFailed(_))));
    }

    #[test]
    fn refuses_a_first_record_that_is_not_a_device_hello() {
        assert_eq!(
            ControlMessage::decode_first_record_of_responder(CONTINUE_BODY),
            Err(ProtocolError::ProtocolViolation)
        );
    }

    #[test]
    fn reads_a_first_error_of_the_responder_and_never_one_of_the_initiator() {
        let valid = br#"{"type":"error","code":"untrustedPeer"}"#;
        let malformed = br#"{"type":"error","code":"untrustedPeer","extra":1e999}"#;

        for (body, code) in [
            (&valid[..], ErrorCode::UntrustedPeer),
            (&malformed[..], ErrorCode::InternalError),
        ] {
            assert_eq!(
                ControlMessage::decode_first_record_of_responder(body),
                Ok(ControlMessage::Error(crate::Error::builder().code(code).build()))
            );
            assert_eq!(
                ControlMessage::decode_first_record_of_initiator(body),
                Err(ProtocolError::ProtocolViolation)
            );
        }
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
