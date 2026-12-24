from protocol_constants import (
    CHUNK_BYTES,
    FILES_CLIPBOARD_MAXIMUM_BYTES,
    FILES_CLIPBOARD_MAXIMUM_ENTRIES,
    IMAGE_CLIPBOARD_MAXIMUM_BYTES,
)

MAXIMUM_LISTED_ITEMS = 100


def ranges_are_ordered(ranges):
    for position, (first, last) in enumerate(ranges):
        if first > last:
            return False
        if position and first <= ranges[position - 1][1] + 1:
            return False
    return True


def covered_indexes(ranges):
    return {index for first, last in ranges for index in range(first, last + 1)}


def expected_chunk_count(size_bytes):
    return max(1, -(-size_bytes // CHUNK_BYTES))


def transfer_offer_problems(message, context):
    listed = message["items"]
    problems = []
    if len(listed) != min(message["itemCount"], MAXIMUM_LISTED_ITEMS):
        problems.append("items does not hold min(itemCount, 100) items")
    if [item["itemIndex"] for item in listed] != list(range(len(listed))):
        problems.append("itemIndex is not the position")
    return problems


def transfer_decision_problems(message, context):
    hello = context.get("receiverDeviceHello")
    if hello and message["maximumParallelStreams"] > hello["maximumParallelStreams"]:
        return ["more streams than the receiver's deviceHello"]
    return []


def manifest_batch_problems(message, context):
    entries = message["entries"]
    indexes = [entry["entryIndex"] for entry in entries]
    problems = []
    first_index = indexes[0] if indexes else 0
    if indexes != list(range(first_index, first_index + len(indexes))):
        problems.append("entryIndex values are not consecutive and ascending")
    if "offerItemCount" in context and any(entry["itemIndex"] >= context["offerItemCount"] for entry in entries):
        problems.append("itemIndex is not below itemCount")
    if any(entry["entryKind"] == "directory" and entry["sizeBytes"] != 0 for entry in entries):
        problems.append("a directory has a size")
    return problems


def chunk_acknowledgement_problems(message, context):
    return ["ranges are not ordered"] if any(not ranges_are_ordered(entry["chunkIndexRanges"]) for entry in message["acknowledgements"]) else []


def entry_end_problems(message, context):
    return ["chunkCount does not match sizeBytes"] if any(entry["chunkCount"] != expected_chunk_count(entry["sizeBytes"]) for entry in message["entries"]) else []


def resume_state_problems(message, context):
    problems = []
    ranges = {name: message[name] for name in ("completedEntryIndexRanges", "failedEntryIndexRanges")}
    if any(not ranges_are_ordered(entry_ranges) for entry_ranges in ranges.values()):
        problems.append("entry index ranges are not ordered")
    completed, failed = (covered_indexes(ranges[name]) for name in ranges)
    listed = [entry["entryIndex"] for entry in message["partialEntries"]]
    partial = set(listed)
    entry_count = message["manifestEntryCount"]
    if listed != sorted(partial):
        problems.append("partialEntries are not in ascending order with each index once")
    if any(index >= entry_count for index in completed):
        problems.append("a completed range does not end below manifestEntryCount")
    if any(index >= entry_count for index in failed):
        problems.append("a failed range does not end below manifestEntryCount")
    if any(entry["entryIndex"] >= entry_count and entry["verifiedChunkIndexRanges"] for entry in message["partialEntries"]):
        problems.append("a partial entry at or above manifestEntryCount has a chunk range")
    if completed & failed or completed & partial or failed & partial:
        problems.append("entry index ranges overlap each other or partialEntries")
    if any(not ranges_are_ordered(entry["verifiedChunkIndexRanges"]) for entry in message["partialEntries"]):
        problems.append("chunk ranges are not ordered")
    return problems


def clipboard_item_problems(message, context):
    if message["contentKind"] == "files" and len(message["fileItems"]) > message["fileItemCount"]:
        return ["more fileItems than fileItemCount"]
    return []


RULES = {
    "transferOffer": transfer_offer_problems,
    "transferDecision": transfer_decision_problems,
    "manifestBatch": manifest_batch_problems,
    "chunkAcknowledgementBatch": chunk_acknowledgement_problems,
    "entryEndBatch": entry_end_problems,
    "resumeState": resume_state_problems,
    "clipboardItem": clipboard_item_problems,
}


def cross_field_problems(type_name, message, context):
    return RULES[type_name](message, context) if type_name in RULES else []


def clipboard_offer_is_declined(message):
    kind = message["clipboardContentKind"]
    if kind == "none":
        return False
    total_bytes = message.get("totalBytesEstimate")
    total_entries = message.get("totalEntryCountEstimate")
    if message["manifestStreaming"] or total_bytes is None or total_entries is None:
        return True
    if kind == "image":
        single_file = len(message["items"]) == 1 and message["items"][0]["itemKind"] == "file"
        return not single_file or total_entries != 1 or total_bytes > IMAGE_CLIPBOARD_MAXIMUM_BYTES
    return total_entries < message["itemCount"] or total_entries > FILES_CLIPBOARD_MAXIMUM_ENTRIES or total_bytes > FILES_CLIPBOARD_MAXIMUM_BYTES
