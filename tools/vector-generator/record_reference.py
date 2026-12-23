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
CONTROL_STREAM_INDEX = 0
FIRST_DATA_STREAM_INDEX = 1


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


def is_chunk_record(decoded):
    return decoded["recordType"] in ("dataSegment", "chunkEnd")


def refused_before_the_manifest(decoded, context):
    if decoded["entryIndex"] >= MAXIMUM_ENTRY_COUNT or decoded["chunkIndex"] >= MAXIMUM_CHUNK_COUNT:
        return True
    if decoded["recordType"] == "chunkEnd" and decoded["chunkLength"] > CHUNK_BYTES:
        return True
    return context.get("sessionKind", TRANSFER_STREAM) != TRANSFER_STREAM


def waits_for_the_listing(context):
    on_data_stream = context.get("streamIndex", FIRST_DATA_STREAM_INDEX) != CONTROL_STREAM_INDEX
    return on_data_stream and not context.get("manifestComplete", False)


def breaks_the_entry(decoded, entry):
    if entry["entryKind"] == "directory" or decoded["chunkIndex"] >= chunk_count(entry["sizeBytes"]):
        return True
    expected_length = chunk_length(entry["sizeBytes"], decoded["chunkIndex"])
    if decoded["recordType"] == "dataSegment":
        return decoded["segmentOffset"] + decoded["payloadLength"] > expected_length
    return decoded["chunkLength"] != expected_length


def manifest_outcome(decoded, context):
    if "manifest" not in context:
        return VALID
    entry = manifest_entry(context["manifest"], decoded["entryIndex"])
    if entry is None:
        return WAITS_FOR_ENTRY if waits_for_the_listing(context) else VIOLATION
    return VIOLATION if breaks_the_entry(decoded, entry) else VALID


def context_outcome(decoded, context):
    if not is_chunk_record(decoded):
        return VALID
    return VIOLATION if refused_before_the_manifest(decoded, context) else manifest_outcome(decoded, context)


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


def breaks_the_stream_order(decoded, open_chunk):
    position = decoded["segmentOffset"] if decoded["recordType"] == "dataSegment" else decoded["chunkLength"]
    if open_chunk is None:
        return position != 0
    same_chunk = (open_chunk.entry_index, open_chunk.chunk_index) == (decoded["entryIndex"], decoded["chunkIndex"])
    return not same_chunk or position != len(open_chunk.data)


def stream_outcome(decoded, context, open_chunk):
    if not is_chunk_record(decoded):
        return VALID
    if refused_before_the_manifest(decoded, context) or breaks_the_stream_order(decoded, open_chunk):
        return VIOLATION
    return manifest_outcome(decoded, context)


def classify_stream(manifest, records, manifest_complete=True, stream_index=FIRST_DATA_STREAM_INDEX):
    context = {"manifest": manifest, "manifestComplete": manifest_complete, "streamIndex": stream_index}
    open_chunk, results = None, []
    for position, record in enumerate(records):
        decoded = decode_record(record)
        outcome = VIOLATION if decoded is None else stream_outcome(decoded, context, open_chunk)
        if outcome != VALID:
            return outcome, position, results
        if decoded["recordType"] == "dataSegment":
            open_chunk = open_chunk or OpenChunk(decoded["entryIndex"], decoded["chunkIndex"])
            open_chunk.data += decoded["payload"]
        elif decoded["recordType"] == "chunkEnd":
            received = open_chunk.data if open_chunk else b""
            results.append("verified" if blake3(received) == decoded["digest"] else "digestMismatch")
            open_chunk = None
    return VALID, None, results
