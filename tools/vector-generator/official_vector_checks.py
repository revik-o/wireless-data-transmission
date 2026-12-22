import json
from pathlib import Path

from blake3_reference import blake3
from chacha20_poly1305_reference import open_sealed, poly1305_tag, seal
from noise_handshake_reference import INITIATOR, RESPONDER, HandshakeState
from x25519_reference import public_key, x25519

OFFICIAL = Path(__file__).resolve().parent / "official_vectors"
BLAKE3_INPUT_PERIOD = 251
NOISE_HANDSHAKE_MESSAGES = 3
X25519_ITERATIONS = 1000


class OfficialVectorMismatch(Exception):
    pass


def official(name):
    return json.loads((OFFICIAL / name).read_text(encoding="utf-8"))


def hex_values(vector):
    return {name: bytes.fromhex(value) for name, value in vector.items()}


def require_equal(label, expected, actual):
    if expected != actual:
        raise OfficialVectorMismatch(f"{label}: expected {expected!r}, computed {actual!r}")


def check_blake3():
    for case in official("blake3_test_vectors.json")["cases"]:
        data = bytes(position % BLAKE3_INPUT_PERIOD for position in range(case["input_len"]))
        require_equal(f"BLAKE3 extended output of {case['input_len']} bytes", case["hash"], blake3(data, len(case["hash"]) // 2).hex())
        require_equal(f"BLAKE3 hash of {case['input_len']} bytes", case["hash"][:64], blake3(data).hex())


def check_x25519():
    vectors = official("rfc_7748_and_8439_vectors.json")["rfc7748"]
    for vector in vectors["section52"]:
        require_equal("X25519 RFC 7748 5.2", vector["resultHex"], x25519(bytes.fromhex(vector["scalarHex"]), bytes.fromhex(vector["uCoordinateHex"])).hex())
    iterations = vectors["section52Iterations"]
    scalar = point = bytes.fromhex(iterations["startHex"])
    for iteration in range(1, X25519_ITERATIONS + 1):
        scalar, point = x25519(scalar, point), scalar
        if iteration == 1:
            require_equal("X25519 after one iteration", iterations["afterOne"], scalar.hex())
    require_equal("X25519 after 1,000 iterations", iterations["afterThousand"], scalar.hex())
    values = hex_values(vectors["section61"])
    require_equal("X25519 Alice public key", values["alicePublicKeyHex"], public_key(values["alicePrivateKeyHex"]))
    require_equal("X25519 Bob public key", values["bobPublicKeyHex"], public_key(values["bobPrivateKeyHex"]))
    require_equal("X25519 shared secret", values["sharedSecretHex"], x25519(values["alicePrivateKeyHex"], values["bobPublicKeyHex"]))
    require_equal("X25519 shared secret from Bob", values["sharedSecretHex"], x25519(values["bobPrivateKeyHex"], values["alicePublicKeyHex"]))


def check_chacha20_poly1305():
    vectors = official("rfc_7748_and_8439_vectors.json")["rfc8439"]
    poly = hex_values(vectors["poly1305Section252"])
    require_equal("Poly1305 RFC 8439 2.5.2", poly["tagHex"], poly1305_tag(poly["keyHex"], poly["messageHex"]))
    for name in ("aeadSection282", "aeadAppendixA5"):
        vector = hex_values(vectors[name])
        sealed = seal(vector["keyHex"], vector["nonceHex"], vector["associatedDataHex"], vector["plaintextHex"])
        require_equal(f"AEAD {name} seal", vector["ciphertextHex"] + vector["tagHex"], sealed)
        require_equal(f"AEAD {name} open", vector["plaintextHex"], open_sealed(vector["keyHex"], vector["nonceHex"], vector["associatedDataHex"], sealed))


def check_noise():
    for case in official("noise_xx_25519_chachapoly_sha256_vectors.json")["cases"]:
        vector = case["vector"]
        keys = {name: bytes.fromhex(vector[name]) for name in ("init_prologue", "init_static", "init_ephemeral", "resp_prologue", "resp_static", "resp_ephemeral")}
        initiator = HandshakeState(INITIATOR, keys["init_prologue"], keys["init_static"], keys["init_ephemeral"])
        responder = HandshakeState(RESPONDER, keys["resp_prologue"], keys["resp_static"], keys["resp_ephemeral"])
        for number, message in enumerate(vector["messages"][:NOISE_HANDSHAKE_MESSAGES], 1):
            writer, reader = (initiator, responder) if number % 2 == 1 else (responder, initiator)
            payload, ciphertext = bytes.fromhex(message["payload"]), bytes.fromhex(message["ciphertext"])
            require_equal(f"Noise {case['source']} message {number}", ciphertext, writer.write_message(payload))
            require_equal(f"Noise {case['source']} message {number} payload", payload, reader.read_message(ciphertext))
        for state in (initiator, responder):
            require_equal(f"Noise {case['source']} handshake hash", bytes.fromhex(vector["handshake_hash"]), state.handshake_hash)
        initiator_send, initiator_receive = initiator.split()
        responder_send, responder_receive = responder.split()
        for number, message in enumerate(vector["messages"][NOISE_HANDSHAKE_MESSAGES:], NOISE_HANDSHAKE_MESSAGES + 1):
            sender, receiver = (initiator_send, responder_receive) if number % 2 == 1 else (responder_send, initiator_receive)
            payload, ciphertext = bytes.fromhex(message["payload"]), bytes.fromhex(message["ciphertext"])
            require_equal(f"Noise {case['source']} transport message {number}", ciphertext, sender.encrypt_with_associated_data(b"", payload))
            require_equal(f"Noise {case['source']} transport message {number} payload", payload, receiver.decrypt_with_associated_data(b"", ciphertext))


def verify_official_vectors():
    check_blake3()
    check_x25519()
    check_chacha20_poly1305()
    check_noise()
