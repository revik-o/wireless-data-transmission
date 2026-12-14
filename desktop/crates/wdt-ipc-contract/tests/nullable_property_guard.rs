use wdt_ipc_contract::TypescriptBindings;

fn nullable_declarations(typescript: &str) -> Vec<String> {
    let characters: Vec<char> = typescript.chars().collect();
    let mut violations = Vec::new();
    let mut position = 0;
    while position < characters.len() {
        let character = characters[position];
        if character == '"' {
            position = end_of_string_literal(&characters, position);
            continue;
        }
        let starts_word =
            is_word_character(character) && (position == 0 || !is_word_character(characters[position - 1]));
        if !starts_word {
            position += 1;
            continue;
        }
        let word_end = end_of_word(&characters, position);
        let word: String = characters[position..word_end].iter().collect();
        if word == "type"
            && let Some((alias_name, type_start)) = alias_header(&characters, word_end)
        {
            let alias_type = type_text(&characters, type_start);
            if has_null_member(&alias_type) {
                violations.push(format!("alias {alias_name} = {alias_type}"));
            }
            position = type_start;
            continue;
        }
        let (is_optional, colon_position) = match characters.get(word_end) {
            Some('?') => (true, word_end + 1),
            _ => (false, word_end),
        };
        if characters.get(colon_position) != Some(&':') {
            position = word_end;
            continue;
        }
        let type_start = colon_position + 1;
        let property_type = type_text(&characters, type_start);
        if has_null_member(&property_type) && !is_optional {
            violations.push(format!("{word}: {property_type}"));
        }
        position = type_start;
    }
    violations
}

fn is_word_character(character: char) -> bool {
    character.is_alphanumeric() || character == '_'
}

fn end_of_word(characters: &[char], start: usize) -> usize {
    let mut position = start;
    while position < characters.len() && is_word_character(characters[position]) {
        position += 1;
    }
    position
}

fn skip_whitespace(characters: &[char], start: usize) -> usize {
    let mut position = start;
    while position < characters.len() && characters[position].is_whitespace() {
        position += 1;
    }
    position
}

fn alias_header(characters: &[char], after_type_keyword: usize) -> Option<(String, usize)> {
    let name_start = skip_whitespace(characters, after_type_keyword);
    if name_start == after_type_keyword {
        return None;
    }
    let name_end = end_of_word(characters, name_start);
    if name_end == name_start {
        return None;
    }
    let equals_position = skip_whitespace(characters, name_end);
    if characters.get(equals_position) != Some(&'=') {
        return None;
    }
    let name: String = characters[name_start..name_end].iter().collect();
    Some((name, equals_position + 1))
}

fn end_of_string_literal(characters: &[char], opening_quote: usize) -> usize {
    let mut position = opening_quote + 1;
    while position < characters.len() {
        match characters[position] {
            '\\' => position += 2,
            '"' => return position + 1,
            _ => position += 1,
        }
    }
    characters.len()
}

fn end_of_property_type(characters: &[char], start: usize) -> usize {
    let mut depth = 0_usize;
    let mut position = start;
    while position < characters.len() {
        match characters[position] {
            '"' => {
                position = end_of_string_literal(characters, position);
                continue;
            }
            '{' | '[' | '(' | '<' => depth += 1,
            '}' | ']' | ')' | '>' => {
                if depth == 0 {
                    return position;
                }
                depth -= 1;
            }
            ',' | ';' if depth == 0 => return position,
            _ => {}
        }
        position += 1;
    }
    characters.len()
}

fn type_text(characters: &[char], start: usize) -> String {
    let end = end_of_property_type(characters, start);
    characters[start..end].iter().collect::<String>().trim().to_owned()
}

fn has_null_member(type_text: &str) -> bool {
    let characters: Vec<char> = type_text.chars().collect();
    let mut depth = 0_usize;
    let mut member_start = 0;
    let mut position = 0;
    while position <= characters.len() {
        let at_end = position == characters.len();
        let character = if at_end { '|' } else { characters[position] };
        if !at_end && character == '"' {
            position = end_of_string_literal(&characters, position);
            continue;
        }
        match character {
            '{' | '[' | '(' | '<' => depth += 1,
            '}' | ']' | ')' | '>' => depth = depth.saturating_sub(1),
            '|' if depth == 0 => {
                let member: String = characters[member_start..position].iter().collect();
                if member.trim() == "null" {
                    return true;
                }
                member_start = position + 1;
            }
            _ => {}
        }
        position += 1;
    }
    false
}

#[test]
fn flags_a_nullable_property_that_is_not_optional() {
    let violations = nullable_declarations("export type Sample = {\n\ttitle: string | null,\n};\n");

    assert_eq!(violations, vec!["title: string | null".to_owned()]);
}

#[test]
fn flags_a_nullable_property_inside_an_inline_variant() {
    let violations = nullable_declarations(
        "export type Sample = { type: \"failed\"; errorCode: string | null } | { type: \"queued\" };\n",
    );

    assert_eq!(violations, vec!["errorCode: string | null".to_owned()]);
}

#[test]
fn flags_a_nullable_property_nested_in_an_object_type_without_blaming_the_outer_property() {
    let violations = nullable_declarations("export type Sample = {\n\touter: { inner: number | null },\n};\n");

    assert_eq!(violations, vec!["inner: number | null".to_owned()]);
}

#[test]
fn flags_null_in_the_middle_of_a_union() {
    let violations = nullable_declarations("export type Sample = {\n\tvalue: string | null | number,\n};\n");

    assert_eq!(violations, vec!["value: string | null | number".to_owned()]);
}

#[test]
fn flags_a_nullable_top_level_alias() {
    let violations = nullable_declarations("export type DisplayLabel = string | null;\n");

    assert_eq!(violations, vec!["alias DisplayLabel = string | null".to_owned()]);
}

#[test]
fn flags_an_alias_with_null_in_the_middle_of_its_union() {
    let violations = nullable_declarations("export type Mixed = \"a\" | null | \"b\";\n");

    assert_eq!(violations, vec!["alias Mixed = \"a\" | null | \"b\"".to_owned()]);
}

#[test]
fn accepts_an_optional_nullable_property() {
    let violations = nullable_declarations("export type Sample = {\n\ttitle?: string | null,\n};\n");

    assert_eq!(violations, Vec::<String>::new());
}

#[test]
fn accepts_properties_and_aliases_that_are_not_nullable() {
    let violations = nullable_declarations(
        "export type Sample = {\n\ttitle: string,\n\tvalues: (string | null)[],\n\tlabel: \"a | null\",\n};\nexport type Choice = { type: \"a\" } | { type: \"b\" };\n",
    );

    assert_eq!(violations, Vec::<String>::new());
}

#[test]
fn committed_bindings_have_no_nullable_declaration_without_the_optional_marker() {
    let committed = std::fs::read_to_string(TypescriptBindings::committed_file_path()).unwrap();

    let violations = nullable_declarations(&committed);

    assert!(
        violations.is_empty(),
        "committed bindings declare a required `T | null` property or a nullable alias (an f32 or f64 field, a tuple \
         Option, or an Option that lacks #[serde(default, skip_serializing_if = \"Option::is_none\")]): {violations:?}"
    );
}

#[test]
fn regenerated_bindings_have_no_nullable_declaration_without_the_optional_marker() {
    let regenerated = TypescriptBindings::render().unwrap();

    let violations = nullable_declarations(&regenerated);

    assert!(
        violations.is_empty(),
        "regenerated bindings declare a required `T | null` property or a nullable alias (an f32 or f64 field, a tuple \
         Option, or an Option that lacks #[serde(default, skip_serializing_if = \"Option::is_none\")]): {violations:?}"
    );
}
