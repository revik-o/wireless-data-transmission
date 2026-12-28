import hashlib

from sas_reference import SAS_COMMITMENT_LABEL, SAS_INFO, SAS_LENGTH, SAS_SALT, hkdf_sha256, reveal_is_accepted, sas_code, sas_commitment
from vector_mismatch import require_same

RFC_CASES = (
    ("RFC 5869 test case 1, basic", bytes([0x0B] * 22), bytes(range(13)), bytes(range(0xF0, 0xFA)), 42,
     "077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5",
     "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865"),
    ("RFC 5869 test case 2, longer inputs and outputs", bytes(range(0x00, 0x50)), bytes(range(0x60, 0xB0)), bytes(range(0xB0, 0x100)), 82,
     "06a6b88c5853361a06104c9ceb35b45cef760014904671014a193f40c15fc244",
     "b11e398dc80327a1c8e7f78c596a49344f012eda2d4efad8a050cc4c19afa97c59045a99cac7827271cb41c65e590e09da3275600c2f09b8367793a9aca3db71cc30c58179ec3e87c14c01d5c1f3434f1d87"),
    ("RFC 5869 test case 3, zero-length salt and info", bytes([0x0B] * 22), b"", b"", 42,
     "19ef24a32c717b167f33a91d6f648bdf96596776afdb6377ac434c1c293ccb04",
     "8da4e775a563c18f715f802a063c5a31b8a11f5c5ee1879ec3454e5f3c738d2d9d201395faa4b61a96c8"),
)


def hkdf_document():
    cases = []
    for name, input_key_material, salt, info, length, expected_key, expected_output in RFC_CASES:
        pseudorandom_key, output = hkdf_sha256(input_key_material, salt, info, length)
        if pseudorandom_key.hex() != expected_key or output.hex() != expected_output:
            raise ValueError(f"{name} does not reproduce the published RFC 5869 values")
        cases.append({
            "name": name,
            "inputKeyMaterialHex": input_key_material.hex(),
            "saltHex": salt.hex(),
            "infoHex": info.hex(),
            "length": length,
            "pseudorandomKeyHex": expected_key,
            "outputKeyMaterialHex": expected_output,
        })
    return {"vectorSet": "hkdfSha256Rfc5869", "hash": "SHA-256", "source": "RFC 5869 appendix A.1 to A.3", "cases": cases}


EXAMPLE_HANDSHAKE_HASH = bytes(range(0x00, 0x20))
EXAMPLE_RESPONDER_NONCE = bytes(range(0x20, 0x40))
EXAMPLE_INITIATOR_NONCE = bytes(range(0x40, 0x60))
EXAMPLE_INPUTS = (EXAMPLE_HANDSHAKE_HASH, EXAMPLE_RESPONDER_NONCE, EXAMPLE_INITIATOR_NONCE)


def labelled_bytes(label):
    return hashlib.sha256(f"WDT SAS vector {label}".encode()).digest()


def with_bit_flipped(value, position, mask):
    changed = bytearray(value)
    changed[position] ^= mask
    return bytes(changed)


def find_code_inputs(label, accepts):
    handshake_hash, responder_nonce = labelled_bytes("handshake hash"), labelled_bytes("responder nonce")
    for counter in range(10000000):
        initiator_nonce = labelled_bytes(f"{label} {counter}")
        if accepts(*sas_code(handshake_hash, responder_nonce, initiator_nonce)):
            return handshake_hash, responder_nonce, initiator_nonce
    raise ValueError(f"no initiator nonce found for {label}")


def code_inputs():
    handshake_hash, responder_nonce, initiator_nonce = EXAMPLE_INPUTS
    return [
        ("all zero bytes", (bytes(32), bytes(32), bytes(32))),
        ("the example of PROTOCOL.md 4.4", EXAMPLE_INPUTS),
        ("all ff bytes", (bytes([0xFF] * 32), bytes([0xFF] * 32), bytes([0xFF] * 32))),
        ("a code below 10, five leading zeros", find_code_inputs("below ten", lambda sas_bytes, number: number < 10)),
        ("a code below 1,000, three leading zeros", find_code_inputs("below thousand", lambda sas_bytes, number: 10 <= number < 1000)),
        ("a code below 100,000, one leading zero", find_code_inputs("below hundred thousand", lambda sas_bytes, number: 10000 <= number < 100000)),
        ("first byte 80 or more, an unsigned reading", find_code_inputs("unsigned", lambda sas_bytes, number: sas_bytes[0] >= 0x80 and number >= 100000)),
        ("a code above 999,000", find_code_inputs("high", lambda sas_bytes, number: number > 999000)),
        ("the example with one bit of the handshake hash changed", (with_bit_flipped(handshake_hash, -1, 0x01), responder_nonce, initiator_nonce)),
        ("the example with one bit of the responder nonce changed", (handshake_hash, with_bit_flipped(responder_nonce, -1, 0x01), initiator_nonce)),
        ("the example with one bit of the initiator nonce changed", (handshake_hash, responder_nonce, with_bit_flipped(initiator_nonce, -1, 0x01))),
        ("the example with the two nonces swapped", (handshake_hash, initiator_nonce, responder_nonce)),
    ]


def code_case(name, inputs):
    handshake_hash, responder_nonce, initiator_nonce = inputs
    sas_bytes, sas_number = sas_code(handshake_hash, responder_nonce, initiator_nonce)
    code = f"{sas_number:06d}"
    return {
        "name": name,
        "handshakeHashHex": handshake_hash.hex(),
        "responderNonceHex": responder_nonce.hex(),
        "initiatorNonceHex": initiator_nonce.hex(),
        "commitmentHex": sas_commitment(handshake_hash, responder_nonce).hex(),
        "sasBytesHex": sas_bytes.hex(),
        "sasNumber": sas_number,
        "code": code,
        "displayWithSpace": f"{code[:3]} {code[3:]}",
        "displayWithHyphen": f"{code[:3]}-{code[3:]}",
    }


def sas_document():
    cases = [code_case(name, inputs) for name, inputs in code_inputs()]
    return {
        "vectorSet": "sasCodes",
        "derivation": {
            "hash": "SHA-256",
            "commitment": "SHA-256(commitmentLabel || handshakeHash || responderNonce)",
            "commitmentLabel": SAS_COMMITMENT_LABEL.decode(),
            "commitmentLabelHex": SAS_COMMITMENT_LABEL.hex(),
            "inputKeyMaterial": "handshakeHash || responderNonce || initiatorNonce",
            "saltHex": SAS_SALT.hex(),
            "info": SAS_INFO.decode(),
            "infoHex": SAS_INFO.hex(),
            "length": SAS_LENGTH,
            "reading": "first 4 bytes, unsigned 32-bit big-endian, modulo 1,000,000, six digits with leading zeros",
        },
        "cases": cases,
    }


def commitment_checks():
    handshake_hash, responder_nonce, initiator_nonce = EXAMPLE_INPUTS
    commitment = sas_commitment(handshake_hash, responder_nonce)
    valid = (handshake_hash, responder_nonce, commitment)
    other_hash = labelled_bytes("another session")
    other_commitment = sas_commitment(other_hash, responder_nonce)
    unlabelled = hashlib.sha256(handshake_hash + responder_nonce).digest()
    accepted = [
        ("the reveal of the example of PROTOCOL.md 4.4", valid),
        ("the same nonce in another session, with the commitment of that session", (other_hash, responder_nonce, other_commitment)),
    ]
    refused = [
        ("the last bit of the revealed nonce changed", "responderNonceHex", (handshake_hash, with_bit_flipped(responder_nonce, -1, 0x01), commitment)),
        ("the first bit of the revealed nonce changed", "responderNonceHex", (handshake_hash, with_bit_flipped(responder_nonce, 0, 0x80), commitment)),
        ("the initiator nonce revealed in place of the responder nonce", "responderNonceHex", (handshake_hash, initiator_nonce, commitment)),
        ("the last bit of the commitment changed", "commitmentHex", (handshake_hash, responder_nonce, with_bit_flipped(commitment, -1, 0x01))),
        ("the first bit of the commitment changed", "commitmentHex", (handshake_hash, responder_nonce, with_bit_flipped(commitment, 0, 0x80))),
        ("a commitment that another session made for the same nonce", "commitmentHex", (handshake_hash, responder_nonce, other_commitment)),
        ("a commitment without the label", "commitmentHex", (handshake_hash, responder_nonce, unlabelled)),
        ("a commitment with the initiator nonce in place of the responder nonce", "commitmentHex", (handshake_hash, responder_nonce, sas_commitment(handshake_hash, initiator_nonce))),
        ("one bit of the handshake hash of the initiator changed", "handshakeHashHex", (with_bit_flipped(handshake_hash, -1, 0x01), responder_nonce, commitment)),
        ("the initiator has the handshake hash of another session", "handshakeHashHex", (other_hash, responder_nonce, commitment)),
    ]
    return accepted, refused


def check_members(handshake_hash, responder_nonce, commitment):
    return {"handshakeHashHex": handshake_hash.hex(), "responderNonceHex": responder_nonce.hex(), "commitmentHex": commitment.hex()}


def commitment_check_document():
    accepted, refused = commitment_checks()
    cases = []
    for name, inputs in accepted:
        require_same(f"sas commitment: {name}", True, reveal_is_accepted(*inputs))
        cases.append({"name": name, **check_members(*inputs), "expected": "valid"})
    for name, changed_member, inputs in refused:
        require_same(f"sas commitment: {name}", False, reveal_is_accepted(*inputs))
        cases.append({
            "name": name,
            **check_members(*inputs),
            "expected": "refused",
            "changedMember": changed_member,
            "pairingFailureReason": "sasMismatch",
            "offerFailureCode": "malformedMessage",
        })
    return {"vectorSet": "sasCommitmentChecks", "cases": cases}
