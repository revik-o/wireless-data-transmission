from message_bases import DIGEST, TRANSFER_IDENTIFIER, chunk_range_entry, manifest_entry, variant

OFFER = variant("transferOffer")
FIRST_ENTRY = manifest_entry(0, 0, "a.jpg", "file", 2048)
SECOND_ENTRY = manifest_entry(1, 1, "b.jpg", "file", 4096)
OTHER_DIGEST = "0" * 63 + "1"
THIRD_DIGEST = "0" * 63 + "2"


def listed_entry(entry):
    return {**entry, "sourceReference": f"source-{entry['entryIndex']}"}


def decision(decision_name="accepted", streams=2, trust_sender=False, **changes):
    return variant("transferDecision", {"decision": decision_name, "maximumParallelStreams": streams, "trustSender": trust_sender, **changes})


def insufficient_storage_decision(required_bytes, available_bytes, maximum_parallel_streams=1):
    return variant("transferDecision", {"decision": "insufficientStorage", "maximumParallelStreams": maximum_parallel_streams, "requiredBytes": required_bytes, "availableBytes": available_bytes})


def manifest_batch(entries, complete=True):
    return variant("manifestBatch", {"entries": list(entries), "manifestComplete": complete})


def acknowledgement(*entry_ranges):
    return variant("chunkAcknowledgementBatch", {"acknowledgements": [chunk_range_entry(entry_index, [list(pair) for pair in ranges]) for entry_index, ranges in entry_ranges]})


def completion(*outcomes):
    return variant("entryCompletionBatch", {"entries": [{"entryIndex": index, "outcome": "verified"} if outcome == "verified" else {"entryIndex": index, "outcome": "failed", "errorCode": outcome} for index, outcome in outcomes]})


def entry_ends(*entries):
    return variant("entryEndBatch", {"entries": [{"entryIndex": index, "sizeBytes": size, "chunkCount": 1, "entryDigest": DIGEST} for index, size in entries]})


def simple(type_name, **changes):
    return variant(type_name, changes)


def error_message(code, with_identifier=True):
    return {"type": "error", "code": code, **({"transferIdentifier": TRANSFER_IDENTIFIER} if with_identifier else {})}


def cancel(reason="userRequested"):
    return variant("transferCancel", {"reason": reason})


def pause(reason="userRequested"):
    return variant("transferPause", {"reason": reason})


def resume_page(complete=True, completed=(), failed=(), partial=(), count=2):
    return variant("resumeState", {"manifestEntryCount": count, "completedEntryIndexRanges": [list(pair) for pair in completed], "failedEntryIndexRanges": [list(pair) for pair in failed], "partialEntries": list(partial), "resumeStateComplete": complete})


def completed_message(verified=2, failed=0, received_bytes=6144):
    return variant("transferCompleted", {"verifiedEntryCount": verified, "failedEntryCount": failed, "receivedBytes": received_bytes})
