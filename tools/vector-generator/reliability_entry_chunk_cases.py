from message_bases import DIGEST, manifest_entry
from reliability_builder import CONTROL, ended, plain, record, send, start_timer, trace
from reliability_entry_receiver_cases import DATA_ONE, FIRST_ENTRY, SECOND_ENTRY, SOURCE_DELETED, chunk_started, chunk_verified, committed, disposition, entry_created, failure_outputs, full_storage_pause, manifest_received, new_control_session, publication, publishing, received_batch, resume_requested, reported, digest_computed, publish_entry, acknowledged_batch, storage_lifted, unavailable, unavailable_trace, verified_partial
from reliability_messages import acknowledgement, cancel, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, verified_chunk
from reliability_receiver_flow_cases import acknowledge_chunks, chunk_record
from reliability_receiver_lifecycle_cases import SECOND_CONTROL, restarted_receiver, stored_records

CHUNK_BYTES = 8388608
TWO_CHUNK_ENTRY = manifest_entry(0, 0, "a.jpg", "file", CHUNK_BYTES + 2048)
SMALL_ENTRIES = [manifest_entry(index, index, f"small-{index}.bin", "file", 2048) for index in range(6)]
FAILED_INDEXES = range(5)
CHUNK_FAILURE_REASONS = ("digestMismatch", "writeFailed", "insufficientStorage", "storageUnavailable", "differsFromVerified")
COMPARED_INDEX = CHUNK_FAILURE_REASONS.index("differsFromVerified")


def failed_chunks_of_settled_entries():
    builder = manifest_received("receiver-failed-chunks-of-entries-with-an-outcome-are-acknowledged", "Each kind of chunkFailed for an entry with an outcome: the chunk joins its stream's batch and is acknowledged, with no rejection, no pause and no restart", SMALL_ENTRIES)
    for entry_index in range(len(SMALL_ENTRIES)):
        entry_created(builder, entry_index)
    verified_chunk(builder, COMPARED_INDEX)
    acknowledge_chunks(builder, {COMPARED_INDEX: 2048})
    for entry_index in FAILED_INDEXES:
        chunk_started(builder, entry_index, [disposition(entry_index, "compare" if entry_index == COMPARED_INDEX else "write")])
    for entry_index in FAILED_INDEXES:
        unavailable(builder, entry_index, [unavailable_trace(entry_index), *failure_outputs(builder, entry_index, SOURCE_DELETED)], "otherwise")
        committed(builder, builder.commits, "receiving", [start_timer("entryBatch", 250)] if entry_index == 0 else [])
    builder.step("timerFired", "receiving", [send(simple("entryCompletionBatch", entries=[{"entryIndex": entry_index, "outcome": "failed", "errorCode": SOURCE_DELETED} for entry_index in FAILED_INDEXES]))], timerName="entryBatch")
    for entry_index, reason in enumerate(CHUNK_FAILURE_REASONS):
        builder.step("chunkFailed", "receiving", [start_timer("acknowledgementBatch0", 250)] if entry_index == 0 else [], sessionIdentifier=CONTROL, entryIndex=entry_index, chunkIndex=0, reason=reason, via="an outcome or a kept failure")
    acknowledged_batch(builder, list(FAILED_INDEXES))
    return [builder]


def mismatch_while_publishing():
    builder = publishing("receiver-third-mismatch-while-publishing-is-kept", "A repeated chunk of a publishing entry is compared and fails its digest three times: the failure is kept, the chunk is acknowledged, and the published file is verified")
    for attempt in (1, 2, 3):
        chunk_started(builder, 0, [disposition(0, "compare")])
        rejected = [send(simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="digestMismatch")), trace("chunkRejected", entryIndex=0, chunkIndex=0, streamIndex=0, reason="digestMismatch")]
        builder.step("chunkFailed", "receiving", rejected if attempt < 3 else [start_timer("acknowledgementBatch0", 250)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="digestMismatch", via="count 3" if attempt == 3 else "digestMismatch, count 1 or 2")
    acknowledged_batch(builder, [0])
    outcome = publication(builder, 0, "a.jpg")
    committed(builder, outcome["commitIdentifier"], "receiving", [start_timer("entryBatch", 250)])
    return [builder]


def chunks_around_the_publication_after_a_start():
    records = stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), record("chunksVerified", chunks=[chunk_record(0)]), record("entryEndRecorded", entryIndex=0, sizeBytes=2048, chunkCount=1, entryDigest=DIGEST))
    builder = restarted_receiver("receiver-after-a-start-chunks-of-a-publishing-entry-create-nothing", "After a start a chunk of a verified and ended entry is compared while publishEntry is unanswered and discarded while the outcome commit is open; neither asks for createEntry, and both are acknowledged", records)
    new_control_session(builder)
    resume_requested(builder, [0])
    reported(builder, [verified_partial(0)], following=[plain("computeEntryDigest", entryIndex=0)])
    digest_computed(builder, 0, [publish_entry(0)], "equal")
    chunk_started(builder, 0, [disposition(0, "compare", SECOND_CONTROL)], session=SECOND_CONTROL)
    chunk_verified(builder, 0, [start_timer("acknowledgementBatch0", 250)], session=SECOND_CONTROL)
    acknowledged_batch(builder, [0], session=SECOND_CONTROL)
    publication(builder, 0, "a.jpg")
    chunk_started(builder, 0, [disposition(0, "discard", SECOND_CONTROL)], session=SECOND_CONTROL)
    chunk_verified(builder, 0, [start_timer("acknowledgementBatch0", 250)], session=SECOND_CONTROL)
    acknowledged_batch(builder, [0], session=SECOND_CONTROL)
    return [builder]


def waiting_chunk_of_a_batch_during_a_pause():
    builder = manifest_received("receiver-chunk-that-waits-for-its-batch-across-a-storage-pause-is-discarded", "A chunk waits for its entry when a storage pause begins and the manifest batch arrives during the pause: the entry is created and the chunk discarded", [FIRST_ENTRY], complete=False)
    builder.step("sessionOpened", "receiving", [], sessionIdentifier=DATA_ONE, streamIndex=1)
    chunk_started(builder, 1, [disposition(1, "wait", DATA_ONE)], session=DATA_ONE)
    entry_created(builder, 0, "paused", full_storage_pause(builder), "insufficientStorage or", "insufficientStorage")
    pause_commit = builder.commits
    received_batch(builder, [SECOND_ENTRY], True, "paused", answered=False)
    committed(builder, pause_commit, "paused")
    committed(builder, builder.commits, "paused")
    entry_created(builder, 1, "paused", [disposition(1, "discard", DATA_ONE)])
    return [builder]


def discarded_unacknowledged_chunks():
    builder = manifest_received("receiver-chunks-discarded-unacknowledged-give-nothing-at-their-result", "Two chunks of a failed entry are discarded in a storage pause: their results give nothing, also after the lift, and only the chunk that is sent again is acknowledged", [TWO_CHUNK_ENTRY, SECOND_ENTRY])
    entry_created(builder, 0)
    builder.step("sessionOpened", "receiving", [], sessionIdentifier=DATA_ONE, streamIndex=1)
    unavailable(builder, 0, [unavailable_trace(0), *failure_outputs(builder, 0, SOURCE_DELETED)], "otherwise")
    committed(builder, builder.commits, "receiving", [start_timer("entryBatch", 250)])
    failed_entry = {"entryIndex": 0, "outcome": "failed", "errorCode": SOURCE_DELETED}
    builder.step("timerFired", "receiving", [send(simple("entryCompletionBatch", entries=[failed_entry]))], timerName="entryBatch")
    entry_created(builder, 1, "paused", full_storage_pause(builder), "insufficientStorage or", "insufficientStorage")
    committed(builder, builder.commits, "paused")
    chunk_started(builder, 0, [disposition(0, "discard")], "paused")
    builder.step("chunkStarted", "paused", [plain("setChunkDisposition", sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=1, disposition="discard")], sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=1)
    builder.step("chunkFailed", "paused", [], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="digestMismatch", via="discarded unacknowledged")
    storage_lifted(builder, [plain("createEntry", entryIndex=1)])
    committed(builder, builder.commits, "receiving")
    builder.step("chunkVerified", "receiving", [], sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=1, chunkLength=2048, chunkDigest=DIGEST)
    chunk_started(builder, 0, [disposition(0, "discard")])
    chunk_verified(builder, 0, [start_timer("acknowledgementBatch0", 250)], length=CHUNK_BYTES)
    traced_chunk = trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=CHUNK_BYTES)
    builder.step("timerFired", "receiving", [send(acknowledgement((0, [(0, 0)]))), traced_chunk], timerName="acknowledgementBatch0")
    return [builder]


def cancel_with_a_batch_commit_open():
    builder = manifest_received("receiver-cancel-with-a-batch-commit-open-ignores-its-answer", "A user cancel while the chunksVerified commit of a batch is open: ending ignores the answer of that commit, which gives no trace and no acknowledgement, and announces the cancel after its own commit", [FIRST_ENTRY])
    entry_created(builder, 0)
    verified_chunk(builder, 0)
    builder.step("timerFired", "receiving", [builder.flush(0)], timerName="acknowledgementBatch0")
    batch_commit = builder.commit(record("chunksVerified", chunks=[chunk_record(0)]))
    builder.step("filesFlushed", "receiving", [batch_commit], flushIdentifier=builder.flushes, result="flushed")
    final = builder.commit(record("transferEnded", outcome="cancelled", reason="userRequested", decision="accepted"))
    builder.step("userCommand", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], command="cancel", reason="userRequested")
    builder.step("journalCommitted", "ending", [], commitIdentifier=batch_commit["commitIdentifier"], result="committed")
    committed(builder, final["commitIdentifier"], "cancelled", [send(cancel()), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])
    return [builder]


def entry_chunk_builders():
    return [*failed_chunks_of_settled_entries(), *mismatch_while_publishing(), *chunks_around_the_publication_after_a_start(), *waiting_chunk_of_a_batch_during_a_pause(), *discarded_unacknowledged_chunks(), *cancel_with_a_batch_commit_open()]
