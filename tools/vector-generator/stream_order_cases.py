from blake3_reference import blake3
from chunk_geometry import CHUNK_BYTES
from generated_file_data import cached_generated_bytes
from record_codec import chunk_end_record, control_record, data_segment_record, ping_record, pong_record
from record_reference import classify_stream

MANIFEST = [
    {"entryIndex": 0, "entryKind": "file", "sizeBytes": 100},
    {"entryIndex": 1, "entryKind": "directory", "sizeBytes": 0},
    {"entryIndex": 2, "entryKind": "file", "sizeBytes": 0},
    {"entryIndex": 3, "entryKind": "file", "sizeBytes": 2 * CHUNK_BYTES + 10},
    {"entryIndex": 4, "entryKind": "file", "sizeBytes": 50},
    {"entryIndex": 5, "entryKind": "file", "sizeBytes": CHUNK_BYTES + 100},
]
CONTROL_TEXT = '{"type":"transferContinue","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"}'
DATA = cached_generated_bytes(0, 100)
LAST_CHUNK_DATA = cached_generated_bytes(2 * CHUNK_BYTES, 10)


def segment(entry_index, chunk_index, offset, data):
    return data_segment_record(entry_index, chunk_index, offset, data)


def end(entry_index, chunk_index, data, length=None, digest=None):
    return chunk_end_record(entry_index, chunk_index, len(data) if length is None else length, blake3(data) if digest is None else digest)


def stream_specifications():
    first_chunk = [segment(0, 0, 0, DATA[:40]), segment(0, 0, 40, DATA[40:80]), segment(0, 0, 80, DATA[80:])]
    return [
        ("a chunk of 100 bytes in three segments", first_chunk + [end(0, 0, DATA)]),
        ("a zero-byte file as a ChunkEnd without segments", [end(2, 0, b"")]),
        ("control records, Ping and Pong between the segments", [segment(0, 0, 0, DATA[:60]), control_record(CONTROL_TEXT), ping_record(), segment(0, 0, 60, DATA[60:]), pong_record(), end(0, 0, DATA)]),
        ("small files back to back without a wait", first_chunk + [end(0, 0, DATA), end(2, 0, b""), segment(4, 0, 0, DATA[:50]), end(4, 0, DATA[:50])]),
        ("the last chunk of a file of 16,777,226 bytes has 10 bytes", [segment(3, 2, 0, LAST_CHUNK_DATA), end(3, 2, LAST_CHUNK_DATA)]),
        ("a chunk that is sent again after a rejection", first_chunk + [end(0, 0, DATA, digest=bytes(32))] + first_chunk + [end(0, 0, DATA)]),
        ("a digest that differs is no protocol violation", first_chunk + [end(0, 0, DATA, digest=bytes(32))]),
        ("a gap in segmentOffset", [segment(0, 0, 0, DATA[:40]), segment(0, 0, 50, DATA[50:])]),
        ("an overlap in segmentOffset", [segment(0, 0, 0, DATA[:40]), segment(0, 0, 30, DATA[30:])]),
        ("the same segment sent twice", [segment(0, 0, 0, DATA[:40]), segment(0, 0, 0, DATA[:40])]),
        ("the first segment of a chunk does not start at offset 0", [segment(0, 0, 10, DATA[10:])]),
        ("a DataSegment of a second chunk before the ChunkEnd of the first", [segment(3, 0, 0, b"\x01" * 100), segment(3, 1, 0, b"\x02" * 100)]),
        ("a DataSegment of chunk 1 while chunk 0 is open, at the offset of the bytes received", [segment(5, 0, 0, DATA[:40]), segment(5, 1, 40, DATA[40:50])]),
        ("a ChunkEnd of chunk 1 while chunk 0 is open, with the length of the bytes received, which is the length of chunk 1", [segment(5, 0, 0, DATA), end(5, 1, DATA)]),
        ("a ChunkEnd with the length of the chunk from the manifest after fewer bytes", [segment(0, 0, 0, DATA[:40]), end(0, 0, DATA)]),
        ("a DataSegment of another entry before the ChunkEnd", [segment(0, 0, 0, DATA[:40]), segment(4, 0, 0, DATA[:10])]),
        ("a ChunkEnd of another chunk than the open one", [segment(0, 0, 0, DATA), end(4, 0, DATA[:50])]),
        ("a ChunkEnd whose length is one less than the bytes received", first_chunk + [end(0, 0, DATA, length=99)]),
        ("a ChunkEnd whose length is one more than the bytes received", first_chunk + [end(0, 0, DATA, length=101)]),
        ("a ChunkEnd with a length equal to the bytes received but not to the manifest", [segment(0, 0, 0, DATA[:90]), end(0, 0, DATA[:90])]),
        ("a ChunkEnd with length 0 for a file of 100 bytes", [end(0, 0, b"")]),
        ("a ChunkEnd of 1 byte for the zero-byte file without a segment", [end(2, 0, b"", length=1)]),
        ("a ChunkEnd of the first chunk of a large file with the length of the last chunk", [segment(3, 0, 0, b"\x01" * 10), end(3, 0, b"\x01" * 10)]),
        ("a DataSegment of 101 bytes for a file of 100 bytes", [segment(0, 0, 0, DATA + b"\x01")]),
        ("a second DataSegment that ends one byte past the file of 100 bytes", [segment(0, 0, 0, DATA[:90]), segment(0, 0, 90, DATA[90:] + b"\x01")]),
        ("a DataSegment for the zero-byte file", [segment(2, 0, 0, b"\x01")]),
        ("a DataSegment of 11 bytes in the last chunk of 10 bytes", [segment(3, 2, 0, LAST_CHUNK_DATA + b"\x01")]),
        ("a DataSegment for a directory entry", [segment(1, 0, 0, DATA[:10])]),
        ("a DataSegment of chunk 1 of a file of 100 bytes", [segment(0, 1, 0, DATA[:10])]),
        ("a DataSegment of an entry that the complete manifest does not list", first_chunk + [end(0, 0, DATA), segment(9, 0, 0, DATA[:10])], True),
        ("a ChunkEnd of an entry that the complete manifest does not list", [end(9, 0, b"")], True),
        ("a DataSegment of entry 10,000,000 is a violation even while the manifest is incomplete", first_chunk + [end(0, 0, DATA), segment(10_000_000, 0, 0, DATA[:10])], False),
        ("a DataSegment of an entry that the manifest has not listed yet makes the stream wait", first_chunk + [end(0, 0, DATA), segment(9, 0, 0, DATA[:10])], False),
        ("a ChunkEnd of an entry that the manifest has not listed yet makes the stream wait", [end(9, 0, b"")], False),
        ("a DataSegment of an entry that is not listed while a chunk is in progress is refused at once, at the offset of the bytes received", [segment(0, 0, 0, DATA[:40]), segment(9, 0, 40, DATA[40:50])], False),
        ("a ChunkEnd of an entry that is not listed while a chunk is in progress is refused at once, with the length of the bytes received", [segment(0, 0, 0, DATA[:40]), end(9, 0, DATA[:40])], False),
        ("a DataSegment with segmentOffset 1 of an entry that is not listed, with no chunk in progress", [segment(9, 0, 1, DATA[:10])], False),
        ("a ChunkEnd with chunkLength 1 of an entry that is not listed, with no chunk in progress", [end(9, 0, DATA[:1])], False),
        ("on stream 0 a DataSegment of an entry that is not listed yet is refused", first_chunk + [end(0, 0, DATA), segment(9, 0, 0, DATA[:10])], False, 0),
        ("on stream 0 a ChunkEnd of an entry that is not listed yet is refused", [end(9, 0, b"")], False, 0),
        ("on stream 0 a chunk of a listed entry is valid", first_chunk + [end(0, 0, DATA)], False, 0),
        ("on stream 3 a DataSegment of an entry that is not listed yet makes the stream wait", [segment(9, 0, 0, DATA[:10])], False, 3),
    ]


def stream_order_document():
    cases = []
    for name, records, *rest in stream_specifications():
        manifest_complete = rest[0] if rest else True
        stream_index = {"streamIndex": rest[1]} if len(rest) > 1 else {}
        expected, position, results = classify_stream(MANIFEST, records, manifest_complete, *stream_index.values())
        case = {"name": name, "manifest": MANIFEST, "manifestComplete": manifest_complete, **stream_index, "recordsHex": [record.hex() for record in records], "expected": expected}
        positions = {"protocolViolation": "violationAtRecordIndex", "waitsForEntry": "waitsAtRecordIndex"}
        case.update({positions[expected]: position} if expected in positions else {})
        case["expectedChunkResults"] = results
        cases.append(case)
    return {
        "vectorSet": "streamOrder",
        "specification": "PROTOCOL.md section 5 and 7 item 5, section 11 item 3",
        "scope": "One stream of one transfer on a session that carries data. A runner feeds the records in order. A violation ends the session at the record named by violationAtRecordIndex, and expectedChunkResults lists the outcome of every ChunkEnd before it. Each record is checked in the order of PROTOCOL.md section 5: fixed limits, session, stream order, listing, entry. streamIndex is 1 when absent. manifestComplete says whether the manifest has been received completely: a record of an entry that a complete manifest does not list is a violation at that record (a receiver that waited for the entry ends the session when the manifest completes, with the same result), and with an incomplete manifest the receiver of a data stream (streamIndex 1 to 3) stops reading the stream at that record, waitsForEntry at waitsAtRecordIndex, which is no violation. Stream 0 never waits: such a record is a violation there. expectedChunkResults has one entry per ChunkEnd: verified when the BLAKE3 digest of the bytes received matches, digestMismatch otherwise (7 item 6, which is a chunkRejection and not a protocol violation).",
        "cases": cases,
    }
