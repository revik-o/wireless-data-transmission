import hashlib
import hmac

SAS_COMMITMENT_LABEL = b"WDT SAS commitment v1"
SAS_INFO = b"WDT SAS v2"
SAS_SALT = bytes(32)
SAS_LENGTH = 8


def hkdf_sha256(input_key_material, salt, info, length):
    pseudorandom_key = hmac.new(salt or bytes(32), input_key_material, hashlib.sha256).digest()
    output, block, counter = b"", b"", 1
    while len(output) < length:
        block = hmac.new(pseudorandom_key, block + info + bytes([counter]), hashlib.sha256).digest()
        output += block
        counter += 1
    return pseudorandom_key, output[:length]


def sas_commitment(handshake_hash, responder_nonce):
    return hashlib.sha256(SAS_COMMITMENT_LABEL + handshake_hash + responder_nonce).digest()


def sas_code(handshake_hash, responder_nonce, initiator_nonce):
    _, sas_bytes = hkdf_sha256(handshake_hash + responder_nonce + initiator_nonce, SAS_SALT, SAS_INFO, SAS_LENGTH)
    sas_number = int.from_bytes(sas_bytes[:4], "big") % 1000000
    return sas_bytes, sas_number


def reveal_is_accepted(handshake_hash, responder_nonce, received_commitment):
    return sas_commitment(handshake_hash, responder_nonce) == received_commitment
