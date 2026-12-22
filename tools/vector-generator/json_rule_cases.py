from json_text import Raw, compact_text
from message_bases import TRANSFER_IDENTIFIER, variant
from message_case_spec import VALID, nested_arrays, nested_objects, spec

MALFORMED = "malformedMessage"
VIOLATION = "protocolViolation"
CONTINUE = "transferContinue"
RESUME = "resumeState"
RESUME_TEXT = compact_text(variant(RESUME))
CONTINUE_TEXT = compact_text(variant(CONTINUE))
HEAD = '{"type":"transferContinue",'
IDENTIFIER_MEMBER = f'"transferIdentifier":"{TRANSFER_IDENTIFIER}"'


def rule(number, summary):
    return f"rule {number:02d}: {summary}"


def text_case(number, summary, expected, text):
    return spec(rule(number, summary), expected=expected, text=text)


def string_value_case(number, summary, expected, raw_string):
    return spec(rule(number, summary), {"transferIdentifier": Raw(raw_string)}, expected)


def integer_cases(number):
    forms = ("1.0", "1e3", "1E3", "-0", "-1", "9007199254740992")
    return [spec(rule(number, f"integer {form}"), {"manifestEntryCount": Raw(form)}, MALFORMED) for form in forms]


CONTINUE_RULES = [
    text_case(1, "repeated top-level member, same value", MALFORMED, f"{HEAD}{IDENTIFIER_MEMBER},{IDENTIFIER_MEMBER}}}"),
    text_case(3, "unknown members equal after unescaping", MALFORMED, f'{HEAD}{IDENTIFIER_MEMBER},"a":1,"\\u0061":2}}'),
    text_case(4, "type and \\u0074ype", VIOLATION, f'{HEAD}"\\u0074ype":"transferContinue",{IDENTIFIER_MEMBER}}}'),
    spec(rule(5, "null for an optional field"), expected=MALFORMED, text='{"type":"pairingRequest","pairingToken":null}'),
    spec(rule(5, "null for a required field"), {"transferIdentifier": None}, MALFORMED),
    string_value_case(10, "unpaired high surrogate", MALFORMED, '"\\ud800"'),
    string_value_case(10, "unpaired low surrogate", MALFORMED, '"\\udc00"'),
    string_value_case(10, "high surrogate followed by a plain escape", MALFORMED, '"\\ud800\\u0041"'),
    string_value_case(11, "raw TAB inside a string", VIOLATION, '"a\tb"'),
    spec(rule(12, "repeated member name inside an unknown member"), {"extra": Raw('{"a":1,"a":2}')}, MALFORMED),
    spec(rule(13, "null inside an unknown member"), {"extra": Raw('{"a":null}')}, MALFORMED),
    spec(rule(14, "unpaired surrogate inside an unknown member"), {"extra": Raw('"\\ud800"')}, MALFORMED),
    spec(rule(15, "1E3 inside an unknown member"), {"extra": Raw("1E3")}, MALFORMED),
    text_case(16, "repeated type member", VIOLATION, f'{HEAD}"type":"transferContinue",{IDENTIFIER_MEMBER}}}'),
    text_case(17, "repeated member in a message of an unknown type", "unsupportedMessageType", '{"type":"futureMessage","a":1,"a":2}'),
    spec(rule(18, "nesting of exactly 8 levels"), {"extra": nested_arrays(7)}, VALID),
    spec(rule(19, "nesting of 9 levels"), {"extra": nested_arrays(8)}, VIOLATION),
]

RESUME_RULES = [
    text_case(2, "repeated nested member in partialEntries", MALFORMED, RESUME_TEXT.replace('"entryIndex":2,', '"entryIndex":2,"entryIndex":2,')),
    *integer_cases(6),
    spec(rule(7, "integer 01"), {"manifestEntryCount": Raw("01")}, VIOLATION),
    spec(rule(8, 'integer as the string "1"'), {"manifestEntryCount": "1"}, MALFORMED),
    spec(rule(9, 'boolean as the string "true"'), {"resumeStateComplete": "true"}, MALFORMED),
    spec(rule(20, "nesting of 8 levels reached inside an unknown member"), {"partialEntries.0.extra": nested_objects(5)}, VALID),
    spec(rule(21, "nesting of 9 levels reached inside an unknown member"), {"partialEntries.0.extra": nested_objects(6)}, VIOLATION),
    spec(rule(23, "unknown members at the top level and nested"), {"futureTop": {"a": [1, 2]}, "partialEntries.0.futureNested": True}, VALID),
]

INVALID_UTF8_BODY = CONTINUE_TEXT.replace(TRANSFER_IDENTIFIER, "ab").encode("utf-8").replace(b"ab", b"a\xffb")

ENUM_RULES = [
    spec(rule(24, "object as an enum value"), {"reason": {"a": 1}}, MALFORMED),
    spec(rule(24, "array as an enum value"), {"reason": ["digestMismatch"]}, MALFORMED),
]

NESTED_STRUCT_RULES = [spec(rule(25, "array where a nested object belongs"), {"acknowledgements": [[0, [[0, 3]]]]}, MALFORMED)]

TYPE_RULES = [
    text_case(26, "unpaired surrogate escape inside type", "unsupportedMessageType", f'{{"type":"transfer\\ud800Continue",{IDENTIFIER_MEMBER}}}'),
]

OFFER_RULES = [spec(rule(10, "unpaired surrogate in a free-text field"), {"title": Raw('"\\ud800"')}, MALFORMED)]

JSON_RULES = [
    ("transferOffer", OFFER_RULES),
    (CONTINUE, CONTINUE_RULES),
    (CONTINUE, TYPE_RULES),
    ("chunkRejection", ENUM_RULES),
    ("chunkAcknowledgementBatch", NESTED_STRUCT_RULES),
    (RESUME, RESUME_RULES),
    (CONTINUE, [spec(rule(22, "invalid UTF-8 byte in the body"), expected=VIOLATION, body=INVALID_UTF8_BODY)]),
]
