from json_text import padded_to_bytes
from message_bases import TRANSFER_IDENTIFIER


def intent(**members):
    return {"connectionPurpose": "control", **members}


def connection_intent_cases():
    transfer_data = {"connectionPurpose": "transferData", "transferIdentifier": TRANSFER_IDENTIFIER}
    padded = padded_to_bytes(intent(), 256)
    return [
        ("control", intent(), "valid"),
        ("presence", intent(connectionPurpose="presence"), "valid"),
        ("transferData with stream 1", {**transfer_data, "streamIndex": 1}, "valid"),
        ("transferData with stream 3", {**transfer_data, "streamIndex": 3}, "valid"),
        ("a payload of exactly 256 bytes", padded, "valid"),
        ("transferData without streamIndex", transfer_data, "handshakePayloadInvalid"),
        ("transferData without transferIdentifier", {"connectionPurpose": "transferData", "streamIndex": 1}, "handshakePayloadInvalid"),
        ("transferData with streamIndex 0", {**transfer_data, "streamIndex": 0}, "handshakePayloadInvalid"),
        ("transferData with streamIndex 4", {**transfer_data, "streamIndex": 4}, "handshakePayloadInvalid"),
        ("control with transferIdentifier", intent(transferIdentifier=TRANSFER_IDENTIFIER), "handshakePayloadInvalid"),
        ("presence with streamIndex", intent(connectionPurpose="presence", streamIndex=1), "handshakePayloadInvalid"),
        ("unknown purpose", intent(connectionPurpose="broadcast"), "handshakePayloadInvalid"),
        ("a repeated member", '{"connectionPurpose":"control","connectionPurpose":"control"}', "handshakePayloadInvalid"),
        ("a payload that is a JSON array", '["control"]', "handshakePayloadInvalid"),
        ("a payload of 257 bytes, which makes message 3 321 bytes", padded_to_bytes(intent(), 257), "handshakeMessageLength"),
    ]
