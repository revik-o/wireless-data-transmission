use std::error::Error;
use std::fs;
use std::io;
use std::path::{Path, PathBuf};

use proc_macro2::Span;
use syn::punctuated::Punctuated;
use syn::{Attribute, Expr, ExprLit, Lit, Meta, MetaList, Token};

pub struct ParsedSource {
    pub file: PathBuf,
    pub syntax: syn::File,
}

#[derive(bon::Builder)]
pub struct AttributeItem {
    pub attribute_name: String,
    pub key: String,
    pub value: Option<String>,
}

pub fn parse_contract_sources() -> Result<Vec<ParsedSource>, Box<dyn Error>> {
    let source_directory = Path::new(env!("CARGO_MANIFEST_DIR")).join("src");
    let mut sources = Vec::new();
    for file in source_files(&source_directory)? {
        let syntax = syn::parse_file(&fs::read_to_string(&file)?)?;
        sources.push(ParsedSource { file, syntax });
    }
    Ok(sources)
}

pub fn attribute_items(attribute: &Attribute) -> Result<Vec<AttributeItem>, syn::Error> {
    let mut items = Vec::new();
    collect_meta_items(&attribute.meta, &mut items)?;
    Ok(items)
}

pub fn describe_violation(file: &Path, span: Span, message: &str) -> String {
    format!("{}:{} {message}", file.display(), span.start().line)
}

fn source_files(directory: &Path) -> io::Result<Vec<PathBuf>> {
    let mut files = Vec::new();
    for entry in fs::read_dir(directory)? {
        let path = entry?.path();
        if path.is_dir() {
            files.extend(source_files(&path)?);
        } else if path.extension().is_some_and(|extension| extension == "rs") {
            files.push(path);
        }
    }
    files.sort();
    Ok(files)
}

fn collect_meta_items(meta: &Meta, items: &mut Vec<AttributeItem>) -> Result<(), syn::Error> {
    let Meta::List(list) = meta else {
        return Ok(());
    };
    let Some(attribute_name) = list.path.get_ident().map(ToString::to_string) else {
        return Ok(());
    };
    match attribute_name.as_str() {
        "serde" | "specta" => collect_nested_items(list, &attribute_name, items),
        "cfg_attr" => {
            let arguments = list.parse_args_with(Punctuated::<Meta, Token![,]>::parse_terminated)?;
            for conditional_meta in arguments.iter().skip(1) {
                collect_meta_items(conditional_meta, items)?;
            }
            Ok(())
        }
        _ => Ok(()),
    }
}

fn collect_nested_items(
    list: &MetaList,
    attribute_name: &str,
    items: &mut Vec<AttributeItem>,
) -> Result<(), syn::Error> {
    list.parse_nested_meta(|nested| {
        let key = nested
            .path
            .segments
            .last()
            .map(|segment| segment.ident.to_string())
            .unwrap_or_default();
        let mut value = None;
        if nested.input.peek(Token![=]) {
            let expression: Expr = nested.value()?.parse()?;
            if let Expr::Lit(ExprLit {
                lit: Lit::Str(text), ..
            }) = expression
            {
                value = Some(text.value());
            }
        } else if nested.input.peek(syn::token::Paren) {
            nested.parse_nested_meta(|inner| {
                if inner.input.peek(Token![=]) {
                    let _: Expr = inner.value()?.parse()?;
                }
                Ok(())
            })?;
        }
        items.push(
            AttributeItem::builder()
                .attribute_name(attribute_name.to_owned())
                .key(key)
                .maybe_value(value)
                .build(),
        );
        Ok(())
    })
}
