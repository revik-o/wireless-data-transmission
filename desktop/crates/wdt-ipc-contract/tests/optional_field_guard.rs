use std::path::Path;

use syn::spanned::Spanned;
use syn::visit::{self, Visit};
use syn::{Field, FieldsNamed, FieldsUnnamed, ItemType, PathSegment, Type};

#[path = "support/contract_sources.rs"]
mod contract_sources;

use contract_sources::{attribute_items, describe_violation, parse_contract_sources};

const REQUIRED_SKIP_FUNCTION: &str = "Option::is_none";

#[derive(Default)]
struct OptionCounter {
    count: usize,
}

impl<'ast> Visit<'ast> for OptionCounter {
    fn visit_path_segment(&mut self, segment: &'ast PathSegment) {
        if segment.ident == "Option" {
            self.count += 1;
        }
        visit::visit_path_segment(self, segment);
    }
}

fn option_count(field_type: &Type) -> usize {
    let mut counter = OptionCounter::default();
    counter.visit_type(field_type);
    counter.count
}

fn is_direct_option(field_type: &Type) -> bool {
    matches!(field_type, Type::Path(type_path) if type_path.qself.is_none()
        && type_path.path.segments.last().is_some_and(|segment| segment.ident == "Option"))
}

struct OptionalFieldVisitor<'file> {
    file: &'file Path,
    violations: Vec<String>,
}

impl OptionalFieldVisitor<'_> {
    fn report(&mut self, span: proc_macro2::Span, message: &str) {
        self.violations.push(describe_violation(self.file, span, message));
    }

    fn check_named_field(&mut self, field: &Field) {
        let Some(identifier) = &field.ident else {
            return;
        };
        let count = option_count(&field.ty);
        if count == 0 {
            return;
        }
        if !is_direct_option(&field.ty) || count > 1 {
            self.report(
                identifier.span(),
                &format!("`{identifier}` nests Option inside another type, so a null cannot be omitted"),
            );
            return;
        }
        let mut has_default = false;
        let mut has_skip = false;
        for attribute in &field.attrs {
            match attribute_items(attribute) {
                Ok(items) => {
                    for item in items.iter().filter(|item| item.attribute_name == "serde") {
                        has_default |= item.key == "default";
                        has_skip |=
                            item.key == "skip_serializing_if" && item.value.as_deref() == Some(REQUIRED_SKIP_FUNCTION);
                    }
                }
                Err(error) => self.report(
                    attribute.span(),
                    &format!("attribute of `{identifier}` is unreadable: {error}"),
                ),
            }
        }
        let mut missing = Vec::new();
        if !has_default {
            missing.push("default");
        }
        if !has_skip {
            missing.push("skip_serializing_if = \"Option::is_none\"");
        }
        if !missing.is_empty() {
            self.report(
                identifier.span(),
                &format!("`{identifier}` lacks {}", missing.join(" and ")),
            );
        }
    }
}

impl<'ast> Visit<'ast> for OptionalFieldVisitor<'_> {
    fn visit_fields_named(&mut self, fields: &'ast FieldsNamed) {
        for field in &fields.named {
            self.check_named_field(field);
        }
        visit::visit_fields_named(self, fields);
    }

    fn visit_fields_unnamed(&mut self, fields: &'ast FieldsUnnamed) {
        for field in &fields.unnamed {
            if option_count(&field.ty) > 0 {
                self.report(
                    field.ty.span(),
                    "a tuple field contains Option, so a null cannot be omitted",
                );
            }
        }
        visit::visit_fields_unnamed(self, fields);
    }

    fn visit_item_type(&mut self, alias: &'ast ItemType) {
        if option_count(&alias.ty) > 0 {
            self.report(
                alias.ident.span(),
                &format!(
                    "type alias `{}` hides an Option, so a null cannot be omitted",
                    alias.ident
                ),
            );
        }
        visit::visit_item_type(self, alias);
    }
}

fn optional_field_violations(file: &Path, source: &str) -> Vec<String> {
    match syn::parse_file(source) {
        Ok(syntax) => {
            let mut visitor = OptionalFieldVisitor {
                file,
                violations: Vec::new(),
            };
            visitor.visit_file(&syntax);
            visitor.violations
        }
        Err(error) => vec![describe_violation(
            file,
            error.span(),
            &format!("source is unreadable: {error}"),
        )],
    }
}

fn violations_of(source: &str) -> Vec<String> {
    optional_field_violations(Path::new("sample.rs"), source)
}

#[test]
fn flags_an_option_field_without_any_serde_options() {
    let violations =
        violations_of("pub struct Sample {\n    first_value: u32,\n    display_title: Option<String>,\n}\n");

    assert_eq!(
        violations,
        vec!["sample.rs:3 `display_title` lacks default and skip_serializing_if = \"Option::is_none\"".to_owned()]
    );
}

#[test]
fn flags_an_option_field_that_only_has_default() {
    let violations =
        violations_of("pub struct Sample {\n    #[serde(default)]\n    display_title: Option<String>,\n}\n");

    assert_eq!(
        violations,
        vec!["sample.rs:3 `display_title` lacks skip_serializing_if = \"Option::is_none\"".to_owned()]
    );
}

#[test]
fn flags_an_option_field_that_only_skips_serializing() {
    let violations = violations_of(
        "pub struct Sample {\n    #[serde(skip_serializing_if = \"Option::is_none\")]\n    display_title: Option<String>,\n}\n",
    );

    assert_eq!(violations, vec!["sample.rs:3 `display_title` lacks default".to_owned()]);
}

#[test]
fn accepts_both_options_in_one_attribute_in_two_attributes_and_through_a_conditional_attribute() {
    let violations = violations_of(
        "pub struct Sample {\n    #[serde(default, skip_serializing_if = \"Option::is_none\")]\n    first_title: Option<String>,\n    #[serde(default)]\n    #[serde(skip_serializing_if = \"Option::is_none\")]\n    pub(crate) second_title: Option<u64>,\n    #[cfg_attr(all(), serde(default, skip_serializing_if = \"Option::is_none\"))]\n    third_title: Option<u8>,\n}\n",
    );

    assert_eq!(violations, Vec::<String>::new());
}

#[test]
fn flags_a_fully_qualified_option_path() {
    let violations = violations_of("pub struct Sample {\n    display_title: std::option::Option<String>,\n}\n");

    assert_eq!(
        violations,
        vec!["sample.rs:2 `display_title` lacks default and skip_serializing_if = \"Option::is_none\"".to_owned()]
    );
}

#[test]
fn flags_option_fields_inside_struct_variants_of_an_enum() {
    let violations = violations_of(
        "pub enum Sample {\n    Queued,\n    Failed {\n        error_code: String,\n        detail: Option<String>,\n    },\n}\n",
    );

    assert_eq!(
        violations,
        vec!["sample.rs:5 `detail` lacks default and skip_serializing_if = \"Option::is_none\"".to_owned()]
    );
}

#[test]
fn flags_an_option_in_a_tuple_struct() {
    let violations = violations_of("pub struct DisplayLabel(Option<String>);\n");

    assert_eq!(
        violations,
        vec!["sample.rs:1 a tuple field contains Option, so a null cannot be omitted".to_owned()]
    );
}

#[test]
fn flags_an_option_in_a_tuple_variant() {
    let violations = violations_of("pub enum Sample {\n    Label(std::option::Option<String>),\n}\n");

    assert_eq!(
        violations,
        vec!["sample.rs:2 a tuple field contains Option, so a null cannot be omitted".to_owned()]
    );
}

#[test]
fn flags_an_option_nested_in_another_type_and_in_an_alias() {
    let violations =
        violations_of("pub struct Sample {\n    values: Vec<Option<String>>,\n}\npub type Label = Option<String>;\n");

    assert_eq!(
        violations,
        vec![
            "sample.rs:2 `values` nests Option inside another type, so a null cannot be omitted".to_owned(),
            "sample.rs:4 type alias `Label` hides an Option, so a null cannot be omitted".to_owned(),
        ]
    );
}

#[test]
fn ignores_non_option_fields_option_in_strings_and_option_in_function_signatures() {
    let violations = violations_of(
        "pub struct Sample {\n    title: String,\n    note: &'static str,\n}\nimpl Sample {\n    pub fn find(&self, key: Option<&str>) -> Option<&str> {\n        let text = \"struct Fake { value: Option<u8> }\";\n        key\n    }\n}\n",
    );

    assert_eq!(violations, Vec::<String>::new());
}

#[test]
fn wdt_ipc_contract_sources_give_every_option_field_the_omit_when_absent_options() {
    let mut violations = Vec::new();
    for source in parse_contract_sources().unwrap() {
        let mut visitor = OptionalFieldVisitor {
            file: &source.file,
            violations: Vec::new(),
        };
        visitor.visit_file(&source.syntax);
        violations.extend(visitor.violations);
    }

    assert!(
        violations.is_empty(),
        "IPC optional fields must be omitted when absent, never sent as null (D-49): {violations:?}"
    );
}
