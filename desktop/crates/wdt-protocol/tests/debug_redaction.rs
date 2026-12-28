use wdt_protocol::{ChunkEnd, ControlMessage, DataSegment, ManifestEntry, Record};

const SECRET: &str = "SecretSecret";
const SECRET_BYTES_AS_NUMBERS: &str = "83, 101, 99, 114, 101, 116";

fn assert_shows(shown: &str, expected_parts: &[&str]) {
    for part in expected_parts {
        assert!(shown.contains(part), "{part} is missing in {shown}");
    }
    assert!(!shown.contains("Secret"), "{shown}");
    assert!(!shown.contains(SECRET_BYTES_AS_NUMBERS), "{shown}");
}

#[test]
fn a_record_prints_its_type_indexes_and_length_and_no_content() {
    let control = Record::ControlMessage {
        body: SECRET.as_bytes().to_vec(),
    };
    let segment = DataSegment::builder()
        .entry_index(3)
        .chunk_index(4)
        .segment_offset(5)
        .payload(SECRET.as_bytes().to_vec())
        .build();
    let chunk_end = ChunkEnd::builder()
        .entry_index(3)
        .chunk_index(4)
        .chunk_length(12)
        .blake3_digest([0; 32])
        .build();

    assert_shows(&format!("{control:?}"), &["ControlMessage", "length: 12"]);
    for shown in [format!("{segment:?}"), format!("{:?}", Record::DataSegment(segment))] {
        assert_shows(
            &shown,
            &[
                "DataSegment",
                "entry_index: 3",
                "chunk_index: 4",
                "segment_offset: 5",
                "length: 12",
            ],
        );
    }
    assert_shows(
        &format!("{:?}", Record::ChunkEnd(chunk_end)),
        &["ChunkEnd", "chunk_index: 4"],
    );
    assert_eq!(format!("{:?}{:?}", Record::Ping, Record::Pong), "PingPong");
}

#[test]
fn the_text_types_print_their_type_and_length_and_no_text() {
    let decode = |text: &str| ControlMessage::decode(text.as_bytes()).unwrap();
    let ControlMessage::ClipboardItem(clipboard) = decode(
        r#"{"type":"clipboardItem","clipboardItemIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","contentKind":"text","createdAtEpochMilliseconds":1,"sourceDeviceName":"SecretSecret","text":"SecretSecret"}"#,
    ) else {
        panic!("not a clipboard item");
    };
    let ControlMessage::CallCommand(command) = decode(
        r#"{"type":"callCommand","callIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","command":"replyWithMessage","messageText":"SecretSecret"}"#,
    ) else {
        panic!("not a call command");
    };
    let ControlMessage::TransferOffer(offer) = decode(
        r#"{"type":"transferOffer","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","title":"SecretSecret","itemCount":1,"items":[{"itemIndex":0,"displayName":"SecretSecret","itemKind":"file","sizeBytes":1}],"manifestStreaming":false,"clipboardContentKind":"none","sentAtEpochMilliseconds":1}"#,
    ) else {
        panic!("not an offer");
    };
    let ControlMessage::Error(error) = decode(r#"{"type":"error","code":"internalError","detail":"SecretSecret"}"#)
    else {
        panic!("not an error");
    };
    let photo: wdt_protocol::ContactPhotoBase64 = serde_json::from_str(r#""SecretSecret""#).unwrap();

    assert_shows(&format!("{clipboard:?}"), &["ClipboardItem", "length: 12"]);
    assert_shows(&format!("{command:?}"), &["CallCommand", "length: 12"]);
    assert_shows(&format!("{offer:?}"), &["TransferOffer", "PathComponent", "length: 12"]);
    assert_shows(&format!("{error:?}"), &["InternalError", "length: 12"]);
    assert_shows(&format!("{photo:?}"), &["ContactPhotoBase64", "length: 12"]);
    let saved_path = wdt_protocol::SavedRelativePath::new(SECRET.to_owned()).unwrap();
    assert_shows(&format!("{saved_path:?}"), &["SavedRelativePath", "length: 12"]);
}

#[test]
fn a_manifest_entry_prints_its_indexes_and_no_path() {
    let entry: ManifestEntry = serde_json::from_str(
        r#"{"entryIndex":7,"itemIndex":0,"relativePath":"SecretSecret/SecretSecret","entryKind":"file","sizeBytes":9,"modifiedAtEpochMilliseconds":1}"#,
    )
    .unwrap();

    assert_shows(&format!("{entry:?}"), &["ManifestEntry", "entry_index", "item_index"]);
    assert_shows(
        &format!("{:?}", entry.relative_path),
        &["UncheckedRelativePath", "length: 25"],
    );
}

#[test]
fn the_messages_of_the_code_exchange_print_no_value() {
    let value = "5ec2e7".repeat(10) + "abcd";
    for (type_name, member) in [
        ("sasCommitment", "commitment"),
        ("sasNonce", "initiatorNonce"),
        ("sasReveal", "responderNonce"),
    ] {
        let body = format!(r#"{{"type":"{type_name}","{member}":"{value}"}}"#);
        let message = ControlMessage::decode(body.as_bytes()).unwrap();
        let inner = match &message {
            ControlMessage::SasCommitment(body) => format!("{body:?}"),
            ControlMessage::SasNonce(body) => format!("{body:?}"),
            ControlMessage::SasReveal(body) => format!("{body:?}"),
            other => panic!("{other:?}"),
        };

        for shown in [format!("{message:?}"), inner] {
            assert!(!shown.contains("5ec2e7") && !shown.contains("94, 194, 231"), "{shown}");
        }
        assert_eq!(message.encode().unwrap(), body.into_bytes(), "{type_name}");
    }
}
