import struct

from blake3_reference import blake3
from chunk_geometry import CHUNK_BYTES, MAXIMUM_CHUNK_COUNT, chunk_count, chunk_length, chunk_offset
from record_codec import CHUNK_END, CONTROL_MESSAGE, DATA_SEGMENT, MAXIMUM_PLAINTEXT_BYTES, PING, PONG

VALID = "valid"
VIOLATION = "protocolViolation"
WAITS_FOR_ENTRY = "waitsForEntry"
TRANSFER_STREAM = "transferStream"
PRESENCE = "presence"
WITHOUT_TRANSFER = "withoutTransfer"
CONTROL_BODY_MINIMUM_BYTES = 2
CONTROL_BODY_MAXIMUM_BYTES = 65518
DATA_SEGMENT_HEADER_BYTES = 12
CHUNK_END_BODY_BYTES = 44
MINIMUM_FRAME_BYTES = 17
MAXIMUM_ENTRY_COUNT = 10_000_000


def classify_frame_length(frame_length):
    return VALID if frame_length >= MINIMUM_FRAME_BYTES else VIOLATION


def decode_record(record):
    if not 1 <= len(record) <= MAXIMUM_PLAINTEXT_BYTES:
        return None
    record_type, body = record[0], record[1:]
    if record_type == CONTROL_MESSAGE and CONTROL_BODY_MINIMUM_BYTES <= len(body) <= CONTROL_BODY_MAXIMUM_BYTES:
        return {"recordType": "controlMessage", "bodyHex": body.hex()}
    if record_type in (PING, PONG) and not body:
        return {"recordType": "ping" if record_type == PING else "pong"}
    if record_type == DATA_SEGMENT and len(body) > DATA_SEGMENT_HEADER_BYTES:
        entry_index, chunk_index, segment_offset = struct.unpack(">III", body[:DATA_SEGMENT_HEADER_BYTES])
        payload = body[DATA_SEGMENT_HEADER_BYTES:]
        if segment_offset + len(payload) > CHUNK_BYTES:
            return None
        return {"recordType": "dataSegment", "entryIndex": entry_index, "chunkIndex": chunk_index, "segmentOffset": segment_offset, "fileOffset": str(chunk_offset(chunk_index) + segment_offset), "payloadLength": len(payload), "payload": payload}
    if record_type == CHUNK_END and len(body) == CHUNK_END_BODY_BYTES:
        entry_index, chunk_index, length = struct.unpack(">III", body[:12])
        return {"recordType": "chunkEnd", "entryIndex": entry_index, "chunkIndex": chunk_index, "chunkLength": length, "blake3DigestHex": body[12:].hex(), "digest": body[12:]}
    return None


def manifest_entry(manifest, entry_index):
    return next((entry for entry in manifest if entry["entryIndex"] == entry_index), None)


def context_outcome(decoded, context):
    if decoded["recordType"] not in ("dataSegment", "chunkEnd"):
        return VALID
    if context.get("sessionKind", TRANSFER_STREAM) != TRANSFER_STREAM:
        return VIOLATION
    if decoded["entryIndex"] >= MAXIMUM_ENTRY_COUNT or decoded["chunkIndex"] >= MAXIMUM_CHUNK_COUNT:
        return VIOLATION
    if "manifest" not in context:
        return VALID
    entry = manifest_entry(context["manifest"], decoded["entryIndex"])
    if entry is None:
        return VIOLATION if context.get("manifestComplete", False) else WAITS_FOR_ENTRY
    if entry["entryKind"] == "directory" or decoded["chunkIndex"] >= chunk_count(entry["sizeBytes"]):
        return VIOLATION
    past_chunk = decoded["recordType"] == "dataSegment" and decoded["segmentOffset"] + decoded["payloadLength"] > chunk_length(entry["sizeBytes"], decoded["chunkIndex"])
    return VIOLATION if past_chunk else VALID


def public_form(decoded):
    return {key: value for key, value in decoded.items() if key not in ("payload", "digest")} | ({"payloadHex": decoded["payload"].hex()} if "payload" in decoded else {})


def classify_record(record, context=None):
    context = context or {}
    decoded = decode_record(record)
    if decoded is None:
        return VIOLATION, None
    outcome = context_outcome(decoded, context)
    return outcome, None if outcome == VIOLATION else public_form(decoded)


class OpenChunk:
    def __init__(self, entry_index, chunk_index):
        self.entry_index = entry_index
        self.chunk_index = chunk_index
        self.data = b""


def classify_stream(manifest, records, manifest_complete=True):
    context = {"manifest": manifest, "manifestComplete": manifest_complete}
    open_chunk, results = None, []
    for position, record in enumerate(records):
        decoded = decode_record(record)
        outcome = None if decoded is None else context_outcome(decoded, context)
        if outcome in (None, VIOLATION):
            return VIOLATION, position, results
        if outcome == WAITS_FOR_ENTRY:
            return WAITS_FOR_ENTRY, position, results
        kind = decoded["recordType"]
        if kind == "dataSegment":
            if open_chunk is None:
                open_chunk = OpenChunk(decoded["entryIndex"], decoded["chunkIndex"])
            if (open_chunk.entry_index, open_chunk.chunk_index) != (decoded["entryIndex"], decoded["chunkIndex"]) or decoded["segmentOffset"] != len(open_chunk.data):
                return VIOLATION, position, results
            open_chunk.data += decoded["payload"]
        elif kind == "chunkEnd":
            received = open_chunk or OpenChunk(decoded["entryIndex"], decoded["chunkIndex"])
            entry = manifest_entry(manifest, decoded["entryIndex"])
            expected_length = chunk_length(entry["sizeBytes"], decoded["chunkIndex"]) if entry else None
            same_chunk = (received.entry_index, received.chunk_index) == (decoded["entryIndex"], decoded["chunkIndex"])
            if not same_chunk or decoded["chunkLength"] != len(received.data) or decoded["chunkLength"] != expected_length:
                return VIOLATION, position, results
            results.append("verified" if blake3(received.data) == decoded["digest"] else "digestMismatch")
            open_chunk = None
    return VALID, None, results
