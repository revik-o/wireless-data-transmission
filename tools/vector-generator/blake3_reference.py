import struct

MASK = 0xFFFFFFFF
BLOCK_BYTES = 64
CHUNK_BYTES = 1024
CHUNK_START = 1
CHUNK_END = 2
PARENT = 4
ROOT = 8
INITIAL_VECTOR = (0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19)
MESSAGE_PERMUTATION = (2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8)
ROUND_COUNT = 7
QUARTER_ROUNDS = ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15), (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14))


def rotate_right(value, distance):
    return ((value >> distance) | (value << (32 - distance))) & MASK


def mix(state, first, second, third, fourth, message_x, message_y):
    state[first] = (state[first] + state[second] + message_x) & MASK
    state[fourth] = rotate_right(state[fourth] ^ state[first], 16)
    state[third] = (state[third] + state[fourth]) & MASK
    state[second] = rotate_right(state[second] ^ state[third], 12)
    state[first] = (state[first] + state[second] + message_y) & MASK
    state[fourth] = rotate_right(state[fourth] ^ state[first], 8)
    state[third] = (state[third] + state[fourth]) & MASK
    state[second] = rotate_right(state[second] ^ state[third], 7)


def compress(chaining_value, block_words, counter, block_length, flags):
    state = list(chaining_value) + list(INITIAL_VECTOR[:4]) + [counter & MASK, counter >> 32, block_length, flags]
    words = list(block_words)
    for round_number in range(ROUND_COUNT):
        for position, (first, second, third, fourth) in enumerate(QUARTER_ROUNDS):
            mix(state, first, second, third, fourth, words[2 * position], words[2 * position + 1])
        if round_number < ROUND_COUNT - 1:
            words = [words[index] for index in MESSAGE_PERMUTATION]
    return [state[index] ^ state[index + 8] for index in range(8)] + [state[index + 8] ^ chaining_value[index] for index in range(8)]


def block_words(block):
    padded = block + bytes(BLOCK_BYTES - len(block))
    return struct.unpack("<16I", padded)


class Output:
    def __init__(self, chaining_value, words, counter, block_length, flags):
        self.chaining_value = chaining_value
        self.words = words
        self.counter = counter
        self.block_length = block_length
        self.flags = flags

    def chaining(self):
        return compress(self.chaining_value, self.words, self.counter, self.block_length, self.flags)[:8]

    def root_bytes(self, length):
        output = bytearray()
        block_counter = 0
        while len(output) < length:
            output += struct.pack("<16I", *compress(self.chaining_value, self.words, block_counter, self.block_length, self.flags | ROOT))
            block_counter += 1
        return bytes(output[:length])


def chunk_output(chunk, chunk_counter):
    chaining_value = list(INITIAL_VECTOR)
    blocks = [chunk[start:start + BLOCK_BYTES] for start in range(0, len(chunk), BLOCK_BYTES)] or [b""]
    for position, block in enumerate(blocks):
        flags = (CHUNK_START if position == 0 else 0) | (CHUNK_END if position == len(blocks) - 1 else 0)
        if position == len(blocks) - 1:
            return Output(chaining_value, block_words(block), chunk_counter, len(block), flags)
        chaining_value = compress(chaining_value, block_words(block), chunk_counter, BLOCK_BYTES, flags)[:8]


def parent_output(left_chaining_value, right_chaining_value):
    return Output(list(INITIAL_VECTOR), tuple(left_chaining_value) + tuple(right_chaining_value), 0, BLOCK_BYTES, PARENT)


def blake3(data, length=32):
    chunk_count = max(1, -(-len(data) // CHUNK_BYTES))
    stack = []
    for chunk_counter in range(chunk_count - 1):
        output = chunk_output(data[chunk_counter * CHUNK_BYTES:(chunk_counter + 1) * CHUNK_BYTES], chunk_counter)
        chaining_value = output.chaining()
        completed = chunk_counter + 1
        while completed % 2 == 0:
            chaining_value = parent_output(stack.pop(), chaining_value).chaining()
            completed //= 2
        stack.append(chaining_value)
    final = chunk_output(data[(chunk_count - 1) * CHUNK_BYTES:], chunk_count - 1)
    while stack:
        final = parent_output(stack.pop(), final.chaining())
    return final.root_bytes(length)
