from json_text import Raw, compact_text
from message_bases import TRANSFER_IDENTIFIER, variant
from message_case_spec import VALID, nested_arrays, nested_objects, spec, uuid_with

MALFORMED = "malformedMessage"
VIOLATION = "protocolViolation"
CONTINUE = "transferContinue"
RESUME = "resumeState"
INTERNAL_ERROR = "handledAsInternalError"
UNSUPPORTED = "unsupportedMessageType"
OTHER_TRANSFER_IDENTIFIER = uuid_with(0, "0a1b2c3d")
RESUME_TEXT = compact_text(variant(RESUME))
CONTINUE_TEXT = compact_text(variant(CONTINUE))
HEAD = '{"type":"transferContinue",'
IDENTIFIER_MEMBER = f'"transferIdentifier":"{TRANSFER_IDENTIFIER}"'
ERROR_HEAD = '{"type":"error","code":"cancelled",'
SURROGATE_TYPE_NAME = '"ty\\ud800pe":"transferContinue"'


def rule(number, summary):
    return f"rule {number:02d}: {summary}"


def text_case(number, summary, expected, text, **options):
    return spec(rule(number, summary), expected=expected, text=text, **options)


def identifier_case(number, summary, members, identifier):
    return spec(rule(number, summary), expected=MALFORMED, text=f"{HEAD}{members}}}", readableTransferIdentifier=identifier)


def unreadable_value_case(summary, raw_value):
    return identifier_case(32, summary, f'"transferIdentifier":{raw_value}', None)


def string_value_case(number, summary, expected, raw_string, **options):
    return spec(rule(number, summary), {"transferIdentifier": Raw(raw_string)}, expected, **options)


def integer_cases(number):
    forms = ("1.0", "1e3", "1E3", "-0", "-1", "9007199254740992")
    return [spec(rule(number, f"integer {form}"), {"manifestEntryCount": Raw(form)}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER) for form in forms]


CONTINUE_RULES = [
    spec(rule(1, "repeated top-level member, same value"), expected=MALFORMED, text=f"{HEAD}{IDENTIFIER_MEMBER},{IDENTIFIER_MEMBER}}}", readableTransferIdentifier=None),
    text_case(3, "unknown members equal after unescaping", MALFORMED, f'{HEAD}{IDENTIFIER_MEMBER},"a":1,"\\u0061":2}}', readableTransferIdentifier=TRANSFER_IDENTIFIER),
    text_case(4, "type and \\u0074ype", VIOLATION, f'{HEAD}"\\u0074ype":"transferContinue",{IDENTIFIER_MEMBER}}}'),
    spec(rule(5, "null for an optional field"), expected=MALFORMED, text='{"type":"pairingRequest","pairingToken":null}', readableTransferIdentifier=None),
    spec(rule(5, "null for a required field"), {"transferIdentifier": None}, MALFORMED, readableTransferIdentifier=None),
    string_value_case(10, "unpaired high surrogate", MALFORMED, '"\\ud800"', readableTransferIdentifier=None),
    string_value_case(10, "unpaired low surrogate", MALFORMED, '"\\udc00"', readableTransferIdentifier=None),
    string_value_case(10, "high surrogate followed by a plain escape", MALFORMED, '"\\ud800\\u0041"', readableTransferIdentifier=None),
    string_value_case(11, "raw TAB inside a string", VIOLATION, '"a\tb"'),
    spec(rule(12, "repeated member name inside an unknown member"), {"extra": Raw('{"a":1,"a":2}')}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(13, "null inside an unknown member"), {"extra": Raw('{"a":null}')}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(14, "unpaired surrogate inside an unknown member"), {"extra": Raw('"\\ud800"')}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(15, "1E3 inside an unknown member"), {"extra": Raw("1E3")}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
    text_case(16, "repeated type member", VIOLATION, f'{HEAD}"type":"transferContinue",{IDENTIFIER_MEMBER}}}'),
    text_case(17, "repeated member in a message of an unknown type", "unsupportedMessageType", '{"type":"futureMessage","a":1,"a":2}'),
    spec(rule(18, "nesting of exactly 8 levels"), {"extra": nested_arrays(7)}, VALID),
    spec(rule(19, "nesting of 9 levels"), {"extra": nested_arrays(8)}, VIOLATION),
]

RESUME_RULES = [
    text_case(2, "repeated nested member in partialEntries", MALFORMED, RESUME_TEXT.replace('"entryIndex":2,', '"entryIndex":2,"entryIndex":2,'), readableTransferIdentifier=TRANSFER_IDENTIFIER),
    *integer_cases(6),
    spec(rule(7, "integer 01"), {"manifestEntryCount": Raw("01")}, VIOLATION),
    spec(rule(8, 'integer as the string "1"'), {"manifestEntryCount": "1"}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(9, 'boolean as the string "true"'), {"resumeStateComplete": "true"}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(20, "nesting of 8 levels reached inside an unknown member"), {"partialEntries.0.extra": nested_objects(5)}, VALID),
    spec(rule(21, "nesting of 9 levels reached inside an unknown member"), {"partialEntries.0.extra": nested_objects(6)}, VIOLATION),
    spec(rule(23, "unknown members at the top level and nested"), {"futureTop": {"a": [1, 2]}, "partialEntries.0.futureNested": True}, VALID),
]

INVALID_UTF8_BODY = CONTINUE_TEXT.replace(TRANSFER_IDENTIFIER, "ab").encode("utf-8").replace(b"ab", b"a\xffb")

ENUM_RULES = [
    spec(rule(24, "object as an enum value"), {"reason": {"a": 1}}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(24, "array as an enum value"), {"reason": ["digestMismatch"]}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
]

NESTED_STRUCT_RULES = [spec(rule(25, "array where a nested object belongs"), {"acknowledgements": [[0, [[0, 3]]]]}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER)]

TYPE_RULES = [
    text_case(26, "unpaired surrogate escape inside type", "unsupportedMessageType", f'{{"type":"transfer\\ud800Continue",{IDENTIFIER_MEMBER}}}'),
]

OFFER_RULES = [spec(rule(10, "unpaired surrogate in a free-text field"), {"title": Raw('"\\ud800"')}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER)]

SURROGATE_NAME_RULES = [
    text_case(27, "member name with an unpaired surrogate next to a known type", MALFORMED, f"{HEAD}{SURROGATE_TYPE_NAME},{IDENTIFIER_MEMBER}}}", readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(27, "member name with an unpaired surrogate inside an unknown member"), {"extra": Raw('{"a\\udc00":1}')}, MALFORMED, readableTransferIdentifier=TRANSFER_IDENTIFIER),
    text_case(28, "member name with an unpaired surrogate next to an unknown type", UNSUPPORTED, f'{{"type":"futureMessage",{SURROGATE_TYPE_NAME}}}'),
    text_case(29, "a member name with an unpaired surrogate where type would be, so there is no type", VIOLATION, f"{{{SURROGATE_TYPE_NAME},{IDENTIFIER_MEMBER}}}"),
]

MALFORMED_ERROR_RULES = [
    spec(rule(30, "error with only an unpaired surrogate in detail"), expected=INTERNAL_ERROR, text=f'{ERROR_HEAD}{IDENTIFIER_MEMBER},"detail":"\\ud800"}}', readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(30, "error with only 1e999 in an unknown member"), expected=INTERNAL_ERROR, text=f'{ERROR_HEAD}{IDENTIFIER_MEMBER},"extra":1e999}}', readableTransferIdentifier=TRANSFER_IDENTIFIER),
    spec(rule(30, "error with only a repeated member"), expected=INTERNAL_ERROR, text=f'{ERROR_HEAD}"code":"cancelled",{IDENTIFIER_MEMBER}}}', readableTransferIdentifier=TRANSFER_IDENTIFIER),
]

IDENTIFIER_RULES = [
    identifier_case(31, "identifier readable next to a lexical fault in another member", f'{IDENTIFIER_MEMBER},"extra":1E3', TRANSFER_IDENTIFIER),
    identifier_case(31, "identifier readable when its name is written with an escape", f'"transfer\\u0049dentifier":"{TRANSFER_IDENTIFIER}","extra":null', TRANSFER_IDENTIFIER),
    identifier_case(31, "identifier readable beside a name that differs only by an unpaired surrogate", f'{IDENTIFIER_MEMBER},"transferIdentifier\\ud800":"{OTHER_TRANSFER_IDENTIFIER}"', TRANSFER_IDENTIFIER),
    identifier_case(32, "identifier unreadable when missing", '"extra":1E3', None),
    identifier_case(32, "identifier unreadable when repeated with different values", f'{IDENTIFIER_MEMBER},"transferIdentifier":"{OTHER_TRANSFER_IDENTIFIER}"', None),
    identifier_case(32, "identifier unreadable when only a name with an unpaired surrogate resembles it", f'"transferIdentif\\ud800ier":"{TRANSFER_IDENTIFIER}"', None),
    unreadable_value_case("identifier unreadable when it is a number", "5"),
    unreadable_value_case("identifier unreadable when it is uppercase", f'"{TRANSFER_IDENTIFIER.upper()}"'),
    unreadable_value_case("identifier unreadable when it is shortened by one character", f'"{TRANSFER_IDENTIFIER[:-1]}"'),
    unreadable_value_case("identifier unreadable when it is a UUID of version 1", f'"{uuid_with(2, "1e8f")}"'),
    identifier_case(32, "identifier unreadable when it is only inside a nested object", f'"extra":{{{IDENTIFIER_MEMBER}}}', None),
]

JSON_RULES = [
    ("transferOffer", OFFER_RULES),
    (CONTINUE, CONTINUE_RULES),
    (CONTINUE, TYPE_RULES),
    (CONTINUE, SURROGATE_NAME_RULES),
    ("error", MALFORMED_ERROR_RULES),
    (CONTINUE, IDENTIFIER_RULES),
    ("chunkRejection", ENUM_RULES),
    ("chunkAcknowledgementBatch", NESTED_STRUCT_RULES),
    (RESUME, RESUME_RULES),
    (CONTINUE, [spec(rule(22, "invalid UTF-8 byte in the body"), expected=VIOLATION, body=INVALID_UTF8_BODY)]),
]
