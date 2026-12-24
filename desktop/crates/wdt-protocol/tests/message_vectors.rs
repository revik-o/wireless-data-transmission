#[cfg(test)]
#[path = "support/hex_bytes.rs"]
mod hex_bytes;

#[cfg(test)]
#[path = "support/vector_loader.rs"]
mod vector_loader;

#[cfg(test)]
#[path = "support/vector_mismatches.rs"]
mod vector_mismatches;

#[cfg(test)]
mod message_vectors {
    use crate::hex_bytes::hex_to_bytes;
    use crate::vector_loader::{read_cases, text_of};
    use crate::vector_mismatches::VectorMismatches;
    use serde_json::Value;
    use wdt_protocol::{
        ControlMessage, ErrorCode, ParallelStreamCount, ProtocolError, ReceivedControlMessage, UuidIdentifier,
    };

    fn body_of(case: &Value) -> Vec<u8> {
        match case.get("bodyHex") {
            Some(body_hex) => hex_to_bytes(body_hex.as_str().unwrap()),
            None => text_of(case, "json").as_bytes().to_vec(),
        }
    }

    fn apply_context(message: &ControlMessage, case: &Value) -> Result<(), ProtocolError> {
        let context = &case["context"];
        match message {
            ControlMessage::ManifestBatch(batch) if context.get("offerItemCount").is_some() => {
                batch.check_against_offer(context["offerItemCount"].as_u64().unwrap())
            }
            ControlMessage::TransferDecision(decision) if context.get("receiverDeviceHello").is_some() => {
                let receiver_maximum = context["receiverDeviceHello"]["maximumParallelStreams"]
                    .as_u64()
                    .unwrap();
                decision.check_against_receiver(ParallelStreamCount::new(receiver_maximum).unwrap())
            }
            _ => Ok(()),
        }
    }

    fn decode_for_case(relative_path: &str, case: &Value, body: &[u8]) -> Result<ControlMessage, ProtocolError> {
        let is_first_record = case["recordPosition"] == "first" || relative_path.ends_with("deviceHello.json");
        match (is_first_record, case["sender"].as_str()) {
            (true, Some("initiator")) => ControlMessage::decode_first_record_of_initiator(body),
            (true, _) => ControlMessage::decode_first_record_of_responder(body),
            (false, _) => ControlMessage::decode(body),
        }
    }

    fn outcome_name(outcome: &Result<ControlMessage, ProtocolError>) -> String {
        match outcome {
            Ok(ControlMessage::TransferOffer(offer)) if !offer.meets_clipboard_requirements() => "declined".to_owned(),
            Ok(_) => "valid".to_owned(),
            Err(ProtocolError::MalformedMessage) => "malformedMessage".to_owned(),
            Err(ProtocolError::ProtocolViolation) => "protocolViolation".to_owned(),
            Err(ProtocolError::UnsupportedMessageType) => "unsupportedMessageType".to_owned(),
            Err(error) => error.to_string(),
        }
    }

    fn check_valid_case(subject: &str, case: &Value, message: &ControlMessage, mismatches: &mut VectorMismatches) {
        let encoded_type = serde_json::to_value(message).unwrap()["type"].clone();
        mismatches.compare(
            &format!("{subject}: type name"),
            &encoded_type,
            &Value::from(message.type_name()),
        );
        if let Some(decoded) = case.get("decoded") {
            mismatches.compare(
                &format!("{subject}: decoded"),
                decoded,
                &serde_json::to_value(message).unwrap(),
            );
        }
        let reencoded = message.encode().and_then(|body| ControlMessage::decode(&body));
        mismatches.compare(
            &format!("{subject}: encode and decode"),
            &Ok(message),
            &reencoded.as_ref(),
        );
    }

    fn check_readable_identifier(subject: &str, case: &Value, body: &[u8], mismatches: &mut VectorMismatches) {
        let expected = &case["readableTransferIdentifier"];
        let expected_identifier = expected.as_str().map(str::to_owned);
        let actual = match ControlMessage::receive(body) {
            Ok(ReceivedControlMessage::Malformed(malformed)) => Ok((
                malformed.is_error_message,
                malformed
                    .transfer_identifier
                    .as_ref()
                    .map(UuidIdentifier::as_text)
                    .map(str::to_owned),
            )),
            other => Err(format!("{other:?}")),
        };
        let is_error_case = text_of(case, "expected") == "handledAsInternalError";
        mismatches.compare(
            &format!("{subject}: is an error message and readableTransferIdentifier"),
            &Ok((is_error_case, expected_identifier)),
            &actual,
        );
    }

    fn check_case(relative_path: &str, case: &Value, mismatches: &mut VectorMismatches) -> bool {
        let subject = format!("{relative_path}: {}", text_of(case, "name"));
        let body = body_of(case);
        let outcome = decode_for_case(relative_path, case, &body)
            .and_then(|message| apply_context(&message, case).map(|()| message));
        let expected = text_of(case, "expected");
        let is_replaced_first_error = expected == "handledAsInternalError" && case["recordPosition"] == "first";
        let expected_outcome = if expected == "handledAsInternalError" && !is_replaced_first_error {
            "malformedMessage"
        } else {
            expected
        };
        let actual_outcome = match &outcome {
            Ok(ControlMessage::Error(error)) if is_replaced_first_error && error.code == ErrorCode::InternalError => {
                "handledAsInternalError".to_owned()
            }
            _ => outcome_name(&outcome),
        };
        mismatches.compare(&subject, &expected_outcome.to_owned(), &actual_outcome);
        if let (Ok(message), "valid") = (&outcome, expected) {
            check_valid_case(&subject, case, message, mismatches);
        }
        let carries_identifier = case.get("readableTransferIdentifier").is_some();
        let is_required = expected_outcome == "malformedMessage"
            && ["messages/json-rules.json", "messages/error.json"].contains(&relative_path);
        mismatches.compare(
            &format!("{subject}: has readableTransferIdentifier"),
            &is_required,
            &carries_identifier,
        );
        if carries_identifier {
            check_readable_identifier(&subject, case, &body, mismatches);
        }
        carries_identifier
    }

    #[test]
    fn every_message_vector_file_passes() {
        let directory =
            std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../docs/protocol/vectors/messages");
        let mut file_names: Vec<String> = std::fs::read_dir(directory)
            .unwrap()
            .map(|entry| entry.unwrap().file_name().into_string().unwrap())
            .collect();
        file_names.sort();
        let mut mismatches = VectorMismatches::default();
        let mut checked_cases = 0;
        let mut checked_identifiers = 0;
        for file_name in &file_names {
            let relative_path = format!("messages/{file_name}");
            for case in read_cases(&relative_path) {
                checked_identifiers += usize::from(check_case(&relative_path, &case, &mut mismatches));
                checked_cases += 1;
            }
        }
        mismatches.assert_none();
        assert_eq!(file_names.len(), 36);
        assert_eq!(checked_cases, 406);
        assert_eq!(checked_identifiers, 47);
    }
}
