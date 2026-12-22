import hashlib

from chacha20_poly1305_reference import seal
from json_text import compact_text, padded_to_bytes
from message_bases import TRANSFER_IDENTIFIER, device_hello
from noise_session import fingerprint, frame, handshake_prologue, initiator_preamble, key_from_label, public_keys, responder_preamble, run_handshake
from noise_symmetric_reference import MAXIMUM_NONCE, chacha_poly_nonce
from sas_reference import sas_code

CONTROL_RECORD = b"\x01"
PING_RECORD = b"\x04"
PONG_RECORD = b"\x05"
RFC_7748_ALICE = bytes.fromhex("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a")
RFC_7748_BOB = bytes.fromhex("5dab087e624a8a4b79e17f8b83800ee66f3bb1292618b6fd1c2f8b27ff88e0eb")


def labelled_keys(label):
    return {
        "initiatorStatic": key_from_label(f"{label} initiator static"),
        "initiatorEphemeral": key_from_label(f"{label} initiator ephemeral"),
        "responderStatic": key_from_label(f"{label} responder static"),
        "responderEphemeral": key_from_label(f"{label} responder ephemeral"),
    }


def hello_record(device_name):
    return CONTROL_RECORD + compact_text({**device_hello(), "deviceName": device_name}).encode()


def transport_records(initiator_send, responder_send):
    steps = (
        ("initiatorToResponder", initiator_send, hello_record("Vector Phone")),
        ("responderToInitiator", responder_send, hello_record("Vector Laptop")),
        ("initiatorToResponder", initiator_send, PING_RECORD),
        ("responderToInitiator", responder_send, PONG_RECORD),
    )
    records = []
    for direction, cipher, record in steps:
        nonce = cipher.nonce
        sealed = cipher.encrypt_with_associated_data(b"", record)
        records.append({"direction": direction, "nonce": nonce, "recordHex": record.hex(), "frameHex": frame(sealed).hex()})
    return records


def handshake_case(name, keys, initiator_bytes, responder_bytes, intent):
    prologue = handshake_prologue(initiator_bytes, responder_bytes)
    payload = (intent if isinstance(intent, str) else compact_text(intent)).encode()
    result = run_handshake(prologue, keys, payload)
    initiator, responder = result["initiator"], result["responder"]
    if result["receivedPayload"] != payload or initiator.handshake_hash != responder.handshake_hash:
        raise ValueError(f"handshake {name} does not agree")
    initiator_send, initiator_receive = initiator.split()
    responder_send, responder_receive = responder.split()
    if initiator_send.key != responder_receive.key or initiator_receive.key != responder_send.key:
        raise ValueError(f"handshake {name} splits differently")
    publics = public_keys(keys)
    sas_bytes, sas_number = sas_code(initiator.handshake_hash)
    message_one, message_two, message_three = result["messages"]
    return {
        "name": name,
        "initiatorPreambleHex": initiator_bytes.hex(),
        "responderPreambleHex": responder_bytes.hex(),
        "prologueHex": prologue.hex(),
        "initiatorStaticPrivateKeyHex": keys["initiatorStatic"].hex(),
        "initiatorEphemeralPrivateKeyHex": keys["initiatorEphemeral"].hex(),
        "responderStaticPrivateKeyHex": keys["responderStatic"].hex(),
        "responderEphemeralPrivateKeyHex": keys["responderEphemeral"].hex(),
        "initiatorStaticPublicKeyHex": publics["initiatorStatic"].hex(),
        "initiatorEphemeralPublicKeyHex": publics["initiatorEphemeral"].hex(),
        "responderStaticPublicKeyHex": publics["responderStatic"].hex(),
        "responderEphemeralPublicKeyHex": publics["responderEphemeral"].hex(),
        "initiatorDeviceFingerprint": fingerprint(publics["initiatorStatic"]),
        "responderDeviceFingerprint": fingerprint(publics["responderStatic"]),
        "connectionIntentPayloadHex": payload.hex(),
        "messageOneHex": message_one.hex(),
        "messageTwoHex": message_two.hex(),
        "messageThreeHex": message_three.hex(),
        "messageLengths": [len(message_one), len(message_two), len(message_three)],
        "handshakeHashHex": initiator.handshake_hash.hex(),
        "sasBytesHex": sas_bytes.hex(),
        "sasCode": f"{sas_number:06d}",
        "initiatorSendKeyHex": initiator_send.key.hex(),
        "responderSendKeyHex": responder_send.key.hex(),
        "transportRecords": transport_records(initiator_send, responder_send),
    }


def handshake_documents():
    control = {"connectionPurpose": "control"}
    transfer_data = {"connectionPurpose": "transferData", "transferIdentifier": TRANSFER_IDENTIFIER, "streamIndex": 3}
    version_one, version_two = initiator_preamble(1), initiator_preamble(2)
    rfc_keys = {**labelled_keys("rfc 7748"), "initiatorStatic": RFC_7748_ALICE, "responderStatic": RFC_7748_BOB}
    cases = [
        handshake_case("control purpose", labelled_keys("control"), version_one, responder_preamble(), control),
        handshake_case("presence purpose", labelled_keys("presence"), version_one, responder_preamble(), {"connectionPurpose": "presence"}),
        handshake_case("transferData purpose on stream 3", labelled_keys("transfer data"), version_one, responder_preamble(), transfer_data),
        handshake_case("a payload of exactly 256 bytes, message 3 of 320 bytes", labelled_keys("maximum payload"), version_one, responder_preamble(), padded_to_bytes(control, 256)),
        handshake_case("an initiator that supports version 2 and a responder that selects version 1", labelled_keys("two versions"), version_two, responder_preamble(), control),
        handshake_case("the static keys of RFC 7748 section 6.1", rfc_keys, version_one, responder_preamble(), control),
    ]
    return {
        "noise/handshakes.json": {"vectorSet": "noiseHandshakes", "protocolName": "Noise_XX_25519_ChaChaPoly_SHA256", "specification": "PROTOCOL.md 4.2, 5 and section 11 item 13", "cases": cases},
        "noise/transport-nonces.json": nonce_document(),
    }


def sealed_under(key, counter, plaintext):
    return seal(key, chacha_poly_nonce(counter), b"", plaintext).hex()


def nonce_document():
    key = hashlib.sha256(b"WDT noise vector nonce key").digest()
    plaintext = b"WDT nonce vector"
    counters = [0, 1, 255, 256, 65535, 2**32 - 1, 2**32, 2**53, 2**63, 2**64 - 2]
    cases = [
        {"name": f"counter {counter}", "operation": "sealAndOpen", "counter": str(counter), "nonceHex": chacha_poly_nonce(counter).hex(), "plaintextHex": plaintext.hex(), "ciphertextHex": sealed_under(key, counter, plaintext), "expected": "valid"}
        for counter in counters
    ]
    last_valid, reserved = MAXIMUM_NONCE - 1, MAXIMUM_NONCE
    cases.append({"name": "send with the next counter 2^64 - 1 produces no frame", "operation": "seal", "counter": str(reserved), "plaintextHex": plaintext.hex(), "expected": "nonceExhausted"})
    cases.append({"name": "receive with the next counter 2^64 - 1 does not decrypt a frame that is sealed under that nonce", "operation": "open", "counter": str(reserved), "nonceHex": chacha_poly_nonce(reserved).hex(), "ciphertextHex": sealed_under(key, reserved, plaintext), "expected": "nonceExhausted"})
    cases.append({
        "name": "receive the frame at counter 2^64 - 2, then the next frame is not decrypted",
        "operation": "openSequence",
        "startCounter": str(last_valid),
        "frames": [
            {"ciphertextHex": sealed_under(key, last_valid, plaintext), "plaintextHex": plaintext.hex(), "expected": "valid"},
            {"ciphertextHex": sealed_under(key, reserved, plaintext), "expected": "nonceExhausted"},
        ],
    })
    return {"vectorSet": "transportNonces", "keyHex": key.hex(), "associatedDataHex": "", "nonceLayout": "4 zero bytes, then the counter as 64-bit little-endian", "cases": cases}
