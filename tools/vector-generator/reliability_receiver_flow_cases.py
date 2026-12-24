from message_bases import DIGEST
from reliability_builder import CONTROL, ended, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, acknowledgement, completed_message, entry_ends, manifest_batch, pause, simple
from reliability_receiver_cases import RESERVE_BYTES, accept_automatically, committed, receive_manifest, receiver_builder, verified_chunk

PUBLISHED_PATHS = {0: "a.jpg", 1: "b.jpg"}


def chunk_record(entry_index):
    return {"entryIndex": entry_index, "chunkIndex": 0, "chunkDigest": DIGEST}


def settle(builder, commit_output, state, extra=()):
    return committed(builder, commit_output["commitIdentifier"], state, extra)


def acknowledge_chunks(builder, lengths_by_entry, stream_index=0, session=CONTROL):
    timer = f"acknowledgementBatch{stream_index}"
    entries = sorted(lengths_by_entry)
    builder.step("timerFired", "receiving", [builder.flush(*entries)], timerName=timer)
    commit_output = builder.commit(record("chunksVerified", chunks=[chunk_record(entry_index) for entry_index in entries]))
    builder.step("filesFlushed", "receiving", [commit_output], flushIdentifier=builder.flushes, result="flushed")
    ack = acknowledgement(*[(entry_index, [(0, 0)]) for entry_index in entries])
    acknowledged = [send(ack, session)] + [trace("chunkAcknowledged", entryIndex=entry_index, chunkIndex=0, streamIndex=stream_index, byteCount=lengths_by_entry[entry_index]) for entry_index in entries]
    builder.step("journalCommitted", "receiving", [trace("journalCommitted", chunkCount=len(entries)), *acknowledged], commitIdentifier=commit_output["commitIdentifier"], result="committed")
    return builder


def publish_entry(builder, entry_index, size_bytes, wait_for_completion=True):
    builder.message(entry_ends((entry_index, size_bytes)), "receiving", [
        builder.commit(record("entryEndRecorded", entryIndex=entry_index, sizeBytes=size_bytes, chunkCount=1, entryDigest=DIGEST)), trace("entryEnded", entryIndex=entry_index), plain("computeEntryDigest", entryIndex=entry_index)])
    committed(builder, builder.commits, "receiving")
    builder.step("entryDigestComputed", "receiving", [plain("publishEntry", entryIndex=entry_index)], entryIndex=entry_index, entryDigest=DIGEST, via="equal")
    commit_output = builder.commit(record("entryOutcomeRecorded", entryIndex=entry_index, outcome="verified", savedRelativePath=PUBLISHED_PATHS[entry_index]))
    builder.step("entryPublished", "receiving", [commit_output, trace("entryCompleted", entryIndex=entry_index)], entryIndex=entry_index, savedRelativePath=PUBLISHED_PATHS[entry_index], via="with a path")
    return commit_output


def ready_with_two_entries(identifier, title, **configuration):
    builder = receiver_builder(identifier, title, **configuration)
    accept_automatically(builder)
    return receive_manifest(builder)


def happy_path():
    builder = ready_with_two_entries("receiver-happy-path", "A new transfer of two files from the offer to transferCompleted: chunks, durability order, entry digests, publishing, completion batch")
    verified_chunk(builder, 0)
    verified_chunk(builder, 1, first_in_batch=False, length=4096)
    acknowledge_chunks(builder, {0: 2048, 1: 4096})
    first = publish_entry(builder, 0, 2048)
    settle(builder, first, "receiving", [start_timer("entryBatch", 250)])
    second = publish_entry(builder, 1, 4096)
    settle(builder, second, "receiving")
    final = builder.commit(record("transferEnded", outcome="completed", decision="accepted"))
    builder.step("timerFired", "ending", [send(simple("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "verified"}, {"entryIndex": 1, "outcome": "verified"}])), final], timerName="entryBatch")
    settle(builder, final, "completed", [send(completed_message()), trace("transferCompleted", verifiedEntryCount=2, failedEntryCount=0), ended("completed")])
    return [builder]


def digest_failures():
    builder = ready_with_two_entries("receiver-digest-failures-fail-the-entry", "Two digest failures are answered with chunkRejection, the third fails the entry with digestMismatch")
    verified_chunk(builder, 1, first_in_batch=True, length=4096)
    for count in (1, 2):
        builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
        builder.step("chunkFailed", "receiving", [send(simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="digestMismatch")), trace("chunkRejected", entryIndex=0, chunkIndex=0, streamIndex=0, reason="digestMismatch")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="digestMismatch", via="digestMismatch, count 1")
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    failure = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="digestMismatch"))
    builder.step("chunkFailed", "receiving", [plain("deletePartFiles", entryIndexes=[0]), failure, trace("entryFailed", entryIndex=0, errorCode="digestMismatch")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="digestMismatch", via="count 3")
    settle(builder, failure, "receiving", [start_timer("entryBatch", 250)])
    return [builder]


def digest_failure_starts_the_batch():
    builder = ready_with_two_entries("receiver-third-digest-failure-starts-the-batch-timer", "The chunk of the third digest failure joins its stream's batch like a verified chunk: an empty batch starts the 250 ms timer")
    for count in (1, 2):
        builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
        builder.step("chunkFailed", "receiving", [send(simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="digestMismatch")), trace("chunkRejected", entryIndex=0, chunkIndex=0, streamIndex=0, reason="digestMismatch")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="digestMismatch", via="digestMismatch, count 1")
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    failure = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="digestMismatch"))
    builder.step("chunkFailed", "receiving", [plain("deletePartFiles", entryIndexes=[0]), failure, trace("entryFailed", entryIndex=0, errorCode="digestMismatch"), start_timer("acknowledgementBatch0", 250)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="digestMismatch", via="count 3")
    return [builder]


def write_failures():
    builder = ready_with_two_entries("receiver-write-failures-pause-and-clear", "Two write failures are rejected, the third pauses with storageUnavailable, and a lifted pause clears the count")
    def reject(count_label):
        builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
        builder.step("chunkFailed", "receiving", [send(simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="writeFailed")), trace("chunkRejected", entryIndex=0, chunkIndex=0, streamIndex=0, reason="writeFailed")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="writeFailed", via=count_label)
    reject("writeFailed, count 1")
    reject("writeFailed, count 1")
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    builder.step("chunkFailed", "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["storageUnavailable"])), send(pause("storageUnavailable")), trace("transferPaused", pausedBy="receiver", reason="storageUnavailable")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="writeFailed", via="count 3")
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[])], available=True, via="true")
    builder.step("partialEntriesChecked", "receiving", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")], lostEntryIndexes=[], via="no entry")
    reject("writeFailed, count 1")
    return [builder]


def disk_full():
    builder = ready_with_two_entries("receiver-disk-full-pause-checks-and-continue", "A full disk pauses with insufficientStorage, discards chunk data, checks free space every 10 seconds and continues when the space covers the rest plus the reserve")
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    builder.step("chunkFailed", "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"])), send(pause("insufficientStorage")), trace("transferPaused", pausedBy="receiver", reason="insufficientStorage"), start_timer("freeSpaceCheck", 10000)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="insufficientStorage", via="insufficientStorage or")
    builder.step("chunkStarted", "paused", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0, disposition="discard")], sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0)
    builder.step("chunkVerified", "paused", [], sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0, chunkLength=4096, chunkDigest=DIGEST)
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    builder.step("freeSpaceChecked", "paused", [trace("storageChecked", availableBytes=1000), start_timer("freeSpaceCheck", 10000)], availableBytes=1000, bytesStillToAllocate=6144, via="otherwise")
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    available = 6144 + RESERVE_BYTES
    builder.step("freeSpaceChecked", "receiving", [trace("storageChecked", availableBytes=available), builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")], availableBytes=available, bytesStillToAllocate=6144, via="at least")
    return [builder]


def file_too_large():
    builder = receiver_builder("receiver-file-too-large-for-destination", "A file size limit at pre-allocation fails that entry with fileTooLargeForDestination and the other entry goes on")
    accept_automatically(builder)
    outputs = [builder.commit(record("manifestEntriesReceived", entries=[FIRST_ENTRY, SECOND_ENTRY], manifestComplete=True)), trace("manifestBatchReceived", entryIndex=0, batchEntryCount=2), plain("createEntry", entryIndex=0), plain("createEntry", entryIndex=1)]
    builder.message(manifest_batch((FIRST_ENTRY, SECOND_ENTRY)), "receiving", outputs, via="otherwise")
    committed(builder, builder.commits, "receiving")
    failure = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="fileTooLargeForDestination"))
    builder.step("entryCreated", "receiving", [plain("deletePartFiles", entryIndexes=[0]), failure, trace("entryFailed", entryIndex=0, errorCode="fileTooLargeForDestination")], entryIndex=0, result="fileTooLargeForDestination", via="pathRejected")
    builder.step("entryCreated", "receiving", [], entryIndex=1, result="created", via="a file")
    settle(builder, failure, "receiving", [start_timer("entryBatch", 250)])
    builder.step("timerFired", "receiving", [send(simple("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "failed", "errorCode": "fileTooLargeForDestination"}]))], timerName="entryBatch")
    return [builder]


def receiver_flow_builders():
    return [*happy_path(), *digest_failures(), *digest_failure_starts_the_batch(), *write_failures(), *disk_full(), *file_too_large()]
