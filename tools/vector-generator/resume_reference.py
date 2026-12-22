from json_text import compact_text
from message_bases import TRANSFER_IDENTIFIER
from protocol_constants import CONTROL_JSON_MAXIMUM_BYTES

KINDS = ("completedEntryIndexRanges", "failedEntryIndexRanges", "partialEntries")


def merged_ranges(indexes):
    ranges = []
    for index in sorted(indexes):
        if ranges and index == ranges[-1][1] + 1:
            ranges[-1][1] = index
        else:
            ranges.append([index, index])
    return ranges


def partial_entries(journal):
    lost = set(journal["lostEntryIndexes"])
    partials = []
    for entry in sorted(journal["entries"], key=lambda candidate: candidate["entryIndex"]):
        if entry["outcome"] is not None:
            continue
        ranges = [] if entry["entryIndex"] in lost else entry["verifiedChunkIndexRanges"]
        if ranges or entry["restartCount"] > 0:
            partials.append({"entryIndex": entry["entryIndex"], "restartCount": entry["restartCount"], "verifiedChunkIndexRanges": ranges})
    return partials


def message(journal, arrays, is_last):
    return {
        "type": "resumeState",
        "transferIdentifier": TRANSFER_IDENTIFIER,
        "manifestEntryCount": journal["manifestEntryCount"],
        **arrays,
        "resumeStateComplete": is_last,
    }


def encoded_size(value):
    return len(compact_text(value).encode("utf-8"))


def empty_page_size(journal):
    return encoded_size(message(journal, empty_arrays(), False))


def size_with(size, arrays, kind, value):
    return size + encoded_size(value) + (1 if arrays[kind] else 0)


def empty_arrays():
    return {kind: [] for kind in KINDS}


def add_element(arrays, kind, value):
    arrays[kind].append(value)
    return arrays


def ordered_elements(journal):
    completed = merged_ranges([entry["entryIndex"] for entry in journal["entries"] if entry["outcome"] == "verified"])
    failed = merged_ranges([entry["entryIndex"] for entry in journal["entries"] if entry["outcome"] == "failed"])
    elements = [(pair[0], KINDS[0], pair) for pair in completed] + [(pair[0], KINDS[1], pair) for pair in failed]
    elements += [(partial["entryIndex"], KINDS[2], partial) for partial in partial_entries(journal)]
    return sorted(elements, key=lambda element: element[0])


def longest_fitting_prefix(journal, partial):
    low, high = 0, len(partial["verifiedChunkIndexRanges"])
    while low < high:
        middle = (low + high + 1) // 2
        trial = {**partial, "verifiedChunkIndexRanges": partial["verifiedChunkIndexRanges"][:middle]}
        low, high = (middle, high) if size_with(empty_page_size(journal), empty_arrays(), KINDS[2], trial) <= CONTROL_JSON_MAXIMUM_BYTES else (low, middle - 1)
    return {**partial, "verifiedChunkIndexRanges": partial["verifiedChunkIndexRanges"][:low]}


def resume_state_pages(journal):
    elements = ordered_elements(journal)
    whole = empty_arrays()
    for _, kind, value in elements:
        add_element(whole, kind, value)
    if encoded_size(message(journal, whole, True)) <= CONTROL_JSON_MAXIMUM_BYTES:
        return [message(journal, whole, True)]
    base_size = empty_page_size(journal)
    pages, current, size = [], empty_arrays(), base_size
    for _, kind, value in elements:
        if size_with(size, current, kind, value) > CONTROL_JSON_MAXIMUM_BYTES and any(current.values()):
            pages.append(current)
            current, size = empty_arrays(), base_size
        if size_with(size, current, kind, value) > CONTROL_JSON_MAXIMUM_BYTES:
            value = longest_fitting_prefix(journal, value)
        size = size_with(size, current, kind, value)
        add_element(current, kind, value)
    pages.append(current)
    return [message(journal, arrays, position == len(pages) - 1) for position, arrays in enumerate(pages)]
