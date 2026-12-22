import struct

MASK = 0xFFFFFFFF
TAG_BYTES = 16
KEY_BYTES = 32
CONSTANTS = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
POLY1305_PRIME = (1 << 130) - 5
POLY1305_CLAMP = 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF


class AuthenticationFailure(Exception):
    pass


def rotate_left(value, distance):
    return ((value << distance) | (value >> (32 - distance))) & MASK


def quarter_round(state, first, second, third, fourth):
    state[first] = (state[first] + state[second]) & MASK
    state[fourth] = rotate_left(state[fourth] ^ state[first], 16)
    state[third] = (state[third] + state[fourth]) & MASK
    state[second] = rotate_left(state[second] ^ state[third], 12)
    state[first] = (state[first] + state[second]) & MASK
    state[fourth] = rotate_left(state[fourth] ^ state[first], 8)
    state[third] = (state[third] + state[fourth]) & MASK
    state[second] = rotate_left(state[second] ^ state[third], 7)


def chacha20_block(key, counter, nonce):
    initial = list(CONSTANTS) + list(struct.unpack("<8I", key)) + [counter] + list(struct.unpack("<3I", nonce))
    state = list(initial)
    for _ in range(10):
        for indexes in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15), (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)):
            quarter_round(state, *indexes)
    return struct.pack("<16I", *[(word + start) & MASK for word, start in zip(state, initial)])


def chacha20_encrypt(key, counter, nonce, data):
    output = bytearray()
    for block_index in range(0, len(data), 64):
        keystream = chacha20_block(key, counter + block_index // 64, nonce)
        output += bytes(left ^ right for left, right in zip(data[block_index:block_index + 64], keystream))
    return bytes(output)


def poly1305_tag(one_time_key, message):
    multiplier = int.from_bytes(one_time_key[:16], "little") & POLY1305_CLAMP
    addend = int.from_bytes(one_time_key[16:], "little")
    accumulator = 0
    for start in range(0, len(message), 16):
        block = message[start:start + 16]
        accumulator = (accumulator + int.from_bytes(block + b"\x01", "little")) * multiplier % POLY1305_PRIME
    return ((accumulator + addend) & ((1 << 128) - 1)).to_bytes(16, "little")


def padded_to_sixteen(data):
    return data + bytes(-len(data) % 16)


def authenticated_data(associated_data, ciphertext):
    return padded_to_sixteen(associated_data) + padded_to_sixteen(ciphertext) + struct.pack("<QQ", len(associated_data), len(ciphertext))


def seal(key, nonce, associated_data, plaintext):
    one_time_key = chacha20_block(key, 0, nonce)[:32]
    ciphertext = chacha20_encrypt(key, 1, nonce, plaintext)
    return ciphertext + poly1305_tag(one_time_key, authenticated_data(associated_data, ciphertext))


def open_sealed(key, nonce, associated_data, sealed):
    ciphertext, tag = sealed[:-TAG_BYTES], sealed[-TAG_BYTES:]
    one_time_key = chacha20_block(key, 0, nonce)[:32]
    expected = poly1305_tag(one_time_key, authenticated_data(associated_data, ciphertext))
    difference = 0
    for left, right in zip(expected, tag):
        difference |= left ^ right
    if len(sealed) < TAG_BYTES or difference:
        raise AuthenticationFailure()
    return chacha20_encrypt(key, 1, nonce, ciphertext)
