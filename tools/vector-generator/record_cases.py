from blake3_reference import blake3
from chunk_geometry import CHUNK_BYTES, chunk_length, chunk_offset
from digest_cases import digest_of_generated_range
from generated_file_data import DESCRIPTION, cached_generated_bytes
from json_text import compact_text
from message_bases import TRANSFER_IDENTIFIER
from record_codec import (
    CONTROL_MESSAGE,
    DATA_SEGMENT,
    MAXIMUM_SEGMENT_PAYLOAD_BYTES,
    chunk_end_record,
    control_record,
    data_segment_record,
    ping_record,
    pong_record,
)
from record_reference import PRESENCE, WITHOUT_TRANSFER, classify_frame_length, classify_record
from vector_mismatch import require_same

MANIFEST = [
    {"entryIndex": 0, "entryKind": "file", "sizeBytes": 100},
    {"entryIndex": 1, "entryKind": "directory", "sizeBytes": 0},
    {"entryIndex": 2, "entryKind": "file", "sizeBytes": 0},
    {"entryIndex": 3, "entryKind": "file", "sizeBytes": 2 * CHUNK_BYTES + 10},
    {"entryIndex": 4, "entryKind": "file", "sizeBytes": 2**32 + 5},
    {"entryIndex": 5, "entryKind": "file", "sizeBytes": 2**53 - 1},
    {"entryIndex": 6, "entryKind": "file", "sizeBytes": (2**30 - 1) * CHUNK_BYTES + 3},
]
CONTEXT_WITH_MANIFEST = {"manifest": MANIFEST}
CONTEXT_WITH_LARGE_FIRST_ENTRY = {"manifest": [{"entryIndex": 0, "entryKind": "file", "sizeBytes": MAXIMUM_SEGMENT_PAYLOAD_BYTES}]}
CONTEXT_WITH_COMPLETE_MANIFEST = {"manifest": MANIFEST, "manifestComplete": True}
ZERO_DIGEST = bytes(32)
ERROR_MESSAGE = compact_text({"type": "transferContinue", "transferIdentifier": TRANSFER_IDENTIFIER})


def generated_segment(entry_index, chunk_index, segment_offset, length):
    payload = cached_generated_bytes(chunk_offset(chunk_index) + segment_offset, length)
    return data_segment_record(entry_index, chunk_index, segment_offset, payload)


def chunk_end_of_generated(entry_index, chunk_index, size_bytes):
    length = chunk_length(size_bytes, chunk_index)
    return chunk_end_record(entry_index, chunk_index, length, digest_of_generated_range(chunk_offset(chunk_index), length))


def record_specifications():
    small_payload = bytes(range(10))
    return [
        ("a control message record", control_record(ERROR_MESSAGE), None),
        ("a control message record of 2 bytes, the shortest body", control_record("{}"), None),
        ("a Ping", ping_record(), None),
        ("a Pong", pong_record(), None),
        ("a DataSegment of 10 bytes", data_segment_record(0, 0, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of 1 byte, the shortest payload", data_segment_record(0, 0, 99, b"\xaa"), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of entry 3, chunk 513 at segment offset 65,506 (the worked example of CROSS_LANGUAGE_NETWORKING.md 6)", data_segment_record(3, 513, 65506, small_payload), None),
        ("a DataSegment of chunk 512, the first chunk above 4 GiB, of entry 4", generated_segment(4, 512, 0, 5), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of chunk 511, the last chunk below 4 GiB, ending at segment offset 8,388,608", data_segment_record(0xFFFFFFFF, 511, CHUNK_BYTES - 10, small_payload), None),
        ("a DataSegment of the last chunk 2^30 - 1 of the largest file, 2^53 - 1 bytes", generated_segment(5, 2**30 - 1, 0, 3), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of the largest file covering the last three bytes of the entry", generated_segment(5, 2**30 - 1, CHUNK_BYTES - 4, 3), CONTEXT_WITH_MANIFEST),
        ("a DataSegment with every u32 field at its maximum minus the payload", data_segment_record(0xFFFFFFFF, 0xFFFFFFFF, CHUNK_BYTES - 1, b"\x01"), None),
        ("a ChunkEnd of the zero-byte file with the BLAKE3 digest of empty input", chunk_end_of_generated(2, 0, 0), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of a file of 100 bytes with its BLAKE3 digest", chunk_end_of_generated(0, 0, 100), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of 8,388,608 bytes with its BLAKE3 digest", chunk_end_record(3, 0, CHUNK_BYTES, digest_of_generated_range(0, CHUNK_BYTES)), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of chunk 2, the last chunk, 10 bytes", chunk_end_of_generated(3, 2, 2 * CHUNK_BYTES + 10), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of chunk 512, 5 bytes above 4 GiB", chunk_end_of_generated(4, 512, 2**32 + 5), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of chunk 2^30 - 1, 3 bytes", chunk_end_of_generated(6, 2**30 - 1, (2**30 - 1) * CHUNK_BYTES + 3), CONTEXT_WITH_MANIFEST),
        ("a record of 0 bytes, the plaintext of a frame of 16 bytes", b"", None),
        ("an unknown record type 0", b"\x00", None),
        ("an unknown record type 6", b"\x06" + bytes(8), None),
        ("an unknown record type 255", b"\xff", None),
        ("a control message record without a body", bytes([CONTROL_MESSAGE]), None),
        ("a control message record with a body of 1 byte", bytes([CONTROL_MESSAGE]) + b"{", None),
        ("a Ping with a body", ping_record() + b"\x00", None),
        ("a Pong with a body", pong_record() + b"\x00", None),
        ("a ChunkEnd of 43 bytes", chunk_end_record(0, 0, 100, ZERO_DIGEST)[:-1], None),
        ("a ChunkEnd of 45 bytes", chunk_end_record(0, 0, 100, ZERO_DIGEST) + b"\x00", None),
        ("a ChunkEnd of 1 byte", bytes([3]), None),
        ("a DataSegment without payload", data_segment_record(0, 0, 0, b""), None),
        ("a DataSegment with a header of 11 bytes", bytes([DATA_SEGMENT]) + bytes(11), None),
        ("a DataSegment with only its type byte", bytes([DATA_SEGMENT]), None),
        ("a DataSegment that ends one byte past 8,388,608", data_segment_record(0, 0, CHUNK_BYTES - 9, small_payload), None),
        ("a DataSegment at segment offset 8,388,608", data_segment_record(0, 0, CHUNK_BYTES, b"\x01"), None),
        ("a DataSegment at segment offset 2^32 - 1", data_segment_record(0, 0, 0xFFFFFFFF, b"\x01"), None),
        ("a DataSegment of chunk 1 of a file of 100 bytes, at the chunk count", data_segment_record(0, 1, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of chunk 2^32 - 1, outside every entry", data_segment_record(0, 0xFFFFFFFF, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of chunk 2^30 of the largest file, at the chunk count", data_segment_record(5, 2**30, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of chunk 513 of a file with 513 chunks, at the chunk count", data_segment_record(4, 513, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of 10 bytes at segment offset 95 of a file of 100 bytes, ending 5 bytes past the chunk", data_segment_record(0, 0, 95, small_payload), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of 6 bytes at segment offset 95 of a file of 100 bytes, ending past the chunk by one", data_segment_record(0, 0, 95, small_payload[:6]), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of 5 bytes at segment offset 95 of a file of 100 bytes, ending exactly at the chunk end", data_segment_record(0, 0, 95, small_payload[:5]), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of 1 byte for the zero-byte file", data_segment_record(2, 0, 0, b"\x01"), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of 11 bytes in the last chunk of 10 bytes", data_segment_record(3, 2, 0, small_payload + b"\x01"), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of an entry that the manifest lists as a directory", data_segment_record(1, 0, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of an entry that the manifest lists as a directory", chunk_end_record(1, 0, 0, blake3(b"")), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of chunk 1 of the zero-byte file, at the chunk count", chunk_end_record(2, 1, 0, blake3(b"")), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of an entry that an incomplete manifest does not list yet", data_segment_record(9, 0, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of an entry that an incomplete manifest does not list yet", chunk_end_record(9, 0, 100, ZERO_DIGEST), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of an entry that a complete manifest does not list", data_segment_record(9, 0, 0, small_payload), CONTEXT_WITH_COMPLETE_MANIFEST),
        ("a ChunkEnd of an entry that a complete manifest does not list", chunk_end_record(9, 0, 100, ZERO_DIGEST), CONTEXT_WITH_COMPLETE_MANIFEST),
        ("a DataSegment of entry 9,999,999, the last possible entry, that the incomplete manifest does not list yet", data_segment_record(9_999_999, 0, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of entry 9,999,999 that the incomplete manifest does not list yet", chunk_end_record(9_999_999, 0, 100, ZERO_DIGEST), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of entry 10,000,000, which no manifest can list", data_segment_record(10_000_000, 0, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of entry 10,000,000, which no manifest can list", chunk_end_record(10_000_000, 0, 100, ZERO_DIGEST), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of entry 10,000,000 with a complete manifest", data_segment_record(10_000_000, 0, 0, small_payload), CONTEXT_WITH_COMPLETE_MANIFEST),
        ("a DataSegment of entry 10,000,000 without a manifest", data_segment_record(10_000_000, 0, 0, small_payload), None),
        ("a ChunkEnd of entry 10,000,000 without a manifest", chunk_end_record(10_000_000, 0, 100, ZERO_DIGEST), None),
        ("a DataSegment of entry 2^32 - 1 without a manifest", data_segment_record(0xFFFFFFFF, 0, 0, small_payload), None),
        ("a DataSegment of entry 9,999,999 without a manifest", data_segment_record(9_999_999, 0, 0, small_payload), None),
        ("a DataSegment of chunk 2^30 of an entry that an incomplete manifest does not list yet", data_segment_record(9, 2**30, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of chunk 2^30 of an entry that an incomplete manifest does not list yet", chunk_end_record(9, 2**30, 100, ZERO_DIGEST), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of chunk 2^30 of an entry that a complete manifest does not list", data_segment_record(9, 2**30, 0, small_payload), CONTEXT_WITH_COMPLETE_MANIFEST),
        ("a DataSegment of chunk 2^30 without a manifest", data_segment_record(0, 2**30, 0, small_payload), None),
        ("a ChunkEnd of chunk 2^30 without a manifest", chunk_end_record(0, 2**30, 100, ZERO_DIGEST), None),
        ("a DataSegment of chunk 2^32 - 1 without a manifest", data_segment_record(0, 0xFFFFFFFF, 0, small_payload), None),
        ("a DataSegment of chunk 2^30 - 1 of an entry that an incomplete manifest does not list yet", data_segment_record(9, 2**30 - 1, 0, small_payload), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of chunk 2^30 - 1 of an entry that an incomplete manifest does not list yet", chunk_end_record(9, 2**30 - 1, 100, ZERO_DIGEST), CONTEXT_WITH_MANIFEST),
        ("a DataSegment of chunk 2^30 - 1 without a manifest", data_segment_record(0, 2**30 - 1, 0, small_payload), None),
        ("a ChunkEnd of chunkLength 8,388,609 without a manifest", chunk_end_record(0, 0, CHUNK_BYTES + 1, ZERO_DIGEST), None),
        ("a ChunkEnd of chunkLength 2^32 - 1 without a manifest", chunk_end_record(0, 0, 0xFFFFFFFF, ZERO_DIGEST), None),
        ("a ChunkEnd of chunkLength 8,388,609 of an entry that an incomplete manifest does not list yet", chunk_end_record(9, 0, CHUNK_BYTES + 1, ZERO_DIGEST), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of chunkLength 2^32 - 1 of an entry that an incomplete manifest does not list yet", chunk_end_record(9, 0, 0xFFFFFFFF, ZERO_DIGEST), CONTEXT_WITH_MANIFEST),
        ("a ChunkEnd of chunkLength 8,388,608 of an entry that an incomplete manifest does not list yet", chunk_end_record(9, 0, CHUNK_BYTES, ZERO_DIGEST), CONTEXT_WITH_MANIFEST),
        ("a DataSegment on a presence session", data_segment_record(0, 0, 0, small_payload), {"sessionKind": PRESENCE}),
        ("a ChunkEnd on a presence session", chunk_end_record(0, 0, 100, ZERO_DIGEST), {"sessionKind": PRESENCE}),
        ("a DataSegment on a session without a transfer", data_segment_record(0, 0, 0, small_payload), {"sessionKind": WITHOUT_TRANSFER}),
        ("a ChunkEnd on a session without a transfer", chunk_end_record(0, 0, 100, ZERO_DIGEST), {"sessionKind": WITHOUT_TRANSFER}),
        ("a Ping on a presence session", ping_record(), {"sessionKind": PRESENCE}),
    ]


def maximum_payload_cases():
    payload = cached_generated_bytes(0, MAXIMUM_SEGMENT_PAYLOAD_BYTES)
    header = data_segment_record(0, 0, 0, b"")
    require_same("maximum segment record length", 65519, len(header) + len(payload))
    cases = []
    for suffix, context in (("in a manifest whose entry 0 has 65,506 bytes", CONTEXT_WITH_LARGE_FIRST_ENTRY), ("in a manifest whose entry 0 has 100 bytes, past the chunk", CONTEXT_WITH_MANIFEST)):
        expected, decoded = classify_record(header + payload, context)
        cases.append({
            "name": f"a DataSegment with the largest payload, 65,506 bytes, a record of 65,519 bytes, {suffix}",
            "recordHeaderHex": header.hex(),
            "payloadGenerator": {"generator": "offsetFold", "startOffset": 0, "length": MAXIMUM_SEGMENT_PAYLOAD_BYTES},
            "context": context,
            "expected": expected,
            **({"decoded": decoded} if decoded else {}),
        })
    return cases


def record_document():
    cases = []
    for name, record, context in record_specifications():
        expected, decoded = classify_record(record, context)
        case = {"name": name, "recordHex": record.hex(), **({"context": context} if context else {}), "expected": expected, **({"decoded": decoded} if decoded else {})}
        cases.append(case)
    cases.extend(maximum_payload_cases())
    return {
        "vectorSet": "records",
        "specification": "PROTOCOL.md section 5 and section 11 items 3 and 11",
        "dataGeneratorDescription": DESCRIPTION,
        "scope": "The record layer only: a ControlMessage body is checked for its length, not for JSON (messages/ and json-rules.json do that). Plaintexts above 65,519 bytes cannot arrive, because a frame has at most 65,535 bytes of ciphertext.",
        "cases": cases,
    }


def frame_document():
    cases = [
        {"name": f"a frame of {length} bytes", "frameLength": length, "expected": classify_frame_length(length)}
        for length in (0, 1, 15, 16, 17, 18, 65535)
    ]
    return {"vectorSet": "transportFrames", "rule": "A transport frame is a 2-byte length and that many bytes of ciphertext, 17 to 65,535 (PROTOCOL.md section 5). A shorter frame is protocolViolation before decryption.", "cases": cases}
