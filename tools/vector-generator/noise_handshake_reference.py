from chacha20_poly1305_reference import AuthenticationFailure
from noise_symmetric_reference import SymmetricState
from x25519_reference import FIELD_PRIME, KEY_BYTES, public_key, x25519

INITIATOR = "initiator"
RESPONDER = "responder"
MESSAGE_PATTERNS = (("e",), ("e", "ee", "s", "es"), ("s", "se"))
ZERO_RESULT = bytes(KEY_BYTES)

NON_CANONICAL = "nonCanonicalKey"
LOW_ORDER = "lowOrderKey"
DECRYPTION_FAILED = "handshakeDecryptionFailed"


class HandshakeFailure(Exception):
    def __init__(self, kind, message_number, operation, token):
        super().__init__(kind)
        self.kind = kind
        self.message_number = message_number
        self.operation = operation
        self.token = token


def checked_diffie_hellman(private_key, remote_public_key):
    value = int.from_bytes(remote_public_key, "little")
    if value >> 255 or value >= FIELD_PRIME:
        return None, NON_CANONICAL
    shared_secret = x25519(private_key, remote_public_key)
    if shared_secret == ZERO_RESULT:
        return None, LOW_ORDER
    return shared_secret, None


class HandshakeState:
    def __init__(self, role, prologue, static_private_key, ephemeral_private_key, static_public_key_override=None):
        self.role = role
        self.symmetric = SymmetricState(prologue)
        self.static_private_key = static_private_key
        self.ephemeral_private_key = ephemeral_private_key
        self.remote_static_public_key = None
        self.remote_ephemeral_public_key = None
        self.static_public_key = static_public_key_override or (public_key(static_private_key) if static_private_key else None)
        self.next_message_number = 1

    @property
    def handshake_hash(self):
        return self.symmetric.handshake_hash

    def diffie_hellman(self, token, message_number, operation):
        initiator = self.role == INITIATOR
        own_static_first = {"ee": False, "es": not initiator, "se": initiator}[token]
        if token == "ee":
            private, remote = self.ephemeral_private_key, self.remote_ephemeral_public_key
        elif own_static_first:
            private, remote = self.static_private_key, self.remote_ephemeral_public_key
        else:
            private, remote = self.ephemeral_private_key, self.remote_static_public_key
        shared_secret, failure = checked_diffie_hellman(private, remote)
        if failure:
            raise HandshakeFailure(failure, message_number, operation, token)
        self.symmetric.mix_key(shared_secret)

    def write_message(self, payload):
        message_number = self.next_message_number
        output = b""
        for token in MESSAGE_PATTERNS[message_number - 1]:
            if token == "e":
                output += public_key(self.ephemeral_private_key)
                self.symmetric.mix_hash(public_key(self.ephemeral_private_key))
            elif token == "s":
                output += self.symmetric.encrypt_and_hash(self.static_public_key)
            else:
                self.diffie_hellman(token, message_number, "write")
        output += self.symmetric.encrypt_and_hash(payload)
        self.next_message_number += 1
        return output

    def read_message(self, message):
        message_number = self.next_message_number
        position = 0
        try:
            for token in MESSAGE_PATTERNS[message_number - 1]:
                if token == "e":
                    self.remote_ephemeral_public_key = message[position:position + KEY_BYTES]
                    self.symmetric.mix_hash(self.remote_ephemeral_public_key)
                    position += KEY_BYTES
                elif token == "s":
                    length = KEY_BYTES + (16 if self.symmetric.cipher.has_key() else 0)
                    self.remote_static_public_key = self.symmetric.decrypt_and_hash(message[position:position + length])
                    position += length
                else:
                    self.diffie_hellman(token, message_number, "read")
            payload = self.symmetric.decrypt_and_hash(message[position:])
        except AuthenticationFailure:
            raise HandshakeFailure(DECRYPTION_FAILED, message_number, "read", None)
        self.next_message_number += 1
        return payload

    def split(self):
        first, second = self.symmetric.split()
        return (first, second) if self.role == INITIATOR else (second, first)
