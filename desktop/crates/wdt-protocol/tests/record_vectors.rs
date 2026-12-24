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
mod record_vectors {
    use crate::hex_bytes::hex_to_bytes;
    use crate::vector_loader::{read_cases, text_of};
    use crate::vector_mismatches::VectorMismatches;
    use serde_json::{Map, Value, json};
    use wdt_protocol::{
        EntryKind, ManifestEntryView, ManifestView, ProtocolError, Record, RecordDisposition, SessionKind,
        StreamOrderChecker, TransferStreamIndex,
    };

    fn hex_of(bytes: &[u8]) -> String {
        bytes
            .iter()
            .fold(String::new(), |hex, byte| hex + &format!("{byte:02x}"))
    }

    fn manifest_of(case: &Value) -> Option<ManifestView> {
        let manifest = case.get("manifest").or_else(|| case["context"].get("manifest"))?;
        let entries = manifest
            .as_array()
            .unwrap()
            .iter()
            .map(|entry| {
                let entry_kind = match text_of(entry, "entryKind") {
                    "directory" => EntryKind::Directory,
                    _ => EntryKind::File,
                };
                ManifestEntryView::builder()
                    .entry_index(u32::try_from(entry["entryIndex"].as_u64().unwrap()).unwrap())
                    .entry_kind(entry_kind)
                    .size_bytes(entry["sizeBytes"].as_u64().unwrap())
                    .build()
            })
            .collect();
        let is_complete = case
            .get("manifestComplete")
            .or_else(|| case["context"].get("manifestComplete"));
        Some(
            ManifestView::builder()
                .entries(entries)
                .is_complete(is_complete.is_some_and(|flag| flag.as_bool().unwrap()))
                .build(),
        )
    }

    fn session_kind_of(case: &Value) -> SessionKind {
        match case["context"]["sessionKind"].as_str() {
            Some("presence") => SessionKind::Presence,
            Some("withoutTransfer") => SessionKind::WithoutTransfer,
            _ => SessionKind::TransferStream,
        }
    }

    fn record_bytes_of(case: &Value) -> Vec<u8> {
        if let Some(record_hex) = case.get("recordHex") {
            return hex_to_bytes(record_hex.as_str().unwrap());
        }
        let generator = &case["payloadGenerator"];
        let start = generator["startOffset"].as_u64().unwrap();
        let payload = (0..generator["length"].as_u64().unwrap()).map(|position| {
            (start + position)
                .to_be_bytes()
                .iter()
                .fold(0, |folded, byte| folded ^ byte)
        });
        [hex_to_bytes(text_of(case, "recordHeaderHex")), payload.collect()].concat()
    }

    fn describe(record: &Record) -> Map<String, Value> {
        let description = match record {
            Record::ControlMessage { body } => json!({"recordType": "controlMessage", "bodyHex": hex_of(body)}),
            Record::DataSegment(segment) => json!({
                "recordType": "dataSegment",
                "entryIndex": segment.entry_index,
                "chunkIndex": segment.chunk_index,
                "segmentOffset": segment.segment_offset,
                "fileOffset": wdt_protocol::ChunkGeometry::file_offset(segment.chunk_index, segment.segment_offset).to_string(),
                "payloadLength": segment.payload.len(),
                "payloadHex": hex_of(&segment.payload),
            }),
            Record::ChunkEnd(chunk_end) => json!({
                "recordType": "chunkEnd",
                "entryIndex": chunk_end.entry_index,
                "chunkIndex": chunk_end.chunk_index,
                "chunkLength": chunk_end.chunk_length,
                "blake3DigestHex": hex_of(&chunk_end.blake3_digest),
            }),
            Record::Ping => json!({"recordType": "ping"}),
            Record::Pong => json!({"recordType": "pong"}),
        };
        description.as_object().unwrap().clone()
    }

    fn judge(case: &Value, bytes: &[u8]) -> Result<(Record, RecordDisposition), ProtocolError> {
        let record = Record::decode(bytes)?;
        if !record.is_allowed_on(session_kind_of(case)) {
            return Err(ProtocolError::ProtocolViolation);
        }
        let disposition = match manifest_of(case) {
            Some(manifest) => manifest.check_record(&record)?,
            None => RecordDisposition::Accepted,
        };
        Ok((record, disposition))
    }

    fn check_record_case(case: &Value, mismatches: &mut VectorMismatches) {
        let subject = format!("records/records.json: {}", text_of(case, "name"));
        let bytes = record_bytes_of(case);
        let outcome = judge(case, &bytes);
        let actual = match &outcome {
            Ok((_, RecordDisposition::Accepted)) => "valid".to_owned(),
            Ok((_, RecordDisposition::WaitsForEntry)) => "waitsForEntry".to_owned(),
            Err(ProtocolError::ProtocolViolation) => "protocolViolation".to_owned(),
            other => format!("{other:?}"),
        };
        mismatches.compare(&subject, &text_of(case, "expected").to_owned(), &actual);
        let (Ok((record, _)), "valid") = (outcome, text_of(case, "expected")) else {
            return;
        };
        mismatches.compare(&format!("{subject}: encode"), &Ok(bytes), &record.encode());
        let described = describe(&record);
        for (member, expected) in case["decoded"].as_object().into_iter().flatten() {
            mismatches.compare(&format!("{subject}: {member}"), &Some(expected), &described.get(member));
        }
    }

    #[test]
    fn every_record_vector_passes() {
        let mut mismatches = VectorMismatches::default();
        let cases = read_cases("records/records.json");
        for case in &cases {
            check_record_case(case, &mut mismatches);
        }
        mismatches.assert_none();
        assert_eq!(cases.len(), 81);
    }

    #[test]
    fn every_transport_frame_length_vector_passes() {
        let mut mismatches = VectorMismatches::default();
        let cases = read_cases("records/frames.json");
        for case in &cases {
            let length = usize::try_from(case["frameLength"].as_u64().unwrap()).unwrap();
            let actual = match Record::check_transport_frame_length(length) {
                Ok(()) => "valid",
                Err(_) => "protocolViolation",
            };
            let subject = format!("records/frames.json: {}", text_of(case, "name"));
            mismatches.compare(&subject, &text_of(case, "expected"), &actual);
        }
        mismatches.assert_none();
        assert_eq!(cases.len(), 7);
    }

    fn stream_index_of(case: &Value) -> TransferStreamIndex {
        let stream_index = case.get("streamIndex").map_or(1, |index| index.as_u64().unwrap());
        TransferStreamIndex::new(stream_index).unwrap()
    }

    fn run_stream(case: &Value) -> (Vec<String>, String) {
        let manifest = manifest_of(case).unwrap();
        let mut checker = StreamOrderChecker::builder()
            .session_kind(SessionKind::TransferStream)
            .stream_index(stream_index_of(case))
            .build();
        let mut chunk_results = Vec::new();
        for (position, record_hex) in case["recordsHex"].as_array().unwrap().iter().enumerate() {
            let step = Record::decode(&hex_to_bytes(record_hex.as_str().unwrap()))
                .and_then(|record| checker.accept(&record, &manifest));
            match step {
                Ok(RecordDisposition::ChunkVerified) => chunk_results.push("verified".to_owned()),
                Ok(RecordDisposition::ChunkDigestMismatch) => chunk_results.push("digestMismatch".to_owned()),
                Ok(RecordDisposition::Accepted) => {}
                Ok(RecordDisposition::WaitsForEntry) => {
                    return (chunk_results, format!("waitsForEntry at record {position}"));
                }
                Err(ProtocolError::ProtocolViolation) => {
                    return (chunk_results, format!("protocolViolation at record {position}"));
                }
                Err(error) => return (chunk_results, format!("{error} at record {position}")),
            }
        }
        (chunk_results, "valid".to_owned())
    }

    fn expected_stream_outcome(case: &Value) -> String {
        let expected = text_of(case, "expected");
        let position_member = match expected {
            "valid" => return expected.to_owned(),
            "waitsForEntry" => "waitsAtRecordIndex",
            _ => "violationAtRecordIndex",
        };
        format!("{expected} at record {}", case[position_member].as_u64().unwrap())
    }

    #[test]
    fn every_stream_order_vector_passes() {
        let mut mismatches = VectorMismatches::default();
        let cases = read_cases("records/stream-order.json");
        for case in &cases {
            let subject = format!("records/stream-order.json: {}", text_of(case, "name"));
            let (chunk_results, outcome) = run_stream(case);
            let expected_results: Vec<String> = case["expectedChunkResults"]
                .as_array()
                .unwrap()
                .iter()
                .map(|result| result.as_str().unwrap().to_owned())
                .collect();
            mismatches.compare(&format!("{subject}: chunk results"), &expected_results, &chunk_results);
            mismatches.compare(&subject, &expected_stream_outcome(case), &outcome);
        }
        mismatches.assert_none();
        assert_eq!(cases.len(), 42);
    }
}
