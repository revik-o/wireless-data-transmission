import hashlib
import hmac
import struct

from chacha20_poly1305_reference import open_sealed, seal

PROTOCOL_NAME = b"Noise_XX_25519_ChaChaPoly_SHA256"
HASH_BYTES = 32
MAXIMUM_NONCE = 2**64 - 1


class NonceExhausted(Exception):
    pass


def hmac_hash(key, data):
    return hmac.new(key, data, hashlib.sha256).digest()


def noise_hkdf(chaining_key, input_key_material, output_count):
    temporary_key = hmac_hash(chaining_key, input_key_material)
    outputs, previous = [], b""
    for counter in range(1, output_count + 1):
        previous = hmac_hash(temporary_key, previous + bytes([counter]))
        outputs.append(previous)
    return outputs


def chacha_poly_nonce(counter):
    return bytes(4) + struct.pack("<Q", counter)


class CipherState:
    def __init__(self, key=None):
        self.key = key
        self.nonce = 0

    def has_key(self):
        return self.key is not None

    def encrypt_with_associated_data(self, associated_data, plaintext):
        if self.key is None:
            return plaintext
        if self.nonce == MAXIMUM_NONCE:
            raise NonceExhausted()
        sealed = seal(self.key, chacha_poly_nonce(self.nonce), associated_data, plaintext)
        self.nonce += 1
        return sealed

    def decrypt_with_associated_data(self, associated_data, ciphertext):
        if self.key is None:
            return ciphertext
        if self.nonce == MAXIMUM_NONCE:
            raise NonceExhausted()
        plaintext = open_sealed(self.key, chacha_poly_nonce(self.nonce), associated_data, ciphertext)
        self.nonce += 1
        return plaintext


class SymmetricState:
    def __init__(self, prologue):
        self.handshake_hash = PROTOCOL_NAME.ljust(HASH_BYTES, b"\x00") if len(PROTOCOL_NAME) <= HASH_BYTES else hashlib.sha256(PROTOCOL_NAME).digest()
        self.chaining_key = self.handshake_hash
        self.cipher = CipherState()
        self.mix_hash(prologue)

    def mix_hash(self, data):
        self.handshake_hash = hashlib.sha256(self.handshake_hash + data).digest()

    def mix_key(self, input_key_material):
        self.chaining_key, temporary_key = noise_hkdf(self.chaining_key, input_key_material, 2)
        self.cipher = CipherState(temporary_key)

    def encrypt_and_hash(self, plaintext):
        ciphertext = self.cipher.encrypt_with_associated_data(self.handshake_hash, plaintext)
        self.mix_hash(ciphertext)
        return ciphertext

    def decrypt_and_hash(self, ciphertext):
        plaintext = self.cipher.decrypt_with_associated_data(self.handshake_hash, ciphertext)
        self.mix_hash(ciphertext)
        return plaintext

    def split(self):
        first_key, second_key = noise_hkdf(self.chaining_key, b"", 2)
        return CipherState(first_key), CipherState(second_key)

