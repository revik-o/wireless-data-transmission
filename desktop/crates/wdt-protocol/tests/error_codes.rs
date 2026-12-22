#[cfg(test)]
mod error_codes {
    use std::path::Path;

    use serde_json::Value;
    use wdt_protocol::{ErrorCode, RecoveryClass};

    fn schema_error_codes() -> Vec<String> {
        let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../docs/protocol/schemas/common.schema.json");
        let schema: Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
        let names = schema["$defs"]["errorCode"]["enum"].as_array().unwrap();
        names.iter().map(|name| name.as_str().unwrap().to_owned()).collect()
    }

    #[test]
    fn every_error_code_of_the_schema_is_a_variant_in_the_same_order() {
        let wire_names: Vec<String> = ErrorCode::ALL
            .iter()
            .map(|code| serde_json::to_value(code).unwrap().as_str().unwrap().to_owned())
            .collect();

        assert_eq!(wire_names, schema_error_codes());
    }

    #[test]
    fn recovery_classes_follow_section_nine_of_the_protocol() {
        let class_of = |code: ErrorCode| code.recovery_class();

        assert_eq!(class_of(ErrorCode::DuplicateSession), Some(RecoveryClass::Transient));
        assert_eq!(class_of(ErrorCode::InsufficientStorage), Some(RecoveryClass::NeedsUser));
        assert_eq!(class_of(ErrorCode::PathRejected), Some(RecoveryClass::PerEntry));
        assert_eq!(class_of(ErrorCode::MalformedMessage), Some(RecoveryClass::Permanent));
        assert_eq!(class_of(ErrorCode::LimitExceeded), None);
        assert_eq!(class_of(ErrorCode::UnexpectedMessage), None);
    }

    #[test]
    fn only_codes_that_depend_on_where_they_appear_or_carry_no_outcome_have_no_class() {
        let without_class: Vec<ErrorCode> = ErrorCode::ALL
            .into_iter()
            .filter(|code| code.recovery_class().is_none())
            .collect();

        assert_eq!(
            without_class,
            [
                ErrorCode::LimitExceeded,
                ErrorCode::Busy,
                ErrorCode::UnsupportedMessageType,
                ErrorCode::UnexpectedMessage,
                ErrorCode::CallUnsupported
            ]
        );
    }
}
