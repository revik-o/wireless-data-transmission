import re

from protocol_constants import MAXIMUM_NESTING_DEPTH, SAFE_INTEGER_MAXIMUM

NUMBER_PATTERN = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?")
HEXADECIMAL_DIGITS = frozenset("0123456789abcdefABCDEF")
SIMPLE_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
LITERALS = (("true", True), ("false", False), ("null", None))


class SyntaxViolation(Exception):
    pass


class ParsedDocument:
    def __init__(self, value, lexical_failures, repeated_top_level_names):
        self.value = value
        self.lexical_failures = lexical_failures
        self.repeated_top_level_names = repeated_top_level_names

    @property
    def repeated_top_level_type(self):
        return "type" in self.repeated_top_level_names


class DocumentReader:
    def __init__(self, text):
        self.text = text
        self.position = 0
        self.lexical_failures = []
        self.repeated_top_level_names = set()

    def refuse(self, reason):
        raise SyntaxViolation(f"{reason} at {self.position}")

    def skip_whitespace(self):
        while self.position < len(self.text) and self.text[self.position] in " \t\n\r":
            self.position += 1

    def next_character(self):
        return self.text[self.position] if self.position < len(self.text) else ""

    def expect(self, character):
        if self.next_character() != character:
            self.refuse(f"expected {character!r}")
        self.position += 1

    def read_document(self):
        value = self.read_value(0)
        self.skip_whitespace()
        if self.position != len(self.text):
            self.refuse("content after the document")
        return ParsedDocument(value, self.lexical_failures, self.repeated_top_level_names)

    def read_value(self, depth):
        self.skip_whitespace()
        character = self.next_character()
        if character == "{":
            return self.read_object(depth + 1)
        if character == "[":
            return self.read_array(depth + 1)
        if character == '"':
            return self.read_string()
        for literal, value in LITERALS:
            if self.text.startswith(literal, self.position):
                self.position += len(literal)
                if value is None:
                    self.lexical_failures.append("null")
                return value
        return self.read_number()

    def read_object(self, depth):
        if depth > MAXIMUM_NESTING_DEPTH:
            self.refuse("nesting deeper than 8 levels")
        self.position += 1
        members = {}
        self.skip_whitespace()
        if self.next_character() == "}":
            self.position += 1
            return members
        while True:
            self.skip_whitespace()
            name = self.read_string()
            self.skip_whitespace()
            self.expect(":")
            if name in members:
                self.lexical_failures.append(f"repeated member name {name}")
                if depth == 1:
                    self.repeated_top_level_names.add(name)
            members[name] = self.read_value(depth)
            self.skip_whitespace()
            if self.next_character() == "}":
                self.position += 1
                return members
            self.expect(",")

    def read_array(self, depth):
        if depth > MAXIMUM_NESTING_DEPTH:
            self.refuse("nesting deeper than 8 levels")
        self.position += 1
        elements = []
        self.skip_whitespace()
        if self.next_character() == "]":
            self.position += 1
            return elements
        while True:
            elements.append(self.read_value(depth))
            self.skip_whitespace()
            if self.next_character() == "]":
                self.position += 1
                return elements
            self.expect(",")

    def read_number(self):
        match = NUMBER_PATTERN.match(self.text, self.position)
        if match is None:
            self.refuse("unexpected character")
        self.position = match.end()
        if self.next_character().isdigit():
            self.refuse("leading zero")
        if match.group(2) or match.group(3) or match.group(0).startswith("-"):
            self.lexical_failures.append(f"number {match.group(0)} is not a plain integer")
            return float("nan")
        value = int(match.group(0))
        if value > SAFE_INTEGER_MAXIMUM:
            self.lexical_failures.append(f"integer {value} is above 2^53 - 1")
        return value

    def read_hexadecimal_unit(self):
        digits = self.text[self.position:self.position + 4]
        if len(digits) != 4 or not set(digits) <= HEXADECIMAL_DIGITS:
            self.refuse("bad unicode escape")
        self.position += 4
        return int(digits, 16)

    def read_string(self):
        self.expect('"')
        characters = []
        while True:
            character = self.next_character()
            if character == "":
                self.refuse("unterminated string")
            self.position += 1
            if character == '"':
                return "".join(characters)
            if character < " ":
                self.refuse("raw control character in a string")
            if character != "\\":
                characters.append(character)
                continue
            escape = self.next_character()
            self.position += 1
            if escape in SIMPLE_ESCAPES:
                characters.append(SIMPLE_ESCAPES[escape])
            elif escape == "u":
                characters.append(self.read_unicode_escape())
            else:
                self.refuse("bad escape")

    def read_unicode_escape(self):
        unit = self.read_hexadecimal_unit()
        if 0xD800 <= unit <= 0xDBFF and self.text.startswith("\\u", self.position):
            low_start = self.position
            self.position += 2
            low = self.read_hexadecimal_unit()
            if 0xDC00 <= low <= 0xDFFF:
                return chr(0x10000 + ((unit - 0xD800) << 10) + (low - 0xDC00))
            self.position = low_start
        if 0xD800 <= unit <= 0xDFFF:
            self.lexical_failures.append("unpaired surrogate")
        return chr(unit)


def parse_document(text):
    return DocumentReader(text).read_document()
