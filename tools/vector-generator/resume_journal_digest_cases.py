from blake3_reference import blake3
from chunk_geometry import CHUNK_BYTES, chunk_count, chunk_length, chunk_offset
from control_message_classifier import VALID, classify_control_message
from digest_cases import GENERATOR_NAME, digest_of_generated_range, entry_digest
from generated_file_data import DESCRIPTION, cached_generated_bytes
from json_text import compact_text
from message_bases import TRANSFER_IDENTIFIER
from resume_cases import entry as journal_entry, journal
from resume_reference import resume_state_pages
from vector_mismatch import require_same

SMALL_BYTES = 3000
FLIPPED_BYTE_OFFSET = 1500
TWO_CHUNK_BYTES = CHUNK_BYTES + 1
THREE_CHUNK_BYTES = 2 * CHUNK_BYTES + 1


def verified_chunk(size_bytes, chunk_index):
    return {"chunkIndex": chunk_index, "chunkDigestHex": digest_of_generated_range(chunk_offset(chunk_index), chunk_length(size_bytes, chunk_index)).hex()}


def on_disk_digest(size_bytes, chunk_index, flipped_offsets):
    start, length = chunk_offset(chunk_index), chunk_length(size_bytes, chunk_index)
    changed = [offset - start for offset in flipped_offsets if start <= offset < start + length]
    if not changed:
        return digest_of_generated_range(start, length).hex()
    data = bytearray(cached_generated_bytes(start, length))
    for position in changed:
        data[position] ^= 0xFF
    return blake3(bytes(data)).hex()


def ranges_of(indexes):
    ranges = []
    for index in sorted(indexes):
        if ranges and ranges[-1][1] == index - 1:
            ranges[-1][1] = index
        else:
            ranges.append([index, index])
    return ranges


def tracked_entry(entry_index, size_bytes, verified_indexes, restart_count=0, outcome=None, part_state="present", part_length=None, flipped_offsets=()):
    chunks = [verified_chunk(size_bytes, index) for index in verified_indexes]
    length = size_bytes if part_length is None else part_length
    part = {"state": part_state}
    if part_state == "present":
        last = max(verified_indexes) if verified_indexes else None
        long_enough = last is not None and length >= chunk_offset(last) + chunk_length(size_bytes, last)
        part = {"state": "present", "lengthBytes": length, "flippedByteOffsets": list(flipped_offsets), "lastVerifiedChunkDigestOnDiskHex": on_disk_digest(size_bytes, last, flipped_offsets) if long_enough else None}
    entry = {"entryIndex": entry_index, "sizeBytes": size_bytes, "chunkCount": chunk_count(size_bytes), "outcome": outcome, "restartCount": restart_count, "verifiedChunks": chunks, "partFile": part}
    if verified_indexes and len(verified_indexes) == chunk_count(size_bytes):
        entry["entryDigestHex"] = entry_digest([digest_of_generated_range(chunk_offset(index), chunk_length(size_bytes, index)) for index in range(chunk_count(size_bytes))]).hex()
    return entry


def progress_is_lost(entry):
    if entry["outcome"] is not None or not entry["verifiedChunks"]:
        return False
    part = entry["partFile"]
    if part["state"] == "missing" or part["lastVerifiedChunkDigestOnDiskHex"] is None:
        return True
    recorded = max(entry["verifiedChunks"], key=lambda chunk: chunk["chunkIndex"])
    return part["lastVerifiedChunkDigestOnDiskHex"] != recorded["chunkDigestHex"]


def case_document(name, *entries, manifest_entry_count=None):
    lost = [entry["entryIndex"] for entry in entries if progress_is_lost(entry)]
    state = journal(manifest_entry_count or len(entries), [journal_entry(entry["entryIndex"], entry["outcome"], entry["restartCount"], [tuple(pair) for pair in ranges_of(chunk["chunkIndex"] for chunk in entry["verifiedChunks"])]) for entry in entries], lost)
    pages = resume_state_pages(state)
    return {"name": name, "transferIdentifier": TRANSFER_IDENTIFIER, "entries": list(entries), "journal": state, "lostEntryIndexes": lost, "expectedPages": pages}


def journal_digest_cases():
    return [
        case_document("a part file that holds the verified chunks is kept", tracked_entry(0, SMALL_BYTES, [0]), tracked_entry(1, TWO_CHUNK_BYTES, [0, 1])),
        case_document("a part file preallocated to the full entry size is kept when only its last chunk is verified", tracked_entry(0, TWO_CHUNK_BYTES, [1], part_length=TWO_CHUNK_BYTES)),
        case_document("a part file shorter than the end of the last verified chunk loses its progress", tracked_entry(0, SMALL_BYTES, [0], restart_count=1, part_length=SMALL_BYTES - 1)),
        case_document("a missing part file loses its progress", tracked_entry(0, SMALL_BYTES, [0], part_state="missing")),
        case_document("a changed byte in the last verified chunk loses its progress and keeps the restart count", tracked_entry(0, SMALL_BYTES, [0], restart_count=2, flipped_offsets=[FLIPPED_BYTE_OFFSET])),
        case_document("a changed byte in an earlier chunk is not found: only the last verified chunk is checked", tracked_entry(0, TWO_CHUNK_BYTES, [0, 1], flipped_offsets=[5])),
        case_document("the last verified chunk is the one with the highest index, also with a gap before it", tracked_entry(0, THREE_CHUNK_BYTES, [0, 2], flipped_offsets=[2 * CHUNK_BYTES])),
        case_document("a gap chunk that was never verified is not checked", tracked_entry(0, THREE_CHUNK_BYTES, [0, 2], flipped_offsets=[CHUNK_BYTES + 3])),
        case_document("an entry with a restart count and no verified chunk needs no part file", tracked_entry(0, SMALL_BYTES, [], restart_count=1, part_state="missing")),
        case_document("an entry with an outcome is not checked", tracked_entry(0, SMALL_BYTES, [0], outcome="verified", part_state="missing"), tracked_entry(1, SMALL_BYTES, [0])),
        case_document("losses and survivors in one journal", tracked_entry(0, SMALL_BYTES, [0], part_state="missing"), tracked_entry(1, SMALL_BYTES, [0]), tracked_entry(2, SMALL_BYTES, [0], flipped_offsets=[0]), tracked_entry(3, SMALL_BYTES, [0], outcome="failed")),
    ]


def journal_digest_document(library):
    cases = journal_digest_cases()
    for case in cases:
        for message in case["expectedPages"]:
            require_same(f"journal digests: {case['name']}", VALID, classify_control_message(library, compact_text(message).encode("utf-8")))
    return {"vectorSet": "resumeJournalDigests", "dataGeneratorDescription": DESCRIPTION, "dataGenerator": GENERATOR_NAME, "chunkBytes": CHUNK_BYTES, "rule": "PROTOCOL.md 7.3 step 9: an entry without an outcome and with a verified chunk loses its progress when its .wdtpart file does not exist, is shorter than the end of its last verified chunk, or its last verified chunk has another BLAKE3 digest than the journal recorded; no other chunk is read", "cases": cases}
