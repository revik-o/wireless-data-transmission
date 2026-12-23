from json_text import padded_to_bytes
from message_bases import PAIRING_TOKEN, TOKEN_ENDINGS, TRANSFER_IDENTIFIER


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
        *pairing_token_cases(),
    ]


def pairing_token_cases():
    return [
        ("control without pairingToken, as for SAS pairing", intent(), "valid"),
        ("control with the pairingToken of a QR code", intent(pairingToken=PAIRING_TOKEN), "valid"),
        *[(f"control with a pairingToken ending in {ending}", intent(pairingToken=PAIRING_TOKEN[:25] + ending), "valid") for ending in TOKEN_ENDINGS if ending != PAIRING_TOKEN[-1]],
        ("presence with a pairingToken", intent(connectionPurpose="presence", pairingToken=PAIRING_TOKEN), "handshakePayloadInvalid"),
        ("transferData with a pairingToken", {"connectionPurpose": "transferData", "transferIdentifier": TRANSFER_IDENTIFIER, "streamIndex": 1, "pairingToken": PAIRING_TOKEN}, "handshakePayloadInvalid"),
        ("a pairingToken with a padding bit set", intent(pairingToken=PAIRING_TOKEN[:25] + "H"), "handshakePayloadInvalid"),
        ("a lowercase pairingToken", intent(pairingToken=PAIRING_TOKEN.lower()), "handshakePayloadInvalid"),
        ("a pairingToken of 25 characters", intent(pairingToken=PAIRING_TOKEN[:25]), "handshakePayloadInvalid"),
        ("a pairingToken of 27 characters", intent(pairingToken=PAIRING_TOKEN + "A"), "handshakePayloadInvalid"),
        ("a pairingToken with 1", intent(pairingToken="1" + PAIRING_TOKEN[1:]), "handshakePayloadInvalid"),
        ("an empty pairingToken", intent(pairingToken=""), "handshakePayloadInvalid"),
        ("a pairingToken that is a number", intent(pairingToken=12345), "handshakePayloadInvalid"),
        ("a pairingToken that is an array", intent(pairingToken=[PAIRING_TOKEN]), "handshakePayloadInvalid"),
        ("a pairingToken that is null", '{"connectionPurpose":"control","pairingToken":null}', "handshakePayloadInvalid"),
        ("a repeated pairingToken", f'{{"connectionPurpose":"control","pairingToken":"{PAIRING_TOKEN}","pairingToken":"{PAIRING_TOKEN}"}}', "handshakePayloadInvalid"),
        ("a pairingToken repeated under an escaped name", f'{{"connectionPurpose":"control","pairingToken":"{PAIRING_TOKEN}","pairing\\u0054oken":"{PAIRING_TOKEN}"}}', "handshakePayloadInvalid"),
    ]
