#[cfg(test)]
#[path = "support/vector_loader.rs"]
mod vector_loader;

#[cfg(test)]
mod message_vectors {
    use crate::vector_loader::{hex_to_bytes, read_cases, text_of};
    use serde_json::Value;
    use wdt_protocol::{ControlMessage, ParallelStreamCount, ProtocolError};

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

    fn decode_for_file(relative_path: &str, body: &[u8]) -> Result<ControlMessage, ProtocolError> {
        if relative_path.ends_with("deviceHello.json") {
            ControlMessage::decode_first_record_of_session(body)
        } else {
            ControlMessage::decode(body)
        }
    }

    fn check_case(relative_path: &str, case: &Value) {
        let name = text_of(case, "name");
        let body = body_of(case);
        let outcome =
            decode_for_file(relative_path, &body).and_then(|message| apply_context(&message, case).map(|()| message));
        match text_of(case, "expected") {
            "valid" => {
                let message = outcome.unwrap_or_else(|error| panic!("{relative_path}: {name}: {error}"));
                if let Some(decoded) = case.get("decoded") {
                    assert_eq!(
                        &serde_json::to_value(&message).unwrap(),
                        decoded,
                        "{relative_path}: {name}"
                    );
                }
                let reencoded = ControlMessage::decode(&message.encode().unwrap()).unwrap();
                assert_eq!(reencoded, message, "{relative_path}: {name}: encode and decode");
                if let ControlMessage::TransferOffer(offer) = &message {
                    assert!(offer.meets_clipboard_requirements(), "{relative_path}: {name}");
                }
            }
            "declined" => match outcome {
                Ok(ControlMessage::TransferOffer(offer)) => assert!(!offer.meets_clipboard_requirements(), "{name}"),
                other => panic!("{relative_path}: {name}: {other:?}"),
            },
            "malformedMessage" | "handledAsInternalError" => {
                assert_eq!(outcome, Err(ProtocolError::MalformedMessage), "{relative_path}: {name}");
            }
            "protocolViolation" => assert_eq!(
                outcome,
                Err(ProtocolError::ProtocolViolation),
                "{relative_path}: {name}"
            ),
            "unsupportedMessageType" => {
                assert_eq!(
                    outcome,
                    Err(ProtocolError::UnsupportedMessageType),
                    "{relative_path}: {name}"
                );
            }
            other => panic!("unknown expectation {other}"),
        }
    }

    #[test]
    fn every_message_vector_file_passes() {
        let directory =
            std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../docs/protocol/vectors/messages");
        let mut checked_files = 0;
        let mut checked_cases = 0;
        for entry in std::fs::read_dir(directory).unwrap() {
            let file_name = entry.unwrap().file_name().into_string().unwrap();
            let relative_path = format!("messages/{file_name}");
            for case in read_cases(&relative_path) {
                check_case(&relative_path, &case);
                checked_cases += 1;
            }
            checked_files += 1;
        }
        assert_eq!(checked_files, 35);
        assert!(checked_cases >= 328);
    }
}
