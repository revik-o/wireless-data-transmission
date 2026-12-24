from message_bases import DIGEST
from reliability_builder import CONTROL, cancel_timer, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, entry_ends, manifest_batch, pause, resume_page, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, RESERVE_BYTES, accept_automatically, committed, receive_manifest, receiver_builder, verified_chunk
from reliability_receiver_flow_cases import acknowledge_chunks, ready_with_two_entries, settle
from reliability_receiver_lifecycle_cases import ACCEPTED, FIRST_RUN_UPTIME
from reliability_report_receiver_cases import CONTROL_TWO

REMAINING_BYTES = 6144


def pause_record(*reasons):
    return record("pauseChanged", pausedBy="receiver", reasons=list(reasons))


def paused_trace(reason):
    return trace("transferPaused", pausedBy="receiver", reason=reason)


def write_disposition(entry_index):
    return plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=entry_index, chunkIndex=0, disposition="write")


def started_chunk(builder, entry_index, state="receiving"):
    return builder.step("chunkStarted", state, [write_disposition(entry_index)], sessionIdentifier=CONTROL, entryIndex=entry_index, chunkIndex=0)


def lifted_pause(builder, state, free_bytes, repeated=()):
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    available = free_bytes + RESERVE_BYTES
    return builder.step("freeSpaceChecked", state, [
        trace("storageChecked", availableBytes=available), builder.commit(pause_record()), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver"), *[builder.commit(entry) for entry in repeated]],
        availableBytes=available, bytesStillToAllocate=free_bytes, via="at least")


def manifest_commit_that_fails_for_storage():
    builder = accept_automatically(receiver_builder("receiver-manifest-commit-that-fails-for-storage-stops-the-commits-behind-it", "The commit of a manifest batch fails for storage with a chunk of its entry in the open batch: the chunk commit behind it gets the same result, the manifest entries are committed again after the pause, and the chunk that arrives again is written"))
    receive_manifest(builder, [FIRST_ENTRY], complete=False)
    second = record("manifestEntriesReceived", entries=[SECOND_ENTRY], manifestComplete=True)
    builder.message(manifest_batch([SECOND_ENTRY]), "receiving", [builder.commit(second), trace("manifestBatchReceived", entryIndex=1, batchEntryCount=1), plain("createEntry", entryIndex=1)], via="otherwise")
    manifest_commit = builder.commits
    builder.step("entryCreated", "receiving", [], entryIndex=1, result="created", via="a file")
    verified_chunk(builder, 1, length=4096)
    builder.step("journalCommitted", "paused", [
        builder.commit(pause_record("insufficientStorage")), send(pause("insufficientStorage")), paused_trace("insufficientStorage"),
        cancel_timer("acknowledgementBatch0"), builder.flush(1), start_timer("freeSpaceCheck", 10000)],
        commitIdentifier=manifest_commit, result="insufficientStorage", via="any other commit")
    committed(builder, builder.commits, "paused")
    chunks = builder.commit(record("chunksVerified", chunks=[{"entryIndex": 1, "chunkIndex": 0, "chunkDigest": DIGEST}]))
    builder.step("filesFlushed", "paused", [chunks], flushIdentifier=builder.flushes, result="flushed")
    builder.step("journalCommitted", "paused", [], commitIdentifier=chunks["commitIdentifier"], result="insufficientStorage", via="a batch")
    lifted_pause(builder, "receiving", REMAINING_BYTES, [second])
    repeated = builder.commits
    started_chunk(builder, 1)
    committed(builder, repeated - 1, "receiving")
    committed(builder, repeated, "receiving")
    return [builder]


def start_after_a_stop_during_the_pause():
    records = [record("offerReceived", offer=OFFER_WITHOUT_TOTAL), record("decisionSent", decision=ACCEPTED), record("manifestEntriesReceived", entries=[FIRST_ENTRY], manifestComplete=False), pause_record("insufficientStorage")]
    builder = receiver_builder("receiver-start-during-a-storage-pause-runs-the-free-space-check", "The receiver starts from records without the entry whose commit failed and with the storage pause: the free space check runs, the report has the lower count and nothing about that entry, and the pause lifts without a repeated commit")
    builder.step("started", "waitingForSender", [start_timer("retention", 900000, "uptime"), start_timer("retentionPersist", 60000, "uptime"), start_timer("freeSpaceCheck", 10000)], records=records, uptimeMilliseconds=FIRST_RUN_UPTIME, via="otherwise")
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 1000)
    committed(builder, 1, "waitingForSender")
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    builder.step("partialEntriesChecked", "paused", [send(pause("insufficientStorage")), send(resume_page(count=1)), trace("transferResumed")], lostEntryIndexes=[], via="a pause of either side")
    lifted_pause(builder, "receiving", 2048)
    committed(builder, builder.commits, "receiving")
    return [builder]


def entry_end(builder, entry_index, size_bytes):
    builder.message(entry_ends((entry_index, size_bytes)), "receiving", [
        builder.commit(record("entryEndRecorded", entryIndex=entry_index, sizeBytes=size_bytes, chunkCount=1, entryDigest=DIGEST)), trace("entryEnded", entryIndex=entry_index), plain("computeEntryDigest", entryIndex=entry_index)])
    committed(builder, builder.commits, "receiving")
    builder.step("entryDigestComputed", "receiving", [plain("publishEntry", entryIndex=entry_index)], entryIndex=entry_index, entryDigest=DIGEST, via="equal")


def publishing_the_first_entry(identifier, title):
    builder = ready_with_two_entries(identifier, title)
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    entry_end(builder, 0, 2048)
    return builder


def verified_outcome(builder):
    return builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="verified", savedRelativePath="a.jpg"))


def published_during_the_check_of_a_resume():
    builder = publishing_the_first_entry("receiver-entry-published-while-a-resume-check-runs-is-not-lost", "The entry is published while the check of a resume runs and the check reports it lost: it has its outcome, so nothing is deleted or forgotten, and with the outcome commit open the report lists it as partial")
    builder.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), start_timer("retention", 900000, "uptime"), start_timer("retentionPersist", 60000, "uptime")], sessionIdentifier=CONTROL, reason="peerClosed")
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1))], sessionIdentifier=CONTROL_TWO, streamIndex=0)
    consumed = builder.commits
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[0])], session=CONTROL_TWO)
    outcome = verified_outcome(builder)
    builder.step("entryPublished", "resuming", [outcome, trace("entryCompleted", entryIndex=0)], entryIndex=0, savedRelativePath="a.jpg", via="with a path")
    page = resume_page(True, partial=[{"entryIndex": 0, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}])
    builder.step("partialEntriesChecked", "receiving", [send(page, CONTROL_TWO), trace("transferResumed")], lostEntryIndexes=[0], via="no pause")
    committed(builder, consumed, "receiving")
    settle(builder, outcome, "receiving", [start_timer("entryBatch", 250)])
    return [builder]


def published_during_the_check_after_the_storage_returned():
    builder = publishing_the_first_entry("receiver-entry-published-while-the-storage-check-runs-is-not-lost", "The storage returns, the entry is published while its check runs and the check reports it lost: it has its outcome, so no entry counts as lost and the pause lifts")
    builder.step("storageStateChanged", "paused", [builder.commit(pause_record("storageUnavailable")), send(pause("storageUnavailable")), paused_trace("storageUnavailable")], available=False, via="false")
    committed(builder, builder.commits, "paused")
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[0])], available=True, via="true")
    outcome = verified_outcome(builder)
    builder.step("entryPublished", "paused", [outcome, trace("entryCompleted", entryIndex=0)], entryIndex=0, savedRelativePath="a.jpg", via="with a path")
    builder.step("partialEntriesChecked", "receiving", [builder.commit(pause_record()), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")], lostEntryIndexes=[0], via="no entry")
    lift = builder.commits
    settle(builder, outcome, "receiving", [start_timer("entryBatch", 250)])
    committed(builder, lift, "receiving")
    return [builder]


def commit_order_builders():
    return [*manifest_commit_that_fails_for_storage(), *start_after_a_stop_during_the_pause(), *published_during_the_check_of_a_resume(), *published_during_the_check_after_the_storage_returned()]
