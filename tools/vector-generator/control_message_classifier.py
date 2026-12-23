import re

from cross_field_rules import clipboard_offer_is_declined, cross_field_problems
from protocol_constants import (
    CONNECTION_INTENT_MAXIMUM_BYTES,
    CONTROL_JSON_MAXIMUM_BYTES,
    DISCOVERY_PAYLOAD_MAXIMUM_BYTES,
    DISCOVERY_PAYLOAD_MINIMUM_BYTES,
    FIRST_RECORD_MAXIMUM_BYTES,
    NON_MESSAGE_SCHEMAS,
)
from strict_json import SyntaxViolation, parse_document

VALID = "valid"
MALFORMED_MESSAGE = "malformedMessage"
PROTOCOL_VIOLATION = "protocolViolation"
UNSUPPORTED_MESSAGE_TYPE = "unsupportedMessageType"
HANDLED_AS_INTERNAL_ERROR = "handledAsInternalError"
DECLINED = "declined"
DROPPED = "dropped"
HANDSHAKE_PAYLOAD_INVALID = "handshakePayloadInvalid"
HANDSHAKE_MESSAGE_LENGTH = "handshakeMessageLength"

TRANSFER_IDENTIFIER_MEMBER = "transferIdentifier"
IDENTIFIER_PATTERN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")

FAILURE_BY_TYPE = {"error": HANDLED_AS_INTERNAL_ERROR}
INITIATOR = "initiator"
RESPONDER = "responder"
FIRST_RECORD_TYPES_BY_SENDER = {INITIATOR: ("deviceHello",), RESPONDER: ("deviceHello", "error")}


def message_type_names(library):
    suffix = ".schema.json"
    return {name[: -len(suffix)] for name in library.documents if name not in NON_MESSAGE_SCHEMAS}


def parse_body(body):
    try:
        return parse_document(body.decode("utf-8"))
    except (UnicodeDecodeError, SyntaxViolation):
        return None


def classify_control_message(library, body, context=None, first_record_sender=None):
    context = context or {}
    first_record = first_record_sender is not None
    if first_record and len(body) > FIRST_RECORD_MAXIMUM_BYTES:
        return PROTOCOL_VIOLATION
    parsed = parse_body(body)
    if parsed is None or not isinstance(parsed.value, dict) or len(body) > CONTROL_JSON_MAXIMUM_BYTES:
        return PROTOCOL_VIOLATION
    type_name = parsed.value.get("type")
    if not isinstance(type_name, str) or parsed.repeated_top_level_type:
        return PROTOCOL_VIOLATION
    known = type_name in message_type_names(library)
    if first_record and type_name not in FIRST_RECORD_TYPES_BY_SENDER[first_record_sender]:
        return PROTOCOL_VIOLATION
    if not known:
        return UNSUPPORTED_MESSAGE_TYPE
    problems = parsed.lexical_failures or library.problems(f"{type_name}.schema.json", parsed.value)
    problems = problems or cross_field_problems(type_name, parsed.value, context)
    if problems:
        return failure_of_a_malformed_message(type_name, first_record)
    if type_name == "transferOffer" and clipboard_offer_is_declined(parsed.value):
        return DECLINED
    return VALID


def failure_of_a_malformed_message(type_name, first_record):
    if first_record and type_name == "deviceHello":
        return PROTOCOL_VIOLATION
    return FAILURE_BY_TYPE.get(type_name, MALFORMED_MESSAGE)


def readable_transfer_identifier(body):
    parsed = parse_body(body)
    if parsed is None or not isinstance(parsed.value, dict) or TRANSFER_IDENTIFIER_MEMBER in parsed.repeated_top_level_names:
        return None
    value = parsed.value.get(TRANSFER_IDENTIFIER_MEMBER)
    return value if isinstance(value, str) and IDENTIFIER_PATTERN.fullmatch(value) else None


def classify_connection_intent(library, body):
    if len(body) > CONNECTION_INTENT_MAXIMUM_BYTES:
        return HANDSHAKE_MESSAGE_LENGTH
    parsed = parse_body(body)
    invalid = parsed is None or parsed.lexical_failures or library.problems("connection-intent.schema.json", parsed.value)
    return HANDSHAKE_PAYLOAD_INVALID if invalid else VALID


def classify_discovery_payload(library, body):
    if not DISCOVERY_PAYLOAD_MINIMUM_BYTES <= len(body) <= DISCOVERY_PAYLOAD_MAXIMUM_BYTES:
        return DROPPED
    parsed = parse_body(body)
    invalid = parsed is None or parsed.lexical_failures or library.problems("discovery-payload.schema.json", parsed.value)
    return DROPPED if invalid else VALID


def classify_trace_line(library, line):
    parsed = parse_body(line.encode("utf-8"))
    invalid = parsed is None or parsed.lexical_failures or not isinstance(parsed.value, dict)
    return "invalid" if invalid or library.problems("trace-event.schema.json", parsed.value) else VALID


def classify_discovery_datagram(library, datagram):
    header_is_valid = len(datagram) >= 6 and datagram[:4] == b"WDTD" and datagram[4] == 1 and datagram[5] in (1, 2, 3, 4)
    return classify_discovery_payload(library, datagram[6:]) if header_is_valid else DROPPED
