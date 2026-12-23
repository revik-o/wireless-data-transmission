use std::collections::HashSet;

use crate::{ProtocolError, ProtocolLimits};

const TYPE_MEMBER_NAME: &str = "type";

#[derive(Debug, PartialEq, Eq)]
pub(crate) struct LexicalScan {
    pub type_name: Option<String>,
    pub type_name_is_well_formed: bool,
    pub breaks_lexical_rules: bool,
}

pub struct LexicalScanner<'text> {
    bytes: &'text [u8],
    cursor: usize,
    type_name: Option<String>,
    type_name_is_well_formed: bool,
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
            type_name: None,
            type_name_is_well_formed: true,
            requires_type_member,
            breaks_lexical_rules: false,
        };
        scanner.skip_whitespace();
        ProtocolError::violation_unless(scanner.peek() == Some(b'{'))?;
        scanner.scan_object(1)?;
        scanner.skip_whitespace();
        ProtocolError::violation_unless(scanner.cursor == body.len())?;
        ProtocolError::violation_unless(!requires_type_member || scanner.type_name.is_some())?;
        Ok(LexicalScan {
            type_name: scanner.type_name,
            type_name_is_well_formed: scanner.type_name_is_well_formed,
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
            if depth == 1 && self.requires_type_member && name == TYPE_MEMBER_NAME {
                ProtocolError::violation_unless(self.type_name.is_none() && self.peek() == Some(b'"'))?;
                let breaks_before = std::mem::take(&mut self.breaks_lexical_rules);
                self.type_name = Some(self.scan_string()?);
                self.type_name_is_well_formed = !self.breaks_lexical_rules;
                self.breaks_lexical_rules |= breaks_before;
            } else {
                self.scan_value(depth)?;
            }
            self.breaks_lexical_rules |= !names.insert(name);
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

    fn scan_string(&mut self) -> Result<String, ProtocolError> {
        self.expect(b'"')?;
        let mut decoded = Vec::new();
        let mut pending_high_surrogate = None;
        loop {
            let byte = self.peek().ok_or(ProtocolError::ProtocolViolation)?;
            self.cursor += 1;
            match byte {
                b'"' => break,
                0x00..=0x1f => return Err(ProtocolError::ProtocolViolation),
                b'\\' => match self.scan_escape(&mut decoded)? {
                    Some(code_unit) => self.accept_code_unit(code_unit, &mut pending_high_surrogate, &mut decoded),
                    None => self.reject_pending(&mut pending_high_surrogate),
                },
                other => {
                    self.reject_pending(&mut pending_high_surrogate);
                    decoded.push(other);
                }
            }
        }
        self.reject_pending(&mut pending_high_surrogate);
        Ok(String::from_utf8_lossy(&decoded).into_owned())
    }

    fn reject_pending(&mut self, pending_high_surrogate: &mut Option<u16>) {
        self.breaks_lexical_rules |= pending_high_surrogate.take().is_some();
    }

    fn accept_code_unit(&mut self, code_unit: u16, pending_high_surrogate: &mut Option<u16>, decoded: &mut Vec<u8>) {
        let pair = match (*pending_high_surrogate, code_unit) {
            (Some(high), 0xdc00..=0xdfff) => char::decode_utf16([high, code_unit]).next().and_then(Result::ok),
            _ => None,
        };
        if let Some(character) = pair {
            *pending_high_surrogate = None;
            decoded.extend_from_slice(character.to_string().as_bytes());
            return;
        }
        self.reject_pending(pending_high_surrogate);
        match code_unit {
            0xd800..=0xdbff => *pending_high_surrogate = Some(code_unit),
            0xdc00..=0xdfff => self.breaks_lexical_rules = true,
            _ => {
                let character = char::from_u32(u32::from(code_unit)).unwrap_or(char::REPLACEMENT_CHARACTER);
                decoded.extend_from_slice(character.to_string().as_bytes());
            }
        }
    }

    fn scan_escape(&mut self, decoded: &mut Vec<u8>) -> Result<Option<u16>, ProtocolError> {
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
            b'u' => return self.scan_unicode_escape().map(Some),
            _ => return Err(ProtocolError::ProtocolViolation),
        };
        decoded.push(simple);
        Ok(None)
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
    use super::LexicalScanner;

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
