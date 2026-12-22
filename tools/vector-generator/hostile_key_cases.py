from noise_handshake_reference import INITIATOR, RESPONDER, HandshakeFailure, HandshakeState, LOW_ORDER, NON_CANONICAL, checked_diffie_hellman
from noise_session import handshake_prologue, initiator_preamble, key_from_label, responder_preamble
from vector_mismatch import require_same
from x25519_reference import FIELD_PRIME, KEY_BYTES, public_key

HIGH_BIT = 1 << 255
ALICE_PRIVATE_KEY = bytes.fromhex("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a")
BOB_PUBLIC_KEY = int.from_bytes(bytes.fromhex("de9edb7d7b7dc1b4d35b61c2ece435373f8343c85b78674dadfc7e146f882b4f"), "little")
ORDER_EIGHT_FIRST = 325606250916557431795983626356110631294008115727848805560023387167927233504
ORDER_EIGHT_SECOND = 39382357235489614581723060781553021112529911719440698176882885853963445705823
RESPONDER_STATIC = bytes.fromhex("bfb30e245d92b4ac7414b6bc4f04234d8f1e13103b914387840d6cdfcc210a70")
RESPONDER_EPHEMERAL = bytes.fromhex("a8344b10f2a655a33f86dd4208bb8d4122d9c16cef8bc6716507f69ad63431e4")
INITIATOR_EPHEMERAL = bytes.fromhex("274a3f0ed270f0a5f870a948c0cddca4f30a8f7f97a9b089a9801c01c1e90486")
INITIATOR_STATIC = key_from_label("hostile key initiator static")
PROLOGUE = handshake_prologue(initiator_preamble(), responder_preamble())
CONNECTION_INTENT = b'{"connectionPurpose":"control"}'

HOSTILE_KEYS = (
    ("zero", 0, LOW_ORDER),
    ("one", 1, LOW_ORDER),
    ("orderEightFirst", ORDER_EIGHT_FIRST, LOW_ORDER),
    ("orderEightSecond", ORDER_EIGHT_SECOND, LOW_ORDER),
    ("primeMinusOne", FIELD_PRIME - 1, LOW_ORDER),
    ("prime", FIELD_PRIME, NON_CANONICAL),
    ("primePlusOne", FIELD_PRIME + 1, NON_CANONICAL),
    ("orderEightFirstWithHighBit", ORDER_EIGHT_FIRST | HIGH_BIT, NON_CANONICAL),
    ("orderEightSecondWithHighBit", ORDER_EIGHT_SECOND | HIGH_BIT, NON_CANONICAL),
    ("primeMinusOneWithHighBit", (FIELD_PRIME - 1) | HIGH_BIT, NON_CANONICAL),
    ("primeWithHighBit", FIELD_PRIME | HIGH_BIT, NON_CANONICAL),
    ("primePlusOneWithHighBit", (FIELD_PRIME + 1) | HIGH_BIT, NON_CANONICAL),
    ("rfc7748BobPublicKeyWithHighBit", BOB_PUBLIC_KEY | HIGH_BIT, NON_CANONICAL),
    ("twoToThe255MinusOne", HIGH_BIT - 1, NON_CANONICAL),
    ("basePointPlusPrime", FIELD_PRIME + 9, NON_CANONICAL),
    ("zeroWithHighBit", HIGH_BIT, NON_CANONICAL),
    ("oneWithHighBit", 1 | HIGH_BIT, NON_CANONICAL),
)
ACCEPTED_KEYS = (("rfc7748ControlCase", BOB_PUBLIC_KEY), ("basePoint", 9), ("primeMinusTwo", FIELD_PRIME - 2))


def encoded(value):
    return value.to_bytes(KEY_BYTES, "little")


def with_capital_first_letter(name):
    return name[0].upper() + name[1:]


def verified_failure(label, declared_kind, public_key_bytes):
    shared_secret, computed_kind = checked_diffie_hellman(ALICE_PRIVATE_KEY, public_key_bytes)
    require_same(label, declared_kind, computed_kind)


def diffie_hellman_cases():
    cases = []
    for name, value in ACCEPTED_KEYS:
        shared_secret, failure = checked_diffie_hellman(ALICE_PRIVATE_KEY, encoded(value))
        require_same(f"hostile keys: {name} is accepted", None, failure)
        cases.append({"name": name, "kind": "diffieHellman", "privateKeyHex": ALICE_PRIVATE_KEY.hex(), "publicKeyHex": encoded(value).hex(), "expectedOutcome": "accepted", "expectedSharedSecretHex": shared_secret.hex()})
    for name, value, kind in HOSTILE_KEYS:
        verified_failure(f"hostile keys: {name}", kind, encoded(value))
        cases.append({"name": name, "kind": "diffieHellman", "privateKeyHex": ALICE_PRIVATE_KEY.hex(), "publicKeyHex": encoded(value).hex(), "expectedOutcome": "rejected", "expectedFailureKind": kind})
    return cases


def rejection(role, kind, message_number, operation, token):
    return {"expectedOutcome": "rejected", "expectedFailureKind": kind, "expectedFailingMessage": message_number, "expectedFailingOperation": operation, "expectedFailingToken": token, "role": role}


def attempted(label, run, expected):
    try:
        run()
    except HandshakeFailure as failure:
        require_same(label, expected, (failure.kind, failure.message_number, failure.operation, failure.token))
        return
    raise ValueError(f"{label} did not fail")


def responder_ephemeral_case(name, value, kind):
    hostile = encoded(value)
    responder = HandshakeState(RESPONDER, PROLOGUE, RESPONDER_STATIC, RESPONDER_EPHEMERAL)
    responder.read_message(hostile)
    attempted(f"responder ephemeral {name}", lambda: responder.write_message(b""), (kind, 2, "write", "ee"))
    return {"name": f"responderReceivesEphemeral{with_capital_first_letter(name)}", "kind": "handshake", "role": "responder", "prologueHex": PROLOGUE.hex(), "responderStaticPrivateKeyHex": RESPONDER_STATIC.hex(), "responderEphemeralPrivateKeyHex": RESPONDER_EPHEMERAL.hex(), "receivedMessageNumber": 1, "receivedMessageHex": hostile.hex(), **{key: value for key, value in rejection("responder", kind, 2, "write", "ee").items() if key != "role"}}


def initiator_case(case_name, message_two, kind, token, label):
    initiator = HandshakeState(INITIATOR, PROLOGUE, INITIATOR_STATIC, INITIATOR_EPHEMERAL)
    message_one = initiator.write_message(b"")
    attempted(label, lambda: initiator.read_message(message_two), (kind, 2, "read", token))
    return {"name": case_name, "kind": "handshake", "role": "initiator", "prologueHex": PROLOGUE.hex(), "initiatorEphemeralPrivateKeyHex": INITIATOR_EPHEMERAL.hex(), "sentMessageOneHex": message_one.hex(), "receivedMessageNumber": 2, "receivedMessageHex": message_two.hex(), **{key: value for key, value in rejection("initiator", kind, 2, "read", token).items() if key != "role"}}


def message_two_with_static(static_public_key):
    initiator = HandshakeState(INITIATOR, PROLOGUE, INITIATOR_STATIC, INITIATOR_EPHEMERAL)
    responder = HandshakeState(RESPONDER, PROLOGUE, RESPONDER_STATIC, RESPONDER_EPHEMERAL, static_public_key_override=static_public_key)
    responder.read_message(initiator.write_message(b""))
    return responder.write_message(b"")


def initiator_static_case(name, value, kind):
    return initiator_case(f"initiatorReceivesStatic{with_capital_first_letter(name)}", message_two_with_static(encoded(value)), kind, "es", f"initiator static {name}")


def message_three_with_static(static_public_key):
    initiator = HandshakeState(INITIATOR, PROLOGUE, INITIATOR_STATIC, INITIATOR_EPHEMERAL, static_public_key_override=static_public_key)
    responder = HandshakeState(RESPONDER, PROLOGUE, RESPONDER_STATIC, RESPONDER_EPHEMERAL)
    message_one = initiator.write_message(b"")
    responder.read_message(message_one)
    message_two = responder.write_message(b"")
    initiator.read_message(message_two)
    return message_one, message_two, initiator.write_message(CONNECTION_INTENT)


def responder_static_case(name, value, kind):
    message_one, message_two, message_three = message_three_with_static(encoded(value))
    responder = HandshakeState(RESPONDER, PROLOGUE, RESPONDER_STATIC, RESPONDER_EPHEMERAL)
    responder.read_message(message_one)
    responder.write_message(b"")
    attempted(f"responder static {name}", lambda: responder.read_message(message_three), (kind, 3, "read", "se"))
    return {"name": f"responderReceivesStatic{with_capital_first_letter(name)}", "kind": "handshake", "role": "responder", "prologueHex": PROLOGUE.hex(), "responderStaticPrivateKeyHex": RESPONDER_STATIC.hex(), "responderEphemeralPrivateKeyHex": RESPONDER_EPHEMERAL.hex(), "receivedMessageOneHex": message_one.hex(), "sentMessageTwoHex": message_two.hex(), "receivedMessageNumber": 3, "receivedMessageHex": message_three.hex(), **{key: value for key, value in rejection("responder", kind, 3, "read", "se").items() if key != "role"}}


def handshake_cases():
    return (
        [responder_ephemeral_case(name, value, kind) for name, value, kind in HOSTILE_KEYS]
        + [initiator_case(f"initiatorReceivesEphemeral{with_capital_first_letter(name)}", encoded(value) + bytes(64), kind, "ee", f"initiator ephemeral {name}") for name, value, kind in HOSTILE_KEYS]
        + [initiator_static_case(name, value, kind) for name, value, kind in HOSTILE_KEYS]
        + [responder_static_case(name, value, kind) for name, value, kind in HOSTILE_KEYS]
    )


def hostile_document():
    return {
        "vectorSet": "noiseHostilePublicKeys",
        "protocolName": "Noise_XX_25519_ChaChaPoly_SHA256",
        "specification": "PROTOCOL.md 4.2 rule 3 and section 11 item 14; DECISIONS.md D-06 rule 1",
        "rule": "The Diffie-Hellman function of each implementation checks every remote public key and every result. First, a public key with bit 255 set or with a value of p = 2^255 - 19 or more fails with nonCanonicalKey. Then a result of 32 zero bytes, compared in constant time, fails with lowOrderKey. Both checks run inside the first Diffie-Hellman operation that uses the key, before its result is mixed into the handshake state: the ee token inside the writing of message 2 on the responder, so nothing of message 2 is sent; the ee token inside the reading of message 2 on the initiator, before the encrypted static key is decrypted, so message 3 is never sent; the es token on the initiator after it has decrypted the static key of message 2, before the payload of message 2 is decrypted; the se token on the responder after it has decrypted the static key of message 3, before the payload of message 3 is decrypted.",
        "provenance": "Cases of 2026-12-14 written by wdt-architect (FU-16): the low-order inputs are the low-order u-coordinates of Curve25519, the non-canonical encodings p and p + 1 and their encodings with bit 255 set; each gives the all-zero result with an RFC 7748 Montgomery ladder, and the three non-canonical aliases of ordinary values and the control case of RFC 7748 section 6.1 complete the set. WP-1.2b (2026-12-22) generates the file from tools/vector-generator with a reference that passes the official RFC 7748, RFC 8439 and Noise vectors, adds zeroWithHighBit and oneWithHighBit, two more accepted keys (the base point and p - 2), and the cases with a hostile static key in message 2 (es on the initiator) and in message 3 (se on the responder).",
        "publicKeyDerivation": {
            "initiatorEphemeralPublicKeyHex": public_key(INITIATOR_EPHEMERAL).hex(),
            "initiatorStaticPublicKeyHex": public_key(INITIATOR_STATIC).hex(),
            "responderStaticPublicKeyHex": public_key(RESPONDER_STATIC).hex(),
            "responderEphemeralPublicKeyHex": public_key(RESPONDER_EPHEMERAL).hex(),
        },
        "cases": diffie_hellman_cases() + handshake_cases(),
    }
