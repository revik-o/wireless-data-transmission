from json_text import Raw, padded_to_bytes
from message_bases import DIGEST, MESSAGE_BASES, MISSING, PAIRING_TOKEN, TOKEN_ENDINGS, TRANSFER_IDENTIFIER, device_hello, variant
from message_case_spec import INVALID, VALID, nested_objects, spec, uuid_with

PROTOCOL_VIOLATION = "protocolViolation"
UNSUPPORTED = "unsupportedMessageType"
CONTINUE = variant("transferContinue")
HELLO_LIMIT = 4096


def with_extra(message, extra):
    return {**message, "extra": extra}


CONTROL_MESSAGE = [
    ("transferContinue", [
        spec("a known type", expected=VALID),
        spec("an unknown type with extra members", expected=UNSUPPORTED, message={"type": "futureMessage", "extra": {"a": 1}, "count": 3}),
        spec("type missing", expected=PROTOCOL_VIOLATION, message={"transferIdentifier": TRANSFER_IDENTIFIER}),
        spec("type a number", expected=PROTOCOL_VIOLATION, message={"type": 5}),
        spec("the body a JSON array", expected=PROTOCOL_VIOLATION, text='[{"type":"transferContinue"}]'),
        spec("nesting of 8 levels", expected=VALID, message=with_extra(CONTINUE, nested_objects(7))),
        spec("nesting of 9 levels", expected=PROTOCOL_VIOLATION, message=with_extra(CONTINUE, nested_objects(8))),
    ]),
]

COMMON = [
    ("transferContinue", [
        spec("UUID version 4 with variant digit 8", {"transferIdentifier": uuid_with(3, "8a0b")}),
        spec("UUID version 4 with variant digit 9", {"transferIdentifier": uuid_with(3, "9a0b")}),
        spec("UUID version 4 with variant digit a", {"transferIdentifier": uuid_with(3, "aa0b")}),
        spec("UUID version 4 with variant digit b", {"transferIdentifier": uuid_with(3, "ba0b")}),
        spec("uppercase UUID", {"transferIdentifier": TRANSFER_IDENTIFIER.upper()}, INVALID),
        spec("UUID version 1", {"transferIdentifier": uuid_with(2, "1e8f")}, INVALID),
        spec("UUID with variant digit c", {"transferIdentifier": uuid_with(3, "ca0b")}, INVALID),
    ]),
    ("transferCompleted", [
        spec("integer 0", {"receivedBytes": 0}),
        spec("integer 2^53 - 1", {"receivedBytes": 9007199254740991}),
        spec("integer 2^53", {"receivedBytes": Raw("9007199254740992")}, INVALID),
        spec("integer -1", {"receivedBytes": Raw("-1")}, INVALID),
        spec("integer 1.0", {"receivedBytes": Raw("1.0")}, INVALID),
        spec("integer 1e3", {"receivedBytes": Raw("1e3")}, INVALID),
    ]),
    ("entryEndBatch", [
        spec("digest with a g", {"entries.0.entryDigest": "g" + DIGEST[1:]}, INVALID),
    ]),
]

OTHER_TRANSFER_IDENTIFIER = uuid_with(0, "0a1b2c3d")
ERROR_HEAD = '{"type":"error","code":"cancelled",'
ERROR_IDENTIFIER_MEMBER = f'"transferIdentifier":"{TRANSFER_IDENTIFIER}"'

ERROR = [
    ("error", [
        spec("session error", {"code": "untrustedPeer"}),
        spec("transfer error with transferIdentifier", {"code": "cancelled", "transferIdentifier": TRANSFER_IDENTIFIER}),
        spec("detail of 1,024 bytes", {"detail": "d" * 1024}),
        spec("unknown code", {"code": "noSuchCode"}, INVALID, readableTransferIdentifier=None),
        spec("detail of 1,025 bytes", {"detail": "d" * 1025}, INVALID, readableTransferIdentifier=None),
        spec("empty detail", {"detail": ""}, INVALID, readableTransferIdentifier=None),
        spec("missing code", {"code": MISSING}, INVALID, readableTransferIdentifier=None),
        spec("only a lexical fault: null inside an unknown member", expected=INVALID, text=f'{ERROR_HEAD}{ERROR_IDENTIFIER_MEMBER},"extra":{{"a":null}}}}', readableTransferIdentifier=TRANSFER_IDENTIFIER),
        spec("only a lexical fault: an unpaired surrogate in a member name", expected=INVALID, text=f'{ERROR_HEAD}{ERROR_IDENTIFIER_MEMBER},"det\\ud800ail":"x"}}', readableTransferIdentifier=TRANSFER_IDENTIFIER),
        spec("only a lexical fault: transferIdentifier repeated with different values, so it names no transfer", expected=INVALID, text=f'{ERROR_HEAD}{ERROR_IDENTIFIER_MEMBER},"transferIdentifier":"{OTHER_TRANSFER_IDENTIFIER}"}}', readableTransferIdentifier=None),
    ]),
]

DEVICE_HELLO = [
    ("deviceHello", [
        spec("full"),
        spec("unknown capability, dropped", {"capabilities": ["transfer", "holograms"]}),
        spec("repeated capability, dropped", {"capabilities": ["transfer", "transfer", "clipboard"]}),
        spec("applicationVersion 2.0.0-rc.1+build.5", {"applicationVersion": "2.0.0-rc.1+build.5"}),
        spec("4,096 bytes", message=padded_to_bytes(device_hello(), HELLO_LIMIT)),
        spec("maximumParallelStreams 0", {"maximumParallelStreams": 0}, INVALID),
        spec("maximumParallelStreams 5", {"maximumParallelStreams": 5}, INVALID),
        spec("applicationVersion 02.0.0", {"applicationVersion": "02.0.0"}, INVALID),
        spec("null capabilities", {"capabilities": None}, INVALID),
        spec("missing platform", {"platform": MISSING}, INVALID),
        spec("protocolVersion 0", {"protocolVersion": 0}, INVALID),
        spec("4,097 bytes", {}, INVALID, message=padded_to_bytes(device_hello(), HELLO_LIMIT + 1)),
        spec("a repeated member name", {}, INVALID, text='{"type":"deviceHello","deviceName":"A","deviceName":"B"}'),
        spec("an unknown type as the first record", {}, PROTOCOL_VIOLATION, message={"type": "futureMessage"}),
    ]),
]

PAIRING_REQUEST = [
    ("pairingRequest", [
        spec("without token"),
        spec("with token of 26 characters", {"pairingToken": PAIRING_TOKEN}),
        *[spec(f"token ending in {ending}", {"pairingToken": PAIRING_TOKEN[:25] + ending}) for ending in TOKEN_ENDINGS],
        *[spec(f"token ending in {ending}, a padding bit set", {"pairingToken": PAIRING_TOKEN[:25] + ending}, INVALID) for ending in "BHZ7"],
        spec("lowercase token", {"pairingToken": PAIRING_TOKEN.lower()}, INVALID),
        spec("token of 25 characters", {"pairingToken": PAIRING_TOKEN[:25]}, INVALID),
        spec("token of 27 characters", {"pairingToken": PAIRING_TOKEN + "A"}, INVALID),
        spec("token with 1", {"pairingToken": "1" + PAIRING_TOKEN[1:]}, INVALID),
        spec("token with 0", {"pairingToken": "0" + PAIRING_TOKEN[1:]}, INVALID),
    ]),
]

def exchange_value_cases(type_name, member, other_member):
    value = MESSAGE_BASES[type_name][member]
    return [
        (type_name, [
            spec("64 lowercase hex characters"),
            spec("64 zeros", {member: "0" * 64}),
            spec("64 times f", {member: "f" * 64}),
            spec("an unknown member, ignored", {"extra": 1}),
            spec("62 characters", {member: value[:62]}, INVALID),
            spec("63 characters", {member: value[:63]}, INVALID),
            spec("65 characters", {member: value + "a"}, INVALID),
            spec("66 characters", {member: value + "ab"}, INVALID),
            spec("an empty string", {member: ""}, INVALID),
            spec("uppercase hex", {member: value.upper()}, INVALID),
            spec("a character that is not hex", {member: "g" + value[1:]}, INVALID),
            spec(f"missing {member}", {member: MISSING}, INVALID),
            spec(f"the value in {other_member} instead of {member}", {member: MISSING, other_member: value}, INVALID),
            spec(f"null {member}", {member: None}, INVALID),
            spec(f"{member} a number", {member: 1}, INVALID),
        ]),
    ]


SAS_COMMITMENT_CASES = exchange_value_cases("sasCommitment", "commitment", "responderNonce")
SAS_NONCE_CASES = exchange_value_cases("sasNonce", "initiatorNonce", "responderNonce")
SAS_REVEAL_CASES = exchange_value_cases("sasReveal", "responderNonce", "initiatorNonce")

PAIRING_CONFIRMATION = [
    ("pairingConfirmation", [
        spec("true", {"sasConfirmed": True}),
        spec("false", {"sasConfirmed": False}),
        spec("true as a string", {"sasConfirmed": "true"}, INVALID),
        spec("missing sasConfirmed", {"sasConfirmed": MISSING}, INVALID),
    ]),
]

PAIRING_RESULT = [
    ("pairingResult", [
        spec("trusted true"),
        *[spec(f"trusted false with {reason}", {"trusted": False, "failureReason": reason}) for reason in ("busy", "pairingRejected", "sasMismatch", "cancelled", "pairingTimedOut")],
        spec("false without failureReason", {"trusted": False}, INVALID),
        spec("true with failureReason", {"failureReason": "busy"}, INVALID),
        spec("unknown failureReason", {"trusted": False, "failureReason": "other"}, INVALID),
    ]),
]

SESSION_FILES = {
    "control-message": CONTROL_MESSAGE,
    "common": COMMON,
    "error": ERROR,
    "deviceHello": DEVICE_HELLO,
    "pairingRequest": PAIRING_REQUEST,
    "sasCommitment": SAS_COMMITMENT_CASES,
    "sasNonce": SAS_NONCE_CASES,
    "sasReveal": SAS_REVEAL_CASES,
    "pairingConfirmation": PAIRING_CONFIRMATION,
    "pairingResult": PAIRING_RESULT,
}
