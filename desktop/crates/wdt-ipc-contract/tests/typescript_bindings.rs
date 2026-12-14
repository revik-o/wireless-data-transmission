use wdt_ipc_contract::TypescriptBindings;

#[test]
fn committed_bindings_file_matches_the_regenerated_bindings() {
    let regenerated = TypescriptBindings::render().unwrap();

    let committed = std::fs::read_to_string(TypescriptBindings::committed_file_path()).unwrap_or_default();

    assert!(
        committed == regenerated,
        "ipc-contract.ts is out of date; regenerate it with: {}",
        TypescriptBindings::REGENERATE_COMMAND
    );
}

#[test]
fn committed_bindings_file_contains_no_comment_markers() {
    let committed = std::fs::read_to_string(TypescriptBindings::committed_file_path()).unwrap();

    assert!(
        !committed.contains("//"),
        "the bindings file contains a line comment marker"
    );
    assert!(
        !committed.contains("/*"),
        "the bindings file contains a block comment marker"
    );
}

#[test]
fn regenerated_bindings_contain_no_comment_markers() {
    let regenerated = TypescriptBindings::render().unwrap();

    assert!(!regenerated.contains("//"));
    assert!(!regenerated.contains("/*"));
}

#[test]
fn struct_variant_fields_are_camel_case_in_the_bindings() {
    let regenerated = TypescriptBindings::render().unwrap();

    assert!(regenerated.contains("transferredBytes"));
    assert!(regenerated.contains("errorCode"));
    assert!(!regenerated.contains("transferred_bytes"));
    assert!(!regenerated.contains("error_code"));
}
