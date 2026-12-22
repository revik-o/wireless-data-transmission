import functools

BLOCK_BYTES = 256
IDENTITY_BLOCK = bytes(range(BLOCK_BYTES))
BLOCKS_BY_FOLD = tuple(IDENTITY_BLOCK.translate(bytes(value ^ fold for value in range(BLOCK_BYTES))) for fold in range(BLOCK_BYTES))
DESCRIPTION = "byte at file offset o is the exclusive or of the eight bytes of o as a 64-bit unsigned integer"


def folded_bytes(value):
    fold = 0
    while value:
        fold ^= value & 0xFF
        value >>= 8
    return fold


def generated_byte(offset):
    return folded_bytes(offset)


def generated_bytes(start_offset, length):
    if length == 0:
        return b""
    first_block, last_block = start_offset // BLOCK_BYTES, (start_offset + length - 1) // BLOCK_BYTES
    joined = b"".join(BLOCKS_BY_FOLD[folded_bytes(block)] for block in range(first_block, last_block + 1))
    skipped = start_offset - first_block * BLOCK_BYTES
    return joined[skipped:skipped + length]


@functools.lru_cache(maxsize=None)
def cached_generated_bytes(start_offset, length):
    return generated_bytes(start_offset, length)
