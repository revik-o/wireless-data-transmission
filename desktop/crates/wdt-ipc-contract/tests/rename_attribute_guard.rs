use std::path::Path;

use proc_macro2::Span;
use syn::spanned::Spanned;
use syn::visit::{self, Visit};
use syn::{Attribute, Field, ItemEnum, ItemStruct, Variant};

#[path = "support/contract_sources.rs"]
mod contract_sources;

use contract_sources::{attribute_items, describe_violation, parse_contract_sources};

struct RenameVisitor<'file> {
    file: &'file Path,
    violations: Vec<String>,
}

impl RenameVisitor<'_> {
    fn check(&mut self, attributes: &[Attribute], owner_name: &str, owner_span: Span) {
        for attribute in attributes {
            match attribute_items(attribute) {
                Ok(items) => {
                    for item in items.iter().filter(|item| item.key == "rename") {
                        let new_name = item
                            .value
                            .as_deref()
                            .map_or_else(String::new, |value| format!(" to \"{value}\""));
                        self.violations.push(describe_violation(
                            self.file,
                            owner_span,
                            &format!("`{owner_name}` has a per-item {} rename{new_name}", item.attribute_name),
                        ));
                    }
                }
                Err(error) => self.violations.push(describe_violation(
                    self.file,
                    owner_span,
                    &format!("an attribute of `{owner_name}` is unreadable: {error}"),
                )),
            }
        }
    }
}

impl<'ast> Visit<'ast> for RenameVisitor<'_> {
    fn visit_item_struct(&mut self, item: &'ast ItemStruct) {
        self.check(&item.attrs, &item.ident.to_string(), item.ident.span());
        visit::visit_item_struct(self, item);
    }

    fn visit_item_enum(&mut self, item: &'ast ItemEnum) {
        self.check(&item.attrs, &item.ident.to_string(), item.ident.span());
        visit::visit_item_enum(self, item);
    }

    fn visit_variant(&mut self, variant: &'ast Variant) {
        self.check(&variant.attrs, &variant.ident.to_string(), variant.ident.span());
        visit::visit_variant(self, variant);
    }

    fn visit_field(&mut self, field: &'ast Field) {
        let (name, span) = field.ident.as_ref().map_or_else(
            || ("tuple field".to_owned(), field.ty.span()),
            |identifier| (identifier.to_string(), identifier.span()),
        );
        self.check(&field.attrs, &name, span);
        visit::visit_field(self, field);
    }
}

fn violations_of(source: &str) -> Vec<String> {
    let file = Path::new("sample.rs");
    match syn::parse_file(source) {
        Ok(syntax) => {
            let mut visitor = RenameVisitor {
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

#[test]
fn flags_a_serde_rename_on_a_field_and_names_the_field() {
    let violations =
        violations_of("pub struct Sample {\n    #[serde(rename = \"other\")]\n    pub first_value: u32,\n}\n");

    assert_eq!(
        violations,
        vec!["sample.rs:3 `first_value` has a per-item serde rename to \"other\"".to_owned()]
    );
}

#[test]
fn flags_specta_rename_rename_with_directions_and_rename_inside_a_conditional_attribute() {
    let violations = violations_of(
        "pub enum Sample {\n    #[specta(rename = \"x\")]\n    VariantOne,\n    #[serde(default, rename(serialize = \"y\"))]\n    VariantTwo,\n}\npub struct Other {\n    #[cfg_attr(all(), serde(rename = \"peer\"))]\n    peer_fingerprint: String,\n}\n",
    );

    assert_eq!(
        violations,
        vec![
            "sample.rs:3 `VariantOne` has a per-item specta rename to \"x\"".to_owned(),
            "sample.rs:5 `VariantTwo` has a per-item serde rename".to_owned(),
            "sample.rs:9 `peer_fingerprint` has a per-item serde rename to \"peer\"".to_owned(),
        ]
    );
}

#[test]
fn flags_a_container_level_rename() {
    let violations = violations_of("#[serde(rename = \"Other\")]\npub struct Sample {}\n");

    assert_eq!(
        violations,
        vec!["sample.rs:2 `Sample` has a per-item serde rename to \"Other\"".to_owned()]
    );
}

#[test]
fn allows_container_level_rename_all_and_rename_all_fields() {
    let violations = violations_of(
        "#[serde(tag = \"type\", rename_all = \"camelCase\", rename_all_fields = \"camelCase\")]\npub enum Sample {}\n",
    );

    assert_eq!(violations, Vec::<String>::new());
}

#[test]
fn ignores_the_word_rename_in_strings() {
    let violations = violations_of(
        "pub struct Sample {\n    #[serde(default)]\n    note: String,\n}\nconst TEXT: &str = \"#[serde(rename = 1)]\";\n",
    );

    assert_eq!(violations, Vec::<String>::new());
}

#[test]
fn wdt_ipc_contract_sources_use_no_per_item_rename_attribute() {
    let mut violations = Vec::new();
    for source in parse_contract_sources().unwrap() {
        let mut visitor = RenameVisitor {
            file: &source.file,
            violations: Vec::new(),
        };
        visitor.visit_file(&source.syntax);
        violations.extend(visitor.violations);
    }

    assert!(
        violations.is_empty(),
        "per-item rename attributes hide names from the style gate; use rename_all or rename_all_fields instead: {violations:?}"
    );
}
