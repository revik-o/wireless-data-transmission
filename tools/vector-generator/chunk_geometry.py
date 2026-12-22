CHUNK_BYTES = 8388608
MAXIMUM_CHUNK_COUNT = 2**30


def chunk_count(size_bytes):
    return max(1, -(-size_bytes // CHUNK_BYTES))


def chunk_offset(chunk_index):
    return chunk_index * CHUNK_BYTES


def chunk_length(size_bytes, chunk_index):
    return 0 if size_bytes == 0 else min(CHUNK_BYTES, size_bytes - chunk_index * CHUNK_BYTES)
