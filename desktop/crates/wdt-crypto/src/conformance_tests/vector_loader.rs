use std::path::PathBuf;

use serde_json::Value;

pub fn read_cases(relative_path: &str) -> Vec<Value> {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../docs/protocol/vectors")
        .join(relative_path);
    let text = std::fs::read_to_string(&path).unwrap();
    let vector_file: Value = serde_json::from_str(&text).unwrap();
    let cases = vector_file["cases"].as_array().unwrap().clone();
    assert!(!cases.is_empty(), "{relative_path} has no cases");
    cases
}

pub fn read_file(relative_path: &str) -> Value {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../docs/protocol/vectors")
        .join(relative_path);
    serde_json::from_str(&std::fs::read_to_string(&path).unwrap()).unwrap()
}

pub fn hex_to_bytes(hex: &str) -> Vec<u8> {
    (0..hex.len())
        .step_by(2)
        .map(|position| u8::from_str_radix(&hex[position..position + 2], 16).unwrap())
        .collect()
}

pub fn bytes_of<const LENGTH: usize>(hex: &str) -> [u8; LENGTH] {
    hex_to_bytes(hex).try_into().unwrap()
}

pub fn text_of<'case>(case: &'case Value, member: &str) -> &'case str {
    case[member].as_str().unwrap()
}
