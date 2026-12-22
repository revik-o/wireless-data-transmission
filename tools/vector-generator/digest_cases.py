import functools

from blake3_reference import blake3
from chunk_geometry import CHUNK_BYTES, chunk_count, chunk_length, chunk_offset
from generated_file_data import DESCRIPTION, cached_generated_bytes

MAXIMUM_SAFE_INTEGER = 2**53 - 1
INLINE_DATA_LIMIT_BYTES = 1025
GENERATOR_NAME = "offsetFold"
SYNTHETIC_RULE = "chunkDigest[i] is BLAKE3 of the 4-byte big-endian chunk index i"


@functools.lru_cache(maxsize=None)
def digest_of_generated_range(start_offset, length):
    return blake3(cached_generated_bytes(start_offset, length))


def synthetic_chunk_digest(chunk_index):
    return blake3(chunk_index.to_bytes(4, "big"))


def chunk_case(name, entry_size_bytes, chunk_index):
    length = chunk_length(entry_size_bytes, chunk_index)
    start = chunk_offset(chunk_index)
    case = {
        "name": name,
        "entrySizeBytes": entry_size_bytes,
        "chunkIndex": chunk_index,
        "chunkOffset": start,
        "chunkLength": length,
        "dataGenerator": GENERATOR_NAME,
        "chunkDigestHex": digest_of_generated_range(start, length).hex(),
    }
    if length <= INLINE_DATA_LIMIT_BYTES:
        case["dataHex"] = cached_generated_bytes(start, length).hex()
    return case


def chunk_digest_document():
    cases = [
        chunk_case("the zero-byte file has one chunk of length 0", 0, 0),
        chunk_case("a file of 1 byte", 1, 0),
        chunk_case("a file of 1,024 bytes, one BLAKE3 chunk", 1024, 0),
        chunk_case("a file of 1,025 bytes, two BLAKE3 chunks", 1025, 0),
        chunk_case("a file of 65,506 bytes, the largest DataSegment payload", 65506, 0),
        chunk_case("a file of exactly 8,388,608 bytes", CHUNK_BYTES, 0),
        chunk_case("a file of 8,388,609 bytes, chunk 0 is full", CHUNK_BYTES + 1, 0),
        chunk_case("a file of 8,388,609 bytes, chunk 1 has 1 byte", CHUNK_BYTES + 1, 1),
        chunk_case("a file of 2^32 + 5 bytes, chunk 512 starts at offset 2^32 and has 5 bytes", 2**32 + 5, 512),
        chunk_case("a file of 2^32 + 8,388,608 bytes, chunk 512 is a full chunk above 4 GiB", 2**32 + CHUNK_BYTES, 512),
        chunk_case("a file of 2^32 + 8,388,609 bytes, chunk 513 has 1 byte", 2**32 + CHUNK_BYTES + 1, 513),
        chunk_case("a file of 2^53 - 2^23 + 3 bytes, chunk 2^30 - 1 has 3 bytes at offset 2^53 - 2^23", (2**30 - 1) * CHUNK_BYTES + 3, 2**30 - 1),
    ]
    return {"vectorSet": "chunkDigests", "dataGeneratorDescription": DESCRIPTION, "chunkBytes": CHUNK_BYTES, "cases": cases}


def geometry_case(name, size_bytes):
    count = chunk_count(size_bytes)
    last_index = count - 1
    return {"name": name, "entrySizeBytes": size_bytes, "chunkCount": count, "lastChunkIndex": last_index, "lastChunkOffset": chunk_offset(last_index), "lastChunkLength": chunk_length(size_bytes, last_index)}


def chunk_geometry_document():
    sizes = [
        ("zero bytes", 0), ("1 byte", 1), ("8,388,607 bytes", CHUNK_BYTES - 1), ("8,388,608 bytes", CHUNK_BYTES), ("8,388,609 bytes", CHUNK_BYTES + 1),
        ("2 chunks exactly", 2 * CHUNK_BYTES), ("2^32 - 1 bytes", 2**32 - 1), ("2^32 bytes, 512 chunks", 2**32), ("2^32 + 1 bytes, 513 chunks", 2**32 + 1),
        ("2^40 bytes", 2**40), ("2^53 - 2^23 bytes", 2**53 - CHUNK_BYTES), ("2^53 - 2^23 + 1 bytes", 2**53 - CHUNK_BYTES + 1), ("2^53 - 1 bytes, the largest size", MAXIMUM_SAFE_INTEGER),
    ]
    return {"vectorSet": "chunkGeometry", "rule": "chunkCount = max(1, ceil(entrySizeBytes / 8388608)); a chunk index at or above chunkCount is outside the entry; chunkLength = min(8388608, entrySizeBytes - chunkIndex * 8388608), and 0 for a zero-byte file", "cases": [geometry_case(name, size) for name, size in sizes]}


def entry_digest(chunk_digests):
    return blake3(b"".join(chunk_digests))


def real_entry_case(name, size_bytes):
    digests = [digest_of_generated_range(chunk_offset(index), chunk_length(size_bytes, index)) for index in range(chunk_count(size_bytes))]
    return {"name": name, "entrySizeBytes": size_bytes, "chunkCount": len(digests), "chunkDigestsHex": [digest.hex() for digest in digests], "chunkDigestSource": f"BLAKE3 of the chunks of the {GENERATOR_NAME} file", "entryDigestHex": entry_digest(digests).hex()}


def synthetic_entry_case(name, size_bytes, count):
    digests = [synthetic_chunk_digest(index) for index in range(count)]
    case = {"name": name, "entrySizeBytes": size_bytes, "chunkCount": count, "chunkDigestRule": SYNTHETIC_RULE, "entryDigestHex": entry_digest(digests).hex()}
    return {**case, "chunkDigestsHex": [digest.hex() for digest in digests]} if count <= 3 else case


def reversed_pair_case():
    digests = [synthetic_chunk_digest(1), synthetic_chunk_digest(0)]
    return {"name": "the digests of two chunks in the other order give another entry digest", "entrySizeBytes": CHUNK_BYTES + 1, "chunkCount": 2, "chunkDigestRule": "chunkDigest[0] is BLAKE3 of the 4-byte big-endian number 1 and chunkDigest[1] is BLAKE3 of the 4-byte big-endian number 0", "chunkDigestsHex": [digest.hex() for digest in digests], "entryDigestHex": entry_digest(digests).hex()}


def entry_digest_document():
    cases = [
        real_entry_case("the zero-byte file, BLAKE3 of the digest of empty input", 0),
        real_entry_case("a file of 1 byte, the entry digest is not the chunk digest", 1),
        real_entry_case("a file of exactly 8,388,608 bytes, one chunk", CHUNK_BYTES),
        real_entry_case("a file of 8,388,609 bytes, two chunks", CHUNK_BYTES + 1),
        reversed_pair_case(),
        synthetic_entry_case("3 chunks", 2 * CHUNK_BYTES + 1, 3),
        synthetic_entry_case("31 chunks, 992 bytes of digests", 30 * CHUNK_BYTES + 1, 31),
        synthetic_entry_case("32 chunks, exactly one BLAKE3 chunk of digests", 31 * CHUNK_BYTES + 1, 32),
        synthetic_entry_case("33 chunks, two BLAKE3 chunks of digests", 32 * CHUNK_BYTES + 1, 33),
        synthetic_entry_case("513 chunks, a file of 2^32 + 1 bytes", 2**32 + 1, 513),
        synthetic_entry_case("1,025 chunks", 1024 * CHUNK_BYTES + 1, 1025),
    ]
    return {"vectorSet": "entryDigests", "rule": "entryDigest is BLAKE3 of the concatenation of the 32-byte chunk digests in chunk index order (PROTOCOL.md 7.2 item 1)", "dataGeneratorDescription": DESCRIPTION, "cases": cases}


def digest_documents():
    return {"digests/chunk-digests.json": chunk_digest_document(), "digests/chunk-geometry.json": chunk_geometry_document(), "digests/entry-digests.json": entry_digest_document()}
