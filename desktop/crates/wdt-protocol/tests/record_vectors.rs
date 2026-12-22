#[cfg(test)]
#[path = "support/vector_loader.rs"]
mod vector_loader;

#[cfg(test)]
mod record_vectors {
    use crate::vector_loader::{hex_to_bytes, read_cases, text_of};
    use serde_json::{Map, Value, json};
    use wdt_protocol::{
        EntryKind, ManifestEntryView, ManifestView, ProtocolError, Record, RecordDisposition, SessionKind,
        StreamOrderChecker,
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

    #[test]
    fn every_record_vector_passes() {
        for case in read_cases("records/records.json") {
            let name = text_of(&case, "name");
            let bytes = record_bytes_of(&case);
            let outcome = judge(&case, &bytes);
            match text_of(&case, "expected") {
                "valid" => {
                    let (record, disposition) = outcome.unwrap_or_else(|error| panic!("{name}: {error}"));
                    assert_eq!(disposition, RecordDisposition::Accepted, "{name}");
                    assert_eq!(record.encode().unwrap(), bytes, "{name}: encode");
                    let described = describe(&record);
                    for (member, expected) in case["decoded"].as_object().into_iter().flatten() {
                        assert_eq!(&described[member], expected, "{name}: {member}");
                    }
                }
                "waitsForEntry" => assert_eq!(
                    outcome.map(|(_, disposition)| disposition),
                    Ok(RecordDisposition::WaitsForEntry),
                    "{name}"
                ),
                _ => assert_eq!(outcome.err(), Some(ProtocolError::ProtocolViolation), "{name}"),
            }
        }
    }

    #[test]
    fn every_transport_frame_length_vector_passes() {
        for case in read_cases("records/frames.json") {
            let length = usize::try_from(case["frameLength"].as_u64().unwrap()).unwrap();
            let is_valid = Record::check_transport_frame_length(length).is_ok();
            assert_eq!(
                is_valid,
                text_of(&case, "expected") == "valid",
                "{}",
                text_of(&case, "name")
            );
        }
    }

    #[test]
    fn every_stream_order_vector_passes() {
        for case in read_cases("records/stream-order.json") {
            let name = text_of(&case, "name");
            let mut checker = StreamOrderChecker::new(SessionKind::TransferStream, manifest_of(&case).unwrap());
            let mut chunk_results = Vec::new();
            let mut stopped_at = None;
            for (position, record_hex) in case["recordsHex"].as_array().unwrap().iter().enumerate() {
                let step = Record::decode(&hex_to_bytes(record_hex.as_str().unwrap()))
                    .and_then(|record| checker.accept(&record));
                match step {
                    Ok(RecordDisposition::ChunkVerified) => chunk_results.push("verified"),
                    Ok(RecordDisposition::ChunkDigestMismatch) => chunk_results.push("digestMismatch"),
                    Ok(RecordDisposition::Accepted) => {}
                    Ok(RecordDisposition::WaitsForEntry) => {
                        stopped_at = Some(("waitsForEntry", position));
                        break;
                    }
                    Err(error) => {
                        assert_eq!(error, ProtocolError::ProtocolViolation, "{name}");
                        stopped_at = Some(("protocolViolation", position));
                        break;
                    }
                }
            }
            let expected_results: Vec<&str> = case["expectedChunkResults"]
                .as_array()
                .unwrap()
                .iter()
                .map(|result| result.as_str().unwrap())
                .collect();
            assert_eq!(chunk_results, expected_results, "{name}: chunk results");
            match text_of(&case, "expected") {
                "valid" => assert_eq!(stopped_at, None, "{name}"),
                "waitsForEntry" => {
                    let waits_at = usize::try_from(case["waitsAtRecordIndex"].as_u64().unwrap()).unwrap();
                    assert_eq!(stopped_at, Some(("waitsForEntry", waits_at)), "{name}");
                }
                _ => {
                    let violation_at = usize::try_from(case["violationAtRecordIndex"].as_u64().unwrap()).unwrap();
                    assert_eq!(stopped_at, Some(("protocolViolation", violation_at)), "{name}");
                }
            }
        }
    }
}
