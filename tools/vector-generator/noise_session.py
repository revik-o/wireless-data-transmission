import hashlib

from noise_handshake_reference import INITIATOR, RESPONDER, HandshakeState
from x25519_reference import public_key

PREAMBLE_MAGIC = b"WDT2"
PROLOGUE_PREFIX = b"WDT/2 prologue"


def key_from_label(label):
    return hashlib.sha256(f"WDT noise vector {label}".encode()).digest()


def initiator_preamble(highest_version=1):
    return PREAMBLE_MAGIC + bytes([highest_version, 0, 0, 0])


def responder_preamble(selected_version=1, status=0):
    return PREAMBLE_MAGIC + bytes([selected_version, status, 0, 0])


def handshake_prologue(initiator_bytes, responder_bytes):
    return PROLOGUE_PREFIX + initiator_bytes + responder_bytes


def fingerprint(public_key_bytes):
    return hashlib.sha256(public_key_bytes).hexdigest()


def frame(message):
    return len(message).to_bytes(2, "big") + message


def run_handshake(prologue, keys, payload):
    initiator = HandshakeState(INITIATOR, prologue, keys["initiatorStatic"], keys["initiatorEphemeral"])
    responder = HandshakeState(RESPONDER, prologue, keys["responderStatic"], keys["responderEphemeral"])
    message_one = initiator.write_message(b"")
    responder.read_message(message_one)
    message_two = responder.write_message(b"")
    initiator.read_message(message_two)
    message_three = initiator.write_message(payload)
    received_payload = responder.read_message(message_three)
    return {
        "initiator": initiator,
        "responder": responder,
        "messages": (message_one, message_two, message_three),
        "receivedPayload": received_payload,
    }


def public_keys(keys):
    return {name: public_key(private) for name, private in keys.items()}
