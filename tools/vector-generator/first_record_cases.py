from control_message_classifier import INITIATOR, RESPONDER
from json_text import padded_to_bytes
from message_bases import device_hello, variant
from message_case_spec import VALID, nested_arrays, spec
from protocol_constants import FIRST_RECORD_MAXIMUM_BYTES

FIRST_POSITION = "first"
LATER_POSITION = "later"
VIOLATION = "protocolViolation"
MALFORMED = "malformedMessage"
INTERNAL_ERROR = "handledAsInternalError"
ONE_BYTE_TOO_LONG = FIRST_RECORD_MAXIMUM_BYTES + 1

REFUSAL = {"type": "error", "code": "untrustedPeer"}
UNKNOWN_CODE_ERROR = {"type": "error", "code": "noSuchCode"}
LEXICALLY_BAD_ERROR = '{"type":"error","code":"untrustedPeer","extra":1e999}'
LEXICALLY_BAD_DEVICE_HELLO = '{"type":"deviceHello","extra":1e999}'


def hello_of_length(total_bytes):
    return padded_to_bytes(device_hello(), total_bytes)


def record_case(type_name, sender, position, summary, expected, **options):
    return type_name, sender, position, spec(f"{position} record from the {sender}: {summary}", {}, expected, **options)


def first_hello_cases(sender):
    return [
        record_case("deviceHello", sender, FIRST_POSITION, "a deviceHello of 4,096 bytes", VALID, message=hello_of_length(FIRST_RECORD_MAXIMUM_BYTES)),
        record_case("deviceHello", sender, FIRST_POSITION, "a deviceHello of 4,097 bytes", VIOLATION, message=hello_of_length(ONE_BYTE_TOO_LONG)),
        record_case("deviceHello", sender, FIRST_POSITION, "a deviceHello with only a lexical fault", VIOLATION, text=LEXICALLY_BAD_DEVICE_HELLO),
        record_case("transferContinue", sender, FIRST_POSITION, "another type", VIOLATION, message=variant("transferContinue")),
        record_case("control-message", sender, FIRST_POSITION, "an unknown type", VIOLATION, message={"type": "later"}),
    ]


RESPONDER_ERROR_CASES = [
    record_case("error", RESPONDER, FIRST_POSITION, "a valid error", VALID, message=REFUSAL),
    record_case("error", RESPONDER, FIRST_POSITION, "an error with an unknown code", INTERNAL_ERROR, message=UNKNOWN_CODE_ERROR),
    record_case("error", RESPONDER, FIRST_POSITION, "an error with only a lexical fault", INTERNAL_ERROR, text=LEXICALLY_BAD_ERROR),
    record_case("error", RESPONDER, FIRST_POSITION, "a valid error of 4,096 bytes", VALID, message=padded_to_bytes(REFUSAL, FIRST_RECORD_MAXIMUM_BYTES)),
    record_case("error", RESPONDER, FIRST_POSITION, "a valid error of 4,097 bytes", VIOLATION, message=padded_to_bytes(REFUSAL, ONE_BYTE_TOO_LONG)),
    record_case("error", RESPONDER, FIRST_POSITION, "a malformed error of 4,097 bytes, refused before it is parsed", VIOLATION, message=padded_to_bytes(UNKNOWN_CODE_ERROR, ONE_BYTE_TOO_LONG)),
    record_case("error", RESPONDER, FIRST_POSITION, "an error nested 9 levels deep, which fails the structure step", VIOLATION, message={**REFUSAL, "extra": nested_arrays(8)}),
]

INITIATOR_ERROR_CASES = [
    record_case("error", INITIATOR, FIRST_POSITION, "a valid error", VIOLATION, message=REFUSAL),
    record_case("error", INITIATOR, FIRST_POSITION, "a malformed error", VIOLATION, message=UNKNOWN_CODE_ERROR),
]


def later_cases(sender):
    return [
        record_case("deviceHello", sender, LATER_POSITION, "a well formed deviceHello of 4,097 bytes", VALID, message=hello_of_length(ONE_BYTE_TOO_LONG)),
        record_case("deviceHello", sender, LATER_POSITION, "a malformed deviceHello", MALFORMED, message={**device_hello(), "maximumParallelStreams": 0}),
        record_case("error", sender, LATER_POSITION, "a valid error of 4,097 bytes", VALID, message=padded_to_bytes(REFUSAL, ONE_BYTE_TOO_LONG)),
    ]


FIRST_RECORD_CASES = [
    *first_hello_cases(INITIATOR),
    *first_hello_cases(RESPONDER),
    *RESPONDER_ERROR_CASES,
    *INITIATOR_ERROR_CASES,
    *later_cases(INITIATOR),
    *later_cases(RESPONDER),
]
