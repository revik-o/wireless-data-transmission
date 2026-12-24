from chunk_geometry import MAXIMUM_CHUNK_COUNT
from json_text import Raw
from message_bases import (
    MISSING,
    chunk_range_entry,
    device_hello,
    entry_end,
    file_item,
    manifest_entry,
    partial_entry,
)
from message_case_spec import INVALID, spec, uuid_with

DECLINED = "declined"
SAFE_MAXIMUM = 9007199254740991
HUNDRED_ITEMS = [file_item(position, f"file{position}.bin", 1) for position in range(100)]
IMAGE_OFFER = {
    "title": "Clipboard image",
    "itemCount": 1,
    "items": [file_item(0, "image.png", 1000)],
    "totalBytesEstimate": 1000,
    "totalEntryCountEstimate": 1,
    "clipboardContentKind": "image",
}
FILES_OFFER = {"title": "Copied files", "clipboardContentKind": "files", "totalBytesEstimate": 5000, "totalEntryCountEstimate": 40}
RECEIVER_CONTEXT = {"receiverDeviceHello": device_hello(4)}
SMALL_RECEIVER_CONTEXT = {"receiverDeviceHello": device_hello(2)}
ZERO_BYTE_ENTRY = entry_end(0, 0, 1)
CHUNK = 8388608


def changed(base, **members):
    return {**base, **members}


def file_entries(count):
    return [{**manifest_entry(position, 0, "f", "file", 0), "modifiedAtEpochMilliseconds": 0} for position in range(count)]


def indexed_entries(*entry_indexes):
    return [manifest_entry(entry_index) for entry_index in entry_indexes]


def between_two_entries(chunk_ranges):
    return [chunk_range_entry(0, [[0, 0]]), chunk_range_entry(1, chunk_ranges), chunk_range_entry(2, [[0, 0]])]


TRANSFER_OFFER = [
    ("transferOffer", [
        spec("2 files"),
        spec("itemCount 10,000 with 100 items", {"itemCount": 10000, "items": HUNDRED_ITEMS}),
        spec("folder with entryCountEstimate", {"itemCount": 1, "items": [{"itemIndex": 0, "displayName": "Pictures", "itemKind": "folder", "entryCountEstimate": 12}]}),
        spec("clipboardContentKind none", {"clipboardContentKind": "none"}),
        spec("clipboardContentKind image", IMAGE_OFFER),
        spec("clipboardContentKind files", FILES_OFFER),
        spec("image offer with manifestStreaming true", changed(IMAGE_OFFER, manifestStreaming=True), DECLINED),
        spec("image offer without totalBytesEstimate", changed(IMAGE_OFFER, totalBytesEstimate=MISSING), DECLINED),
        spec("image offer without totalEntryCountEstimate", changed(IMAGE_OFFER, totalEntryCountEstimate=MISSING), DECLINED),
        spec("image offer of exactly 16 MiB", changed(IMAGE_OFFER, totalBytesEstimate=16777216)),
        spec("image offer one byte past 16 MiB", changed(IMAGE_OFFER, totalBytesEstimate=16777217), DECLINED),
        spec("image offer with two items", changed(IMAGE_OFFER, itemCount=2, items=[file_item(0), file_item(1)], totalEntryCountEstimate=2), DECLINED),
        spec("files offer of exactly 1 GiB", changed(FILES_OFFER, totalBytesEstimate=1073741824)),
        spec("files offer one byte past 1 GiB", changed(FILES_OFFER, totalBytesEstimate=1073741825), DECLINED),
        spec("files offer of exactly 10,000 entries", changed(FILES_OFFER, totalEntryCountEstimate=10000)),
        spec("files offer of 10,001 entries", changed(FILES_OFFER, totalEntryCountEstimate=10001), DECLINED),
        spec("files offer with manifestStreaming true", changed(FILES_OFFER, manifestStreaming=True), DECLINED),
        spec("files offer without totalBytesEstimate", changed(FILES_OFFER, totalBytesEstimate=MISSING), DECLINED),
        spec("image offer with 0 entries", changed(IMAGE_OFFER, totalEntryCountEstimate=0), DECLINED),
        spec("files offer with 2 items and 1 entry", changed(FILES_OFFER, itemCount=2, items=[file_item(0), file_item(1)], totalEntryCountEstimate=1), DECLINED),
        spec("files offer with 2 items and 2 entries", changed(FILES_OFFER, itemCount=2, items=[file_item(0), file_item(1)], totalEntryCountEstimate=2)),
        spec("files offer of 10,000 items, 100 of them listed, with 10,000 entries", changed(FILES_OFFER, itemCount=10000, items=HUNDRED_ITEMS, totalEntryCountEstimate=10000)),
        spec("files offer of 10,000 items, 100 of them listed, with 9,999 entries", changed(FILES_OFFER, itemCount=10000, items=HUNDRED_ITEMS, totalEntryCountEstimate=9999), DECLINED),
        spec("image offer with 1 item and 2 entries", changed(IMAGE_OFFER, totalEntryCountEstimate=2), DECLINED),
        spec("image offer with two items and 1 entry", changed(IMAGE_OFFER, itemCount=2, items=[file_item(0, "image.png", 500), file_item(1, "second.png", 500)]), DECLINED),
        spec("image offer with a folder and 1 entry", changed(IMAGE_OFFER, items=[{"itemIndex": 0, "displayName": "Pictures", "itemKind": "folder"}]), DECLINED),
        spec("itemCount 0", {"itemCount": 0}, INVALID),
        spec("itemCount 10,001", {"itemCount": 10001, "items": HUNDRED_ITEMS}, INVALID),
        spec("101 items", {"itemCount": 101, "items": HUNDRED_ITEMS + [file_item(100)]}, INVALID),
        spec("0 items", {"items": []}, INVALID),
        spec("items count not min(itemCount, 100)", {"itemCount": 5}, INVALID),
        spec("itemIndex out of position", {"items.1.itemIndex": 5}, INVALID),
        spec("displayName a/b", {"items.0.displayName": "a/b"}, INVALID),
        spec("displayName ..", {"items.0.displayName": ".."}, INVALID),
        spec("empty displayName", {"items.0.displayName": ""}, INVALID),
        spec("displayName of 256 bytes", {"items.0.displayName": "n" * 256}, INVALID),
        spec("displayName of 255 bytes", {"items.0.displayName": "n" * 255}),
        spec("empty title", {"title": ""}, INVALID),
        spec("title of 257 bytes", {"title": "t" * 257}, INVALID),
        spec("old clipboardImage field without clipboardContentKind", {"clipboardContentKind": MISSING, "clipboardImage": True}, INVALID),
        spec("sentAtEpochMilliseconds missing", {"sentAtEpochMilliseconds": MISSING}, INVALID),
    ]),
]

TRANSFER_DECISION = [
    ("transferDecision", [
        spec("accepted with 1 stream", context=RECEIVER_CONTEXT),
        spec("accepted with trustSender and 4 streams", {"trustSender": True, "maximumParallelStreams": 4}, context=RECEIVER_CONTEXT),
        spec("declined", {"decision": "declined"}, context=RECEIVER_CONTEXT),
        spec("busy", {"decision": "busy"}, context=RECEIVER_CONTEXT),
        spec("insufficientStorage with both byte fields", {"decision": "insufficientStorage", "requiredBytes": 1000, "availableBytes": 10}, context=RECEIVER_CONTEXT),
        spec("insufficientStorage with both byte fields at 2^53 - 1", {"decision": "insufficientStorage", "requiredBytes": SAFE_MAXIMUM, "availableBytes": SAFE_MAXIMUM}, context=RECEIVER_CONTEXT),
        spec("insufficientStorage without availableBytes", {"decision": "insufficientStorage", "requiredBytes": 1000}, INVALID, context=RECEIVER_CONTEXT),
        spec("accepted with requiredBytes", {"requiredBytes": 1000}, INVALID, context=RECEIVER_CONTEXT),
        spec("declined with trustSender true", {"decision": "declined", "trustSender": True}, INVALID, context=RECEIVER_CONTEXT),
        spec("maximumParallelStreams 5", {"maximumParallelStreams": 5}, INVALID, context=RECEIVER_CONTEXT),
        spec("more streams than the receiver's deviceHello", {"maximumParallelStreams": 3}, INVALID, context=SMALL_RECEIVER_CONTEXT),
        spec("as many streams as the receiver's deviceHello", {"maximumParallelStreams": 2}, context=SMALL_RECEIVER_CONTEXT),
    ]),
]

MANIFEST_BATCH = [
    ("manifestBatch", [
        spec("one file"),
        spec("directory and file", {"entries": [manifest_entry(0, 0, "dir", "directory", 0), manifest_entry(1, 0, "dir/a.txt")]}),
        spec("empty last batch", {"entries": []}),
        spec("500 entries", {"entries": file_entries(500), "manifestComplete": False}),
        spec("a relativePath with .., a valid message", {"entries.0.relativePath": "a/../../etc/passwd"}),
        spec("two files of 2^53 - 1 bytes, a valid message", {"entries": [manifest_entry(0, 0, "a", "file", SAFE_MAXIMUM), manifest_entry(1, 0, "b", "file", SAFE_MAXIMUM)]}),
        spec("empty batch that is not last", {"entries": [], "manifestComplete": False}, INVALID),
        spec("501 entries", {"entries": file_entries(501), "manifestComplete": False}, INVALID),
        spec("non-consecutive indexes", {"entries": [manifest_entry(0), manifest_entry(2)]}, INVALID),
        spec("sizeBytes -1", {"entries.0.sizeBytes": Raw("-1")}, INVALID),
        spec("sizeBytes 2^53", {"entries.0.sizeBytes": Raw("9007199254740992")}, INVALID),
        spec("unknown entryKind", {"entries.0.entryKind": "symlink"}, INVALID),
        spec("directory with sizeBytes 1", {"entries": [manifest_entry(0, 0, "dir", "directory", 1)]}, INVALID),
        spec("itemIndex at itemCount", {"entries.0.itemIndex": 2}, INVALID, context={"offerItemCount": 2}),
        spec("itemIndex below itemCount", {"entries.0.itemIndex": 1}, context={"offerItemCount": 2}),
        spec("entryIndex 10,000,000", {"entries.0.entryIndex": 10000000}, INVALID),
        spec("a gap between the second and third of four entries", {"entries": indexed_entries(0, 1, 3, 4)}, INVALID),
        spec("itemIndex far above itemCount in the second of three entries", {"entries": [manifest_entry(0), manifest_entry(1, 7), manifest_entry(2)]}, INVALID, context={"offerItemCount": 2}),
        spec("a directory with sizeBytes 1 between two files", {"entries": [manifest_entry(0), manifest_entry(1, 0, "dir", "directory", 1), manifest_entry(2)]}, INVALID),
    ]),
]

CHUNK_ACKNOWLEDGEMENT = [
    ("chunkAcknowledgementBatch", [
        spec("one range"),
        spec("two elements for one entry", {"acknowledgements": [chunk_range_entry(0, [[0, 0]]), chunk_range_entry(0, [[5, 5]])]}),
        spec("32 entries with 32 ranges each", {"acknowledgements": [chunk_range_entry(position, [[2 * step, 2 * step] for step in range(32)]) for position in range(32)]}),
        spec("one entry with 32 ranges", {"acknowledgements": [chunk_range_entry(0, [[2 * step, 2 * step] for step in range(32)])]}),
        spec("one entry with 33 ranges", {"acknowledgements": [chunk_range_entry(0, [[2 * step, 2 * step] for step in range(33)])]}, INVALID),
        spec("range [512, 600]", {"acknowledgements": [chunk_range_entry(0, [[512, 600]])]}),
        spec("empty acknowledgements", {"acknowledgements": []}, INVALID),
        spec("empty chunkIndexRanges", {"acknowledgements": [chunk_range_entry(0, [])]}, INVALID),
        spec("range of three numbers", {"acknowledgements": [chunk_range_entry(0, [[0, 1, 2]])]}, INVALID),
        spec("first above last", {"acknowledgements": [chunk_range_entry(0, [[5, 2]])]}, INVALID),
        spec("overlapping ranges", {"acknowledgements": [chunk_range_entry(0, [[0, 5], [3, 8]])]}, INVALID),
        spec("touching ranges", {"acknowledgements": [chunk_range_entry(0, [[0, 1], [2, 3]])]}, INVALID),
        spec("ranges out of order", {"acknowledgements": [chunk_range_entry(0, [[4, 5], [0, 1]])]}, INVALID),
        spec("33 entries", {"acknowledgements": [chunk_range_entry(position, [[0, 0]]) for position in range(33)]}, INVALID),
        spec("chunkIndex 2^30", {"acknowledgements": [chunk_range_entry(0, [[MAXIMUM_CHUNK_COUNT, MAXIMUM_CHUNK_COUNT]])]}, INVALID),
        spec("chunkIndex 2^30 - 1", {"acknowledgements": [chunk_range_entry(0, [[MAXIMUM_CHUNK_COUNT - 1, MAXIMUM_CHUNK_COUNT - 1]])]}),
        spec("touching ranges in the middle of the second of three entries", {"acknowledgements": between_two_entries([[0, 0], [2, 3], [4, 5], [8, 8]])}, INVALID),
    ]),
]

CHUNK_REJECTION = [
    ("chunkRejection", [
        spec("digestMismatch"),
        spec("writeFailed", {"reason": "writeFailed"}),
        spec("unknown reason", {"reason": "diskOnFire"}, INVALID),
        spec("chunkIndex 2^30", {"chunkIndex": MAXIMUM_CHUNK_COUNT}, INVALID),
        spec("chunkIndex 2^30 - 1", {"chunkIndex": MAXIMUM_CHUNK_COUNT - 1}),
    ]),
]

ENTRY_END = [
    ("entryEndBatch", [
        spec("zero-byte file with chunkCount 1", {"entries": [ZERO_BYTE_ENTRY]}),
        spec("two elements for one entry", {"entries": [entry_end(0, 0, 1), entry_end(0, 1, 1)]}),
        spec("64 entries", {"entries": [entry_end(position, 0, 1) for position in range(64)]}),
        spec("exactly one chunk of 8 MiB", {"entries": [entry_end(0, CHUNK, 1)]}),
        spec("8 MiB plus 1 byte in two chunks", {"entries": [entry_end(0, CHUNK + 1, 2)]}),
        spec("chunkCount 0", {"entries": [entry_end(0, 0, 0)]}, INVALID),
        spec("chunkCount not matching sizeBytes", {"entries": [entry_end(0, 100, 2)]}, INVALID),
        spec("8 MiB plus 1 byte in one chunk", {"entries": [entry_end(0, CHUNK + 1, 1)]}, INVALID),
        spec("uppercase digest", {"entries.0.entryDigest": "A" * 64}, INVALID),
        spec("65 entries", {"entries": [entry_end(position, 0, 1) for position in range(65)]}, INVALID),
    ]),
]

ENTRY_COMPLETION = [
    ("entryCompletionBatch", [
        spec("verified"),
        spec("verified with savedRelativePath", {"entries": [{"entryIndex": 0, "outcome": "verified", "savedRelativePath": "photo (1).jpg"}]}),
        spec("a savedRelativePath of ' ../a ', which is only shown, kept as sent", {"entries": [{"entryIndex": 0, "outcome": "verified", "savedRelativePath": " ../a "}]}),
        spec("two elements for one entry", {"entries": [{"entryIndex": 0, "outcome": "verified"}, {"entryIndex": 0, "outcome": "failed", "errorCode": "sourceDeleted"}]}),
        *[
            spec(f"failed with {code}", {"entries": [{"entryIndex": 0, "outcome": "failed", "errorCode": code}]})
            for code in ("fileTooLargeForDestination", "pathRejected", "digestMismatch", "entryDigestMismatch", "sourceChanged", "sourceDeleted", "sourceUnreadable", "permissionDenied", "internalError")
        ],
        spec("failed without errorCode", {"entries": [{"entryIndex": 0, "outcome": "failed"}]}, INVALID),
        spec("verified with errorCode", {"entries": [{"entryIndex": 0, "outcome": "verified", "errorCode": "internalError"}]}, INVALID),
        spec("failed with savedRelativePath", {"entries": [{"entryIndex": 0, "outcome": "failed", "errorCode": "internalError", "savedRelativePath": "x"}]}, INVALID),
        spec("entry code untrustedPeer", {"entries": [{"entryIndex": 0, "outcome": "failed", "errorCode": "untrustedPeer"}]}, INVALID),
        spec("64 entries", {"entries": [{"entryIndex": position, "outcome": "verified"} for position in range(64)]}),
        spec("65 entries", {"entries": [{"entryIndex": position, "outcome": "verified"} for position in range(65)]}, INVALID),
        spec("failed without errorCode between two verified entries", {"entries": [{"entryIndex": 0, "outcome": "verified"}, {"entryIndex": 1, "outcome": "failed"}, {"entryIndex": 2, "outcome": "verified"}]}, INVALID),
    ]),
]

ENTRY_RESTART = [
    ("entryRestart", [
        spec("sourceChanged count 1"),
        spec("entryDigestMismatch count 3", {"reason": "entryDigestMismatch", "restartCount": 3}),
        spec("sizeBytes 0", {"sizeBytes": 0}),
        spec("sizeBytes 2^53 - 1", {"sizeBytes": SAFE_MAXIMUM}),
        spec("count 0", {"restartCount": 0}, INVALID),
        spec("count 4", {"restartCount": 4}, INVALID),
        spec("reason partialDataLost", {"reason": "partialDataLost"}, INVALID),
        spec("missing sizeBytes", {"sizeBytes": MISSING}, INVALID),
    ]),
]

ENTRY_RESTART_REQUEST = [
    ("entryRestartRequest", [
        spec("count 0"),
        spec("count 3", {"restartCount": 3}),
        spec("missing restartCount", {"restartCount": MISSING}, INVALID),
        spec("count 4", {"restartCount": 4}, INVALID),
        spec("reason userRequested", {"reason": "userRequested"}, INVALID),
    ]),
]

ENTRY_UNAVAILABLE = [
    ("entryUnavailable", [
        *[spec(f"reason {reason}", {"reason": reason}) for reason in ("sourceDeleted", "sourceUnreadable", "sourceChanged")],
        spec("unknown reason", {"reason": "sourceOnFire"}, INVALID),
        spec("missing entryIndex", {"entryIndex": MISSING}, INVALID),
    ]),
]

TRANSFER_PAUSE = [
    ("transferPause", [
        *[spec(f"reason {reason}", {"reason": reason}) for reason in ("userRequested", "insufficientStorage", "storageUnavailable")],
        spec("unknown reason", {"reason": "bored"}, INVALID),
    ]),
]

TRANSFER_CONTINUE = [
    ("transferContinue", [
        spec("valid"),
        spec("uppercase transferIdentifier", {"transferIdentifier": "6F1C2A9E-5B7D-4E8F-9A0B-1C2D3E4F5A6B"}, INVALID),
        spec("missing transferIdentifier", {"transferIdentifier": MISSING}, INVALID),
    ]),
]

TRANSFER_RESUME_REQUEST = [
    ("transferResumeRequest", [
        spec("valid"),
        spec("UUID version 1", {"transferIdentifier": uuid_with(2, "1e8f")}, INVALID),
    ]),
]

RESUME_STATE = [
    ("resumeState", [
        spec("single page"),
        spec("page 1 of 3", {"resumeStateComplete": False, "manifestEntryCount": 3000, "completedEntryIndexRanges": [[0, 9]], "partialEntries": [partial_entry(10, 0, [(0, 2)])]}),
        spec("page 2 of 3", {"resumeStateComplete": False, "manifestEntryCount": 3000, "completedEntryIndexRanges": [], "partialEntries": [partial_entry(11, 1, [(0, 600)])]}),
        spec("page 3 of 3, the only page with resumeStateComplete", {"manifestEntryCount": 3000, "completedEntryIndexRanges": [], "partialEntries": [partial_entry(12, 0, [(512, 513)])]}),
        spec("partial entry with restart count and no ranges", {"partialEntries": [partial_entry(2, 2, [])]}),
        spec("unpublished entry with all chunks verified", {"partialEntries": [partial_entry(2, 0, [(0, 7)])]}),
        spec("missing resumeStateComplete", {"resumeStateComplete": MISSING}, INVALID),
        spec("missing manifestEntryCount", {"manifestEntryCount": MISSING}, INVALID),
        spec("overlapping entry ranges", {"manifestEntryCount": 10, "completedEntryIndexRanges": [[0, 5], [3, 8]], "partialEntries": []}, INVALID),
        spec("touching entry ranges", {"completedEntryIndexRanges": [[0, 1], [2, 3]], "partialEntries": []}, INVALID),
        spec("a completed range and a failed range that overlap", {"completedEntryIndexRanges": [[0, 3]], "failedEntryIndexRanges": [[3, 4]], "partialEntries": []}, INVALID),
        spec("a partial entry inside a completed range", {"partialEntries": [partial_entry(1, 0, [(0, 1)])]}, INVALID),
        spec("overlapping chunk ranges of a partial entry", {"partialEntries": [partial_entry(2, 0, [(0, 5), (3, 8)])]}, INVALID),
        spec("restart count 4", {"partialEntries": [partial_entry(2, 4, [(0, 1)])]}, INVALID),
        spec("a partial entry at manifestEntryCount with a restart count only", {"partialEntries": [partial_entry(5, 1, [])]}),
        spec("a completed range that ends at manifestEntryCount - 1", {"completedEntryIndexRanges": [[4, 4]]}),
        spec("a failed range that ends at manifestEntryCount - 1", {"failedEntryIndexRanges": [[4, 4]]}),
        spec("chunk index 2^30 - 1", {"partialEntries": [partial_entry(2, 0, [(MAXIMUM_CHUNK_COUNT - 1, MAXIMUM_CHUNK_COUNT - 1)])]}),
        spec("a repeated partial entry", {"partialEntries": [partial_entry(2, 0, [(0, 1)]), partial_entry(2, 0, [(3, 3)])]}, INVALID),
        spec("descending partial entries", {"partialEntries": [partial_entry(3, 0, [(0, 1)]), partial_entry(2, 0, [(0, 1)])]}, INVALID),
        spec("a completed range at manifestEntryCount", {"completedEntryIndexRanges": [[5, 5]]}, INVALID),
        spec("a failed range at manifestEntryCount", {"failedEntryIndexRanges": [[5, 5]]}, INVALID),
        spec("a partial entry at manifestEntryCount with a chunk range", {"partialEntries": [partial_entry(5, 1, [(0, 1)])]}, INVALID),
        spec("chunk index 2^30", {"partialEntries": [partial_entry(2, 0, [(MAXIMUM_CHUNK_COUNT, MAXIMUM_CHUNK_COUNT)])]}, INVALID),
        spec("a partial entry inside a failed range", {"failedEntryIndexRanges": [[3, 4]], "partialEntries": [partial_entry(3, 0, [(0, 1)])]}, INVALID),
        spec("three partial entries, the third below the second", {"partialEntries": [partial_entry(2, 0, [(0, 1)]), partial_entry(4, 0, [(0, 1)]), partial_entry(3, 0, [(0, 1)])]}, INVALID),
        spec("a second partial entry at manifestEntryCount with a chunk range", {"partialEntries": [partial_entry(2, 0, [(0, 1)]), partial_entry(5, 1, [(0, 1)])]}, INVALID),
        spec("a second completed range that ends at manifestEntryCount", {"completedEntryIndexRanges": [[0, 0], [2, 5]], "partialEntries": []}, INVALID),
        spec("a second failed range that ends at manifestEntryCount", {"completedEntryIndexRanges": [], "failedEntryIndexRanges": [[0, 0], [2, 5]], "partialEntries": []}, INVALID),
        spec("the first of two partial entries inside a completed range", {"completedEntryIndexRanges": [[2, 3]], "partialEntries": [partial_entry(3), partial_entry(4)]}, INVALID),
        spec("partial entries that fall and rise again", {"completedEntryIndexRanges": [], "partialEntries": [partial_entry(3), partial_entry(1), partial_entry(4)]}, INVALID),
        spec("a partial entry at manifestEntryCount with a chunk range before one without", {"partialEntries": [partial_entry(5, 0, [(0, 0)]), partial_entry(6)]}, INVALID),
        spec("a partial entry far above manifestEntryCount with a chunk range", {"partialEntries": [partial_entry(7, 0, [(0, 0)])]}, INVALID),
        spec("chunk index 2^30 in the second chunk range", {"partialEntries": [partial_entry(2, 0, [(0, 0), (2, MAXIMUM_CHUNK_COUNT)])]}, INVALID),
        spec("first above last in the second of three failed ranges", {"manifestEntryCount": 10, "completedEntryIndexRanges": [], "failedEntryIndexRanges": [[0, 0], [3, 2], [5, 5]], "partialEntries": []}, INVALID),
        spec("touching failed ranges in the middle of four", {"manifestEntryCount": 10, "completedEntryIndexRanges": [], "failedEntryIndexRanges": [[0, 0], [2, 3], [4, 5], [8, 8]], "partialEntries": []}, INVALID),
        spec("the middle completed range and the middle failed range overlap", {"manifestEntryCount": 10, "completedEntryIndexRanges": [[0, 0], [4, 4], [8, 8]], "failedEntryIndexRanges": [[2, 2], [4, 4], [6, 6]], "partialEntries": []}, INVALID),
        spec("the second of three partial entries inside the second of three completed ranges", {"completedEntryIndexRanges": [[0, 0], [2, 2], [4, 4]], "partialEntries": [partial_entry(1), partial_entry(2), partial_entry(3)]}, INVALID),
        spec("touching chunk ranges in the middle of the second of three partial entries", {"completedEntryIndexRanges": [], "partialEntries": [partial_entry(1), partial_entry(2, 0, [(0, 0), (2, 3), (4, 5), (8, 8)]), partial_entry(3)]}, INVALID),
        spec("chunk index 2^32 - 1 in the second of three partial entries", {"completedEntryIndexRanges": [], "partialEntries": [partial_entry(1), partial_entry(2, 0, [(0, 0), (2, 4294967295)]), partial_entry(3)]}, INVALID),
        spec("a second completed range that ends far above manifestEntryCount", {"completedEntryIndexRanges": [[0, 0], [2, 7]], "partialEntries": []}, INVALID),
    ]),
]

TRANSFER_CANCEL = [
    ("transferCancel", [
        *[spec(f"reason {reason}", {"reason": reason}) for reason in ("userRequested", "superseded", "limitExceeded", "clipboardItemUnavailable", "clipboardSyncDisabled")],
        spec("free-text reason", {"reason": "I changed my mind"}, INVALID),
        spec("missing reason", {"reason": MISSING}, INVALID),
    ]),
]

TRANSFER_COMPLETED = [
    ("transferCompleted", [
        spec("valid"),
        spec("zero verified entries", {"verifiedEntryCount": 0, "failedEntryCount": 2, "receivedBytes": 0}),
        spec("verifiedEntryCount 2.5", {"verifiedEntryCount": Raw("2.5")}, INVALID),
        spec("missing receivedBytes", {"receivedBytes": MISSING}, INVALID),
    ]),
]

TRANSFER_FILES = {
    "transferOffer": TRANSFER_OFFER,
    "transferDecision": TRANSFER_DECISION,
    "manifestBatch": MANIFEST_BATCH,
    "chunkAcknowledgementBatch": CHUNK_ACKNOWLEDGEMENT,
    "chunkRejection": CHUNK_REJECTION,
    "entryEndBatch": ENTRY_END,
    "entryCompletionBatch": ENTRY_COMPLETION,
    "entryRestart": ENTRY_RESTART,
    "entryRestartRequest": ENTRY_RESTART_REQUEST,
    "entryUnavailable": ENTRY_UNAVAILABLE,
    "transferPause": TRANSFER_PAUSE,
    "transferContinue": TRANSFER_CONTINUE,
    "transferResumeRequest": TRANSFER_RESUME_REQUEST,
    "resumeState": RESUME_STATE,
    "transferCancel": TRANSFER_CANCEL,
    "transferCompleted": TRANSFER_COMPLETED,
}
