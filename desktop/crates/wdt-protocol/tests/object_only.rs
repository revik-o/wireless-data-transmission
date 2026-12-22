use serde::de::DeserializeOwned;
use wdt_protocol::{
    ChunkAcknowledgement, ChunkRejection, ClipboardFileItem, ControlMessage, DiscoveryPayload, EntryCompletion,
    EntryEnd, ManifestEntry, OfferItem, PartialEntry, ProtocolError, TransferContinue, TransferOffer,
};

const IDENTIFIER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
const DIGEST: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";

fn rejects_the_array_form<Type: DeserializeOwned>(array_text: &str) {
    assert!(serde_json::from_str::<Type>(array_text).is_err(), "{array_text}");
}

#[test]
fn rejects_a_nested_offer_item_written_as_an_array() {
    rejects_the_array_form::<OfferItem>(r#"[0,"a.txt","file"]"#);
}

#[test]
fn rejects_a_nested_manifest_entry_written_as_an_array() {
    rejects_the_array_form::<ManifestEntry>(r#"[0,0,"a","file",1,1]"#);
}

#[test]
fn rejects_a_nested_chunk_acknowledgement_written_as_an_array() {
    rejects_the_array_form::<ChunkAcknowledgement>("[0,[[0,3]]]");
}

#[test]
fn rejects_a_nested_entry_end_written_as_an_array() {
    rejects_the_array_form::<EntryEnd>(&format!(r#"[0,1,1,"{DIGEST}"]"#));
}

#[test]
fn rejects_a_nested_entry_completion_written_as_an_array() {
    rejects_the_array_form::<EntryCompletion>(r#"[0,"verified"]"#);
}

#[test]
fn rejects_a_nested_partial_entry_written_as_an_array() {
    rejects_the_array_form::<PartialEntry>("[0,0,[]]");
}

#[test]
fn rejects_a_nested_clipboard_file_item_written_as_an_array() {
    rejects_the_array_form::<ClipboardFileItem>(r#"["a","file"]"#);
}

#[test]
fn rejects_a_discovery_payload_written_as_an_array() {
    rejects_the_array_form::<DiscoveryPayload>("[]");
}

#[test]
fn rejects_top_level_messages_written_as_arrays() {
    rejects_the_array_form::<TransferContinue>(&format!(r#"["{IDENTIFIER}"]"#));
    rejects_the_array_form::<ChunkRejection>(&format!(r#"["{IDENTIFIER}",0,0,"digestMismatch"]"#));
    rejects_the_array_form::<TransferOffer>("[]");
}

#[test]
fn answers_a_message_with_an_array_for_a_nested_object_as_malformed() {
    let body = format!(
        r#"{{"type":"chunkAcknowledgementBatch","transferIdentifier":"{IDENTIFIER}","acknowledgements":[[0,[[0,3]]]]}}"#
    );

    assert_eq!(
        ControlMessage::decode(body.as_bytes()),
        Err(ProtocolError::MalformedMessage)
    );
}

#[test]
fn still_accepts_the_object_form_of_a_nested_type() {
    let item: OfferItem = serde_json::from_str(r#"{"itemIndex":0,"displayName":"a.txt","itemKind":"file"}"#).unwrap();

    assert_eq!(item.display_name.as_text(), "a.txt");
}
