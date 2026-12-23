use std::collections::HashSet;

use crate::{ProtocolError, ProtocolLimits, UuidIdentifier};

const TYPE_MEMBER_NAME: &[u8] = b"type";
const TRANSFER_IDENTIFIER_MEMBER_NAME: &[u8] = b"transferIdentifier";

#[derive(Debug, PartialEq, Eq)]
pub(crate) struct LexicalScan {
    pub type_name: Option<String>,
    pub transfer_identifier: Option<UuidIdentifier>,
    pub breaks_lexical_rules: bool,
}

pub struct LexicalScanner<'text> {
    bytes: &'text [u8],
    cursor: usize,
    type_member_text: Option<Vec<u8>>,
    transfer_identifier: Option<UuidIdentifier>,
    requires_type_member: bool,
    breaks_lexical_rules: bool,
}

impl<'text> LexicalScanner<'text> {
    pub fn follows_json_rules(body: &'text [u8]) -> bool {
        Self::scan(body, false).is_ok_and(|scan| !scan.breaks_lexical_rules)
    }

    pub(crate) fn scan(body: &'text [u8], requires_type_member: bool) -> Result<LexicalScan, ProtocolError> {
        std::str::from_utf8(body).map_err(|_| ProtocolError::ProtocolViolation)?;
        let mut scanner = Self {
            bytes: body,
            cursor: 0,
            type_member_text: None,
            transfer_identifier: None,
            requires_type_member,
            breaks_lexical_rules: false,
        };
        scanner.skip_whitespace();
        ProtocolError::violation_unless(scanner.peek() == Some(b'{'))?;
        scanner.scan_object(1)?;
        scanner.skip_whitespace();
        ProtocolError::violation_unless(scanner.cursor == body.len())?;
        ProtocolError::violation_unless(!requires_type_member || scanner.type_member_text.is_some())?;
        Ok(LexicalScan {
            type_name: scanner.type_member_text.and_then(|text| String::from_utf8(text).ok()),
            transfer_identifier: scanner.transfer_identifier,
            breaks_lexical_rules: scanner.breaks_lexical_rules,
        })
    }

    fn peek(&self) -> Option<u8> {
        self.bytes.get(self.cursor).copied()
    }

    fn skip_whitespace(&mut self) {
        while matches!(self.peek(), Some(b' ' | b'\t' | b'\n' | b'\r')) {
            self.cursor += 1;
        }
    }

    fn expect(&mut self, expected: u8) -> Result<(), ProtocolError> {
        ProtocolError::violation_unless(self.peek() == Some(expected))?;
        self.cursor += 1;
        Ok(())
    }

    fn scan_value(&mut self, depth: usize) -> Result<(), ProtocolError> {
        match self.peek().ok_or(ProtocolError::ProtocolViolation)? {
            b'{' => self.scan_object(depth + 1),
            b'[' => self.scan_array(depth + 1),
            b'"' => self.scan_string().map(|_| ()),
            b'-' | b'0'..=b'9' => self.scan_number(),
            b't' => self.scan_literal(b"true"),
            b'f' => self.scan_literal(b"false"),
            b'n' => {
                self.breaks_lexical_rules = true;
                self.scan_literal(b"null")
            }
            _ => Err(ProtocolError::ProtocolViolation),
        }
    }

    fn scan_object(&mut self, depth: usize) -> Result<(), ProtocolError> {
        ProtocolError::violation_unless(depth <= ProtocolLimits::MAXIMUM_JSON_NESTING_DEPTH)?;
        self.expect(b'{')?;
        let mut names = HashSet::new();
        self.skip_whitespace();
        if self.peek() == Some(b'}') {
            self.cursor += 1;
            return Ok(());
        }
        loop {
            self.skip_whitespace();
            let name = self.scan_string()?;
            self.skip_whitespace();
            self.expect(b':')?;
            self.skip_whitespace();
            let is_top_level_transfer_identifier = depth == 1 && name == TRANSFER_IDENTIFIER_MEMBER_NAME;
            if depth == 1 && self.requires_type_member && name == TYPE_MEMBER_NAME {
                ProtocolError::violation_unless(self.type_member_text.is_none() && self.peek() == Some(b'"'))?;
                self.type_member_text = Some(self.scan_string()?);
            } else if is_top_level_transfer_identifier && self.peek() == Some(b'"') {
                let text = self.scan_string()?;
                self.transfer_identifier = String::from_utf8(text)
                    .ok()
                    .and_then(|text| UuidIdentifier::new(text).ok());
            } else {
                self.scan_value(depth)?;
            }
            let is_repeated = !names.insert(name);
            self.breaks_lexical_rules |= is_repeated;
            if is_repeated && is_top_level_transfer_identifier {
                self.transfer_identifier = None;
            }
            self.skip_whitespace();
            match self.peek() {
                Some(b',') => self.cursor += 1,
                Some(b'}') => {
                    self.cursor += 1;
                    return Ok(());
                }
                _ => return Err(ProtocolError::ProtocolViolation),
            }
        }
    }

    fn scan_array(&mut self, depth: usize) -> Result<(), ProtocolError> {
        ProtocolError::violation_unless(depth <= ProtocolLimits::MAXIMUM_JSON_NESTING_DEPTH)?;
        self.expect(b'[')?;
        self.skip_whitespace();
        if self.peek() == Some(b']') {
            self.cursor += 1;
            return Ok(());
        }
        loop {
            self.skip_whitespace();
            self.scan_value(depth)?;
            self.skip_whitespace();
            match self.peek() {
                Some(b',') => self.cursor += 1,
                Some(b']') => {
                    self.cursor += 1;
                    return Ok(());
                }
                _ => return Err(ProtocolError::ProtocolViolation),
            }
        }
    }

    fn scan_literal(&mut self, literal: &[u8]) -> Result<(), ProtocolError> {
        ProtocolError::violation_unless(self.bytes[self.cursor..].starts_with(literal))?;
        self.cursor += literal.len();
        Ok(())
    }

    fn scan_digits(&mut self) -> Result<usize, ProtocolError> {
        let start = self.cursor;
        while self.peek().is_some_and(|byte| byte.is_ascii_digit()) {
            self.cursor += 1;
        }
        ProtocolError::violation_unless(self.cursor > start)?;
        Ok(self.cursor - start)
    }

    fn scan_number(&mut self) -> Result<(), ProtocolError> {
        let is_negative = self.peek() == Some(b'-');
        if is_negative {
            self.cursor += 1;
        }
        let integer_start = self.cursor;
        if self.peek() == Some(b'0') {
            self.cursor += 1;
        } else {
            self.scan_digits()?;
        }
        let integer_digits = &self.bytes[integer_start..self.cursor];
        let mut is_plain_integer = !is_negative;
        if self.peek() == Some(b'.') {
            self.cursor += 1;
            self.scan_digits()?;
            is_plain_integer = false;
        }
        if matches!(self.peek(), Some(b'e' | b'E')) {
            self.cursor += 1;
            if matches!(self.peek(), Some(b'+' | b'-')) {
                self.cursor += 1;
            }
            self.scan_digits()?;
            is_plain_integer = false;
        }
        let within_range = std::str::from_utf8(integer_digits)
            .ok()
            .and_then(|digits| digits.parse::<u64>().ok())
            .is_some_and(|value| value <= ProtocolLimits::MAXIMUM_JSON_INTEGER);
        self.breaks_lexical_rules |= !(is_plain_integer && within_range);
        Ok(())
    }

    fn scan_string(&mut self) -> Result<Vec<u8>, ProtocolError> {
        self.expect(b'"')?;
        let mut decoded = Vec::new();
        let mut pending_high_surrogate = None;
        loop {
            let byte = self.peek().ok_or(ProtocolError::ProtocolViolation)?;
            self.cursor += 1;
            match byte {
                b'"' => break,
                0x00..=0x1f => return Err(ProtocolError::ProtocolViolation),
                b'\\' => {
                    let code_unit = self.scan_escape()?;
                    self.accept_code_unit(code_unit, &mut pending_high_surrogate, &mut decoded);
                }
                other => {
                    self.keep_unpaired(&mut pending_high_surrogate, &mut decoded);
                    decoded.push(other);
                }
            }
        }
        self.keep_unpaired(&mut pending_high_surrogate, &mut decoded);
        Ok(decoded)
    }

    fn keep_unpaired(&mut self, pending_high_surrogate: &mut Option<u16>, decoded: &mut Vec<u8>) {
        if let Some(surrogate) = pending_high_surrogate.take() {
            self.keep_surrogate(surrogate, decoded);
        }
    }

    fn keep_surrogate(&mut self, surrogate: u16, decoded: &mut Vec<u8>) {
        self.breaks_lexical_rules = true;
        let [high, low] = surrogate.to_be_bytes();
        decoded.extend_from_slice(&[
            0xe0 | (high >> 4),
            0x80 | ((high & 0x0f) << 2) | (low >> 6),
            0x80 | (low & 0x3f),
        ]);
    }

    fn accept_code_unit(&mut self, code_unit: u16, pending_high_surrogate: &mut Option<u16>, decoded: &mut Vec<u8>) {
        let pair = match (*pending_high_surrogate, code_unit) {
            (Some(high), 0xdc00..=0xdfff) => char::decode_utf16([high, code_unit]).next().and_then(Result::ok),
            _ => None,
        };
        if let Some(character) = pair {
            *pending_high_surrogate = None;
            decoded.extend_from_slice(character.encode_utf8(&mut [0; 4]).as_bytes());
            return;
        }
        self.keep_unpaired(pending_high_surrogate, decoded);
        match code_unit {
            0xd800..=0xdbff => *pending_high_surrogate = Some(code_unit),
            _ => match char::from_u32(u32::from(code_unit)) {
                Some(character) => decoded.extend_from_slice(character.encode_utf8(&mut [0; 4]).as_bytes()),
                None => self.keep_surrogate(code_unit, decoded),
            },
        }
    }

    fn scan_escape(&mut self) -> Result<u16, ProtocolError> {
        let escape = self.peek().ok_or(ProtocolError::ProtocolViolation)?;
        self.cursor += 1;
        let simple = match escape {
            b'"' => b'"',
            b'\\' => b'\\',
            b'/' => b'/',
            b'b' => 0x08,
            b'f' => 0x0c,
            b'n' => b'\n',
            b'r' => b'\r',
            b't' => b'\t',
            b'u' => return self.scan_unicode_escape(),
            _ => return Err(ProtocolError::ProtocolViolation),
        };
        Ok(u16::from(simple))
    }

    fn scan_unicode_escape(&mut self) -> Result<u16, ProtocolError> {
        let digits = self
            .bytes
            .get(self.cursor..self.cursor + 4)
            .ok_or(ProtocolError::ProtocolViolation)?;
        let text = std::str::from_utf8(digits).map_err(|_| ProtocolError::ProtocolViolation)?;
        ProtocolError::violation_unless(text.bytes().all(|byte| byte.is_ascii_hexdigit()))?;
        self.cursor += 4;
        u16::from_str_radix(text, 16).map_err(|_| ProtocolError::ProtocolViolation)
    }
}

#[cfg(test)]
mod tests {
    use super::{LexicalScan, LexicalScanner};

    const IDENTIFIER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";

    fn scan(members: &str) -> LexicalScan {
        let body = format!(r#"{{"type":"transferContinue",{members}}}"#);
        LexicalScanner::scan(body.as_bytes(), true).unwrap()
    }

    fn identifier_of(members: &str) -> Option<String> {
        scan(members)
            .transfer_identifier
            .map(|identifier| identifier.as_text().to_owned())
    }

    #[test]
    fn a_member_name_with_an_unpaired_surrogate_is_never_the_type_member() {
        for name in [r"ty\ud800pe", r"type\udc00", r"\ud800type", r"ty\ud800\npe"] {
            let body = format!(r#"{{"{name}":"transferContinue"}}"#);

            assert!(LexicalScanner::scan(body.as_bytes(), true).is_err(), "{name}");
            assert_eq!(
                scan(&format!(r#""{name}":"error""#)).type_name.as_deref(),
                Some("transferContinue")
            );
        }
    }

    #[test]
    fn a_type_value_with_an_unpaired_surrogate_names_no_type() {
        let body = br#"{"type":"transfer\ud800Continue"}"#;

        let scanned = LexicalScanner::scan(body, true).unwrap();

        assert_eq!(scanned.type_name, None);
        assert!(scanned.breaks_lexical_rules);
    }

    #[test]
    fn every_surrogate_keeps_its_own_generalized_utf8_form_at_its_position() {
        let mut scanner = LexicalScanner {
            bytes: br#""a\ud800\nb\udfff\ud800\ud800\udc00""#,
            cursor: 0,
            type_member_text: None,
            transfer_identifier: None,
            requires_type_member: false,
            breaks_lexical_rules: false,
        };

        let decoded = scanner.scan_string().unwrap();

        let expected: &[u8] = b"a\xed\xa0\x80\nb\xed\xbf\xbf\xed\xa0\x80\xf0\x90\x80\x80";
        assert_eq!(decoded, expected);
        assert!(scanner.breaks_lexical_rules);
    }

    #[test]
    fn a_surrogate_pair_in_a_name_equals_the_character_itself() {
        assert!(LexicalScanner::follows_json_rules(
            br#"{"\ud83d\ude00":1,"\ud83d\ude01":1}"#
        ));
        assert!(!LexicalScanner::follows_json_rules(
            "{\"\\ud83d\\ude00\":1,\"\u{1f600}\":1}".as_bytes()
        ));
    }

    #[test]
    fn a_transfer_identifier_is_readable_exactly_once_at_the_top_level_in_uuid_form() {
        let member = format!(r#""transferIdentifier":"{IDENTIFIER}""#);
        let escaped = format!(r#""transfer\u0049dentifier":"\u0036{}""#, &IDENTIFIER[1..]);
        for readable in [
            member.clone(),
            escaped,
            format!(r#"{member},"extra":1e999"#),
            format!(r#"{member},"extra":"\ud800""#),
            format!(r#""extra":{{"transferIdentifier":"x"}},{member}"#),
            format!(r#"{member},"transferIdentifier\ud800":"x""#),
        ] {
            assert_eq!(identifier_of(&readable).as_deref(), Some(IDENTIFIER), "{readable}");
        }
        for unreadable in [
            r#""extra":1"#.to_owned(),
            format!("{member},{member}"),
            format!(r#"{member},"transferIdentifier":5"#),
            format!(r#""transferIdentifier":5,{member}"#),
            format!("{member},{member},{member}"),
            format!(r#""extra":{{{member}}}"#),
            format!(r#""transferIdentif\ud800ier":"{IDENTIFIER}""#),
            format!(r#""transferIdentifier":"{IDENTIFIER}\ud800""#),
            format!(r#""transferIdentifier":"{}""#, IDENTIFIER.to_uppercase()),
            r#""transferIdentifier":null"#.to_owned(),
            format!(r#""transferIdentifier":["{IDENTIFIER}"]"#),
        ] {
            assert_eq!(identifier_of(&unreadable), None, "{unreadable}");
        }
    }

    #[test]
    fn a_repeated_name_inside_a_nested_unknown_member_breaks_the_json_rules() {
        assert!(LexicalScanner::follows_json_rules(br#"{"a":{"b":[{"c":1}]}}"#));
        assert!(!LexicalScanner::follows_json_rules(
            br#"{"a":{"b":[{"c":1,"\u0063":2}]}}"#
        ));
    }

    #[test]
    fn nesting_deeper_than_eight_levels_and_a_top_level_array_break_the_json_rules() {
        let eight_levels = br#"{"a":{"a":{"a":{"a":{"a":{"a":{"a":[]}}}}}}}"#;
        let nine_levels = br#"{"a":{"a":{"a":{"a":{"a":{"a":{"a":[[]]}}}}}}}"#;

        assert!(LexicalScanner::follows_json_rules(eight_levels));
        assert!(!LexicalScanner::follows_json_rules(nine_levels));
        assert!(!LexicalScanner::follows_json_rules(br#"["control"]"#));
    }
}
