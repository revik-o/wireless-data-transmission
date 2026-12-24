from json_text import compact_text
from message_bases import MISSING, variant
from message_case_spec import INVALID, spec, uuid_with
from protocol_constants import CONTROL_JSON_MAXIMUM_BYTES, SAFE_INTEGER_MAXIMUM

FILES_ITEM = {
    "contentKind": "files",
    "text": MISSING,
    "fileItemCount": 1,
    "fileItems": [{"displayName": "report.pdf", "itemKind": "file", "sizeBytes": 1000}],
}
SINGLE_BASE64_QUADRUPLES = "AAAA" * 10923


def files_item(**members):
    return {**FILES_ITEM, **members}


def sized_file_item(size_bytes):
    return files_item(fileItems=[{"displayName": "report.pdf", "itemKind": "file", "sizeBytes": size_bytes}])


def text_that_fills_a_control_message():
    bytes_around_the_text = len(compact_text(variant("clipboardItem", {"text": ""})).encode("utf-8"))
    return "t" * (CONTROL_JSON_MAXIMUM_BYTES - bytes_around_the_text)


def listed_items(count):
    return [{"displayName": f"item{position}", "itemKind": "file", "sizeBytes": 1} for position in range(count)]


CLIPBOARD_ITEM = [
    ("clipboardItem", [
        spec("text"),
        spec("link", {"contentKind": "link", "text": "https://example.org/page"}),
        spec("files with 1 item", FILES_ITEM),
        spec("files with 20 items", files_item(fileItemCount=20, fileItems=listed_items(20))),
        spec("file item with sizeBytes 0", sized_file_item(0)),
        spec("file item with sizeBytes 2^53 - 1", sized_file_item(SAFE_INTEGER_MAXIMUM)),
        spec("createdAtEpochMilliseconds 0", {"createdAtEpochMilliseconds": 0}),
        spec("text with a space at each end, kept as sent", {"text": " a "}),
        spec("body of exactly 65,518 bytes", {"text": text_that_fills_a_control_message()}),
        spec("files with a folder without size", files_item(fileItems=[{"displayName": "Pictures", "itemKind": "folder"}])),
        spec("text with fileItemCount", {"fileItemCount": 1}, INVALID),
        spec("files without fileItems", files_item(fileItems=MISSING), INVALID),
        spec("files with 21 items", files_item(fileItemCount=21, fileItems=listed_items(21)), INVALID),
        spec("fileItemCount 0", files_item(fileItemCount=0), INVALID),
        spec("fileItemCount 10,000", files_item(fileItemCount=10000)),
        spec("fileItemCount 10,001", files_item(fileItemCount=10001), INVALID),
        spec("more items than fileItemCount", files_item(fileItemCount=2, fileItems=listed_items(3)), INVALID),
        spec("folder with sizeBytes", files_item(fileItems=[{"displayName": "Pictures", "itemKind": "folder", "sizeBytes": 5}]), INVALID),
        spec("displayName containing a slash", files_item(fileItems=[{"displayName": "a/b", "itemKind": "file", "sizeBytes": 1}]), INVALID),
        spec("empty text", {"text": ""}, INVALID),
    ]),
]

CLIPBOARD_FILES_REQUEST = [
    ("clipboardFilesRequest", [
        spec("valid"),
        spec("missing transferIdentifier", {"transferIdentifier": MISSING}, INVALID),
        spec("uppercase clipboardItemIdentifier", {"clipboardItemIdentifier": uuid_with(0, "6F1C2A9E")}, INVALID),
    ]),
]

PRESENCE_STATUS = [
    ("presenceStatus", [
        *[spec(f"visibility {visibility}", {"visibility": visibility}) for visibility in ("everyone", "trustedOnly", "hidden")],
        spec("battery 0", {"batteryPercent": 0, "charging": False}),
        spec("battery 100", {"batteryPercent": 100, "charging": True}),
        spec("battery 101", {"batteryPercent": 101}, INVALID),
        spec("unknown visibility", {"visibility": "invisible"}, INVALID),
    ]),
]

CALL_STATE_CHANGED = [
    ("callStateChanged", [
        spec("ringing with all fields"),
        spec("missed without optional fields", {"callState": "missed", "phoneNumber": MISSING, "contactDisplayName": MISSING, "contactPhotoJpegBase64": MISSING}),
        spec("photo of 43,692 characters", {"contactPhotoJpegBase64": SINGLE_BASE64_QUADRUPLES}),
        spec("contact name of 257 bytes", {"contactDisplayName": "n" * 257}, INVALID),
        spec("contact name of 256 bytes", {"contactDisplayName": "n" * 256}),
        spec("photo of 43,693 characters", {"contactPhotoJpegBase64": SINGLE_BASE64_QUADRUPLES + "A"}, INVALID),
        spec("photo with bad padding", {"contactPhotoJpegBase64": "AAAA="}, INVALID),
        spec("unknown state", {"callState": "dialing"}, INVALID),
    ]),
]

CALL_COMMAND = [
    ("callCommand", [
        spec("answer"),
        spec("decline", {"command": "decline"}),
        spec("reply with text of 1,024 bytes", {"command": "replyWithMessage", "messageText": "m" * 1024}),
        spec("silenceRinger", {"command": "silenceRinger"}, INVALID),
        spec("answer with messageText", {"messageText": "no"}, INVALID),
        spec("reply without text", {"command": "replyWithMessage"}, INVALID),
        spec("reply with text of 1,025 bytes", {"command": "replyWithMessage", "messageText": "m" * 1025}, INVALID),
    ]),
]

CALL_COMMAND_RESULT = [
    ("callCommandResult", [
        *[spec(f"outcome {outcome}", {"outcome": outcome}) for outcome in ("done", "unsupported", "failed")],
        spec("with detail", {"outcome": "failed", "detail": "no active call"}),
        spec("command silenceRinger", {"command": "silenceRinger"}, INVALID),
        spec("unknown outcome", {"outcome": "maybe"}, INVALID),
    ]),
]

PHONE_ALERT_STATE = [
    ("phoneAlertState", [
        spec("empty commands", {"callCommandsAllowed": []}),
        spec("all three commands", {"callCommandsAllowed": ["answer", "decline", "replyWithMessage"]}),
        spec("unknown extra field, ignored", {"futureField": {"a": 1}}),
        spec("repeated command", {"callCommandsAllowed": ["answer", "answer"]}, INVALID),
        spec("unknown command replyToMessage", {"callCommandsAllowed": ["replyToMessage"]}, INVALID),
    ]),
]

PHONE_ALERT_SUBSCRIPTION = [
    ("phoneAlertSubscription", [
        spec("true"),
        spec("false", {"enabled": False}),
        spec("missing enabled", {"enabled": MISSING}, INVALID),
    ]),
]

PHONE_MESSAGE = [
    ("phoneMessage", [
        spec("text of 0 bytes", {"messageText": ""}),
        spec("text of 16,384 bytes", {"messageText": "t" * 16384, "textTruncated": True}),
        spec("alphanumeric sender", {"senderAddress": "ACME-Bank"}),
        spec("text of 16,385 bytes", {"messageText": "t" * 16385}, INVALID),
        spec("empty sender", {"senderAddress": ""}, INVALID),
        spec("sender of 257 bytes", {"senderAddress": "s" * 257}, INVALID),
        spec("missing textTruncated", {"textTruncated": MISSING}, INVALID),
        spec("messageIdentifier not a UUID version 4", {"messageIdentifier": uuid_with(2, "1e8f")}, INVALID),
    ]),
]

PHONE_ALERT_ACKNOWLEDGEMENT = [
    ("phoneAlertAcknowledgement", [
        spec("valid"),
        spec("identifier abc", {"alertIdentifier": "abc"}, INVALID),
    ]),
]

CAPABILITIES_UPDATE = [
    ("capabilitiesUpdate", [
        spec("unknown capability, dropped", {"capabilities": ["transfer", "holograms"]}),
        spec("repeated capability, dropped", {"capabilities": ["clipboard", "clipboard"]}),
        spec("empty list", {"capabilities": []}),
        spec("33 capabilities", {"capabilities": [f"capability{position}" for position in range(33)]}, INVALID),
        spec("32 capabilities", {"capabilities": [f"capability{position}" for position in range(32)]}),
        spec("capability of 65 characters", {"capabilities": ["a" * 65]}, INVALID),
    ]),
]

PRESENCE_FILES = {
    "clipboardItem": CLIPBOARD_ITEM,
    "clipboardFilesRequest": CLIPBOARD_FILES_REQUEST,
    "presenceStatus": PRESENCE_STATUS,
    "callStateChanged": CALL_STATE_CHANGED,
    "callCommand": CALL_COMMAND,
    "callCommandResult": CALL_COMMAND_RESULT,
    "phoneAlertState": PHONE_ALERT_STATE,
    "phoneAlertSubscription": PHONE_ALERT_SUBSCRIPTION,
    "phoneMessage": PHONE_MESSAGE,
    "phoneAlertAcknowledgement": PHONE_ALERT_ACKNOWLEDGEMENT,
    "capabilitiesUpdate": CAPABILITIES_UPDATE,
}
