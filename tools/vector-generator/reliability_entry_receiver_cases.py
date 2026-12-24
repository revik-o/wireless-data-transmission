from message_bases import DIGEST, manifest_entry
from reliability_builder import CONTROL, DATA_SESSIONS, cancel_timer, ended, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, OTHER_DIGEST, SECOND_ENTRY, acknowledgement, entry_ends, error_message, manifest_batch, pause, resume_page, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, RESERVE_BYTES, accept_automatically, committed, receiver_builder, retention_started, verified_chunk
from reliability_receiver_flow_cases import acknowledge_chunks, chunk_record
from reliability_receiver_lifecycle_cases import SECOND_CONTROL, restarted_receiver, stored_records

THIRD_ENTRY = manifest_entry(2, 2, "c.jpg", "file", 8192)
SOURCE_DELETED = "sourceDeleted"
DATA_ONE = DATA_SESSIONS[1]


def manifest_received(identifier, title, entries, complete=True):
    builder = accept_automatically(receiver_builder(identifier, title))
    return received_batch(builder, entries, complete, "receiving")


def received_batch(builder, entries, complete, state, answered=True):
    outputs = [builder.commit(record("manifestEntriesReceived", entries=list(entries), manifestComplete=complete)), trace("manifestBatchReceived", entryIndex=entries[0]["entryIndex"], batchEntryCount=len(entries))]
    outputs += [plain("createEntry", entryIndex=entry["entryIndex"]) for entry in entries]
    builder.message(manifest_batch(entries, complete), state, outputs, via="otherwise")
    return committed(builder, builder.commits, state) if answered else builder


def entry_created(builder, entry_index, state="receiving", outputs=(), via="a file", result="created", **fields):
    return builder.step("entryCreated", state, list(outputs), entryIndex=entry_index, result=result, via=via, **fields)


def disposition(entry_index, value, session=CONTROL):
    return plain("setChunkDisposition", sessionIdentifier=session, entryIndex=entry_index, chunkIndex=0, disposition=value)


def chunk_started(builder, entry_index, outputs=(), state="receiving", session=CONTROL):
    return builder.step("chunkStarted", state, list(outputs), sessionIdentifier=session, entryIndex=entry_index, chunkIndex=0)


def chunk_verified(builder, entry_index, outputs, state="receiving", session=CONTROL, length=2048):
    return builder.step("chunkVerified", state, outputs, sessionIdentifier=session, entryIndex=entry_index, chunkIndex=0, chunkLength=length, chunkDigest=DIGEST)


def acknowledged_batch(builder, entry_indexes, state="receiving", session=CONTROL):
    traces = [trace("chunkAcknowledged", entryIndex=entry_index, chunkIndex=0, streamIndex=0, byteCount=2048) for entry_index in entry_indexes]
    message = acknowledgement(*[(entry_index, [(0, 0)]) for entry_index in entry_indexes])
    return builder.step("timerFired", state, [send(message, session), *traces], timerName="acknowledgementBatch0")


def failure_outputs(builder, entry_index, error_code):
    failure = builder.commit(record("entryOutcomeRecorded", entryIndex=entry_index, outcome="failed", errorCode=error_code))
    return [plain("deletePartFiles", entryIndexes=[entry_index]), failure, trace("entryFailed", entryIndex=entry_index, errorCode=error_code)]


def unavailable_trace(entry_index, reason=SOURCE_DELETED):
    return trace("entryUnavailable", entryIndex=entry_index, reason=reason)


def unavailable(builder, entry_index, outputs, via, state="receiving"):
    return builder.message(simple("entryUnavailable", entryIndex=entry_index, reason=SOURCE_DELETED), state, outputs, via=via)


def malformed(builder, message, ending_timers=(), session=CONTROL):
    final = builder.commit(record("transferEnded", outcome="failed", errorCode="malformedMessage", decision="accepted"))
    builder.message(message, "ending", [*[cancel_timer(name) for name in ending_timers], plain("deletePartFiles", allWithoutOutcome=True), final], via="listed directory", session=session)
    committed(builder, final["commitIdentifier"], "failed", [send(error_message("malformedMessage"), session), trace("transferFailed", errorCode="malformedMessage"), ended("failed", "malformedMessage")])
    return builder


def lost_control_session(builder):
    return builder.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), *retention_started()], sessionIdentifier=CONTROL, reason="peerClosed")


def new_control_session(builder, answered=True):
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1))], sessionIdentifier=SECOND_CONTROL, streamIndex=0)
    return committed(builder, builder.commits, "waitingForSender") if answered else builder


def restart_message(entry_index, size_bytes=2048):
    return simple("entryRestart", entryIndex=entry_index, reason="sourceChanged", restartCount=1, sizeBytes=size_bytes)


def restart_applied(builder, entry_index, size_bytes=2048):
    applied = builder.commit(record("entryRestartApplied", entryIndex=entry_index, restartCount=1, sizeBytes=size_bytes, modifiedAtEpochMilliseconds=1766400000000, reason="sourceChanged"))
    builder.message(restart_message(entry_index, size_bytes), "waitingForSender", [plain("deletePartFiles", entryIndexes=[entry_index]), applied, trace("entryRestarted", entryIndex=entry_index, reason="sourceChanged", restartCount=1)], via="a count above", session=SECOND_CONTROL)
    return builder


def resume_requested(builder, partial_entry_indexes=()):
    return builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=list(partial_entry_indexes))], session=SECOND_CONTROL)


def reported(builder, partial=(), lost=(), following=(), before=()):
    page = resume_page(True, partial=list(partial))
    return builder.step("partialEntriesChecked", "receiving", [*before, send(page, SECOND_CONTROL), trace("transferResumed"), *following], lostEntryIndexes=list(lost), via="no pause")


def restarted_partial(entry_index):
    return {"entryIndex": entry_index, "restartCount": 1, "verifiedChunkIndexRanges": []}


def verified_partial(entry_index):
    return {"entryIndex": entry_index, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}


def unavailable_during_the_creation():
    builder = manifest_received("receiver-unavailable-while-the-entry-is-created-is-kept", "An entryUnavailable that meets an unanswered createEntry is kept: the answer deletes the file, fails the entry with the reason and discards the waiting chunk", [FIRST_ENTRY, SECOND_ENTRY])
    chunk_started(builder, 0, [disposition(0, "wait")])
    unavailable(builder, 0, [unavailable_trace(0)], "file work")
    failure = failure_outputs(builder, 0, SOURCE_DELETED)
    entry_created(builder, 0, outputs=[*failure, disposition(0, "discard")], via="kept failure")
    entry_created(builder, 1)
    committed(builder, builder.commits, "receiving", [start_timer("entryBatch", 250)])
    return [builder]


def both_entries_ended(identifier, title):
    builder = manifest_received(identifier, title, [FIRST_ENTRY, SECOND_ENTRY])
    entry_created(builder, 0)
    entry_created(builder, 1)
    verified_chunk(builder, 0)
    verified_chunk(builder, 1, first_in_batch=False, length=4096)
    acknowledge_chunks(builder, {0: 2048, 1: 4096})
    builder.message(entry_ends((0, 2048), (1, 4096)), "receiving", [
        builder.commit(record("entryEndRecorded", entryIndex=0, sizeBytes=2048, chunkCount=1, entryDigest=DIGEST), record("entryEndRecorded", entryIndex=1, sizeBytes=4096, chunkCount=1, entryDigest=DIGEST)),
        trace("entryEnded", entryIndex=0), trace("entryEnded", entryIndex=1), plain("computeEntryDigest", entryIndex=0), plain("computeEntryDigest", entryIndex=1)], via="otherwise")
    return committed(builder, builder.commits, "receiving")


def publication(builder, entry_index, saved_relative_path, state="receiving"):
    outcome = builder.commit(record("entryOutcomeRecorded", entryIndex=entry_index, outcome="verified", savedRelativePath=saved_relative_path))
    builder.step("entryPublished", state, [outcome, trace("entryCompleted", entryIndex=entry_index)], entryIndex=entry_index, savedRelativePath=saved_relative_path, via="with a path")
    return outcome


def digest_computed(builder, entry_index, outputs, via, digest=DIGEST, state="receiving"):
    return builder.step("entryDigestComputed", state, outputs, entryIndex=entry_index, entryDigest=digest, via=via)


def publish_entry(entry_index):
    return plain("publishEntry", entryIndex=entry_index)


def unavailable_during_the_digest():
    builder = both_entries_ended("receiver-unavailable-while-the-digest-is-computed-is-kept", "An entryUnavailable that meets an unanswered computeEntryDigest is kept: an equal digest is published and verified, and another one fails the entry with the reason and asks for no restart")
    unavailable(builder, 0, [unavailable_trace(0)], "file work")
    unavailable(builder, 1, [unavailable_trace(1)], "file work")
    digest_computed(builder, 0, [publish_entry(0)], "equal")
    digest_computed(builder, 1, failure_outputs(builder, 1, SOURCE_DELETED), "kept failure", OTHER_DIGEST)
    committed(builder, builder.commits, "receiving", [start_timer("entryBatch", 250)])
    outcome = publication(builder, 0, "a.jpg")
    committed(builder, outcome["commitIdentifier"], "receiving")
    return [builder]


def full_storage_pause(builder, reason="insufficientStorage"):
    timer = [start_timer("freeSpaceCheck", 10000)] if reason == "insufficientStorage" else []
    return [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[reason])), send(pause(reason)), trace("transferPaused", pausedBy="receiver", reason=reason), *timer]


def storage_lifted(builder, following=()):
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    available = 4096 + RESERVE_BYTES
    outputs = [trace("storageChecked", availableBytes=available), builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver"), *following]
    builder.step("freeSpaceChecked", "receiving", outputs, availableBytes=available, bytesStillToAllocate=4096, via="at least")
    return builder


def unavailable_after_a_stopped_creation():
    builder = manifest_received("receiver-unavailable-after-a-pause-stopped-the-creation", "A storage pause stopped the createEntry, so no file work is unanswered: the entryUnavailable fails the entry at once, and the lift creates nothing for it", [FIRST_ENTRY, SECOND_ENTRY])
    entry_created(builder, 0, "paused", full_storage_pause(builder), "insufficientStorage or", "insufficientStorage")
    entry_created(builder, 1, "paused")
    unavailable(builder, 0, [unavailable_trace(0), *failure_outputs(builder, 0, SOURCE_DELETED)], "otherwise", "paused")
    committed(builder, builder.commits - 1, "paused")
    committed(builder, builder.commits, "paused", [start_timer("entryBatch", 250)])
    builder.step("timerFired", "paused", [send(simple("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "failed", "errorCode": SOURCE_DELETED}]))], timerName="entryBatch")
    storage_lifted(builder)
    return [builder]


def restarted_during_the_creation(identifier, title):
    builder = manifest_received(identifier, title, [FIRST_ENTRY, SECOND_ENTRY])
    entry_created(builder, 1)
    lost_control_session(builder)
    new_control_session(builder)
    restart_applied(builder, 0)
    return committed(builder, builder.commits, "waitingForSender")


def late_creation_answer():
    builder = restarted_during_the_creation("receiver-creation-answer-from-before-a-restart-gives-nothing", "The entry restarts while its createEntry is unanswered and no chunk waits: the late answer counts for nothing")
    entry_created(builder, 0, "waitingForSender", via="overtaken")
    resume_requested(builder)
    reported(builder, [restarted_partial(0)])
    return [builder]


def late_creation_answer_with_a_waiting_chunk():
    builder = restarted_during_the_creation("receiver-creation-is-asked-again-for-a-waiting-chunk-after-a-restart", "A chunk of the restarted entry arrives while the createEntry from before the restart is unanswered: no second one, and the step of the late answer asks again")
    resume_requested(builder)
    reported(builder, [restarted_partial(0)])
    chunk_started(builder, 0, [disposition(0, "wait", SECOND_CONTROL)], session=SECOND_CONTROL)
    entry_created(builder, 0, outputs=[plain("createEntry", entryIndex=0)], via="overtaken")
    entry_created(builder, 0, outputs=[disposition(0, "write", SECOND_CONTROL)])
    return [builder]


def flush_of_a_lost_session():
    builder = manifest_received("receiver-flush-of-a-lost-session-after-a-restart-records-nothing", "A flush that a lost session left behind ends after the restart of its entry: no chunksVerified for the entry, and the chunk that is sent again is written", [FIRST_ENTRY, SECOND_ENTRY])
    entry_created(builder, 0)
    entry_created(builder, 1)
    verified_chunk(builder, 0)
    builder.step("timerFired", "receiving", [builder.flush(0)], timerName="acknowledgementBatch0")
    lost_control_session(builder)
    new_control_session(builder)
    restart_applied(builder, 0)
    committed(builder, builder.commits, "waitingForSender")
    builder.step("filesFlushed", "waitingForSender", [], flushIdentifier=builder.flushes, result="flushed")
    resume_requested(builder)
    reported(builder, [restarted_partial(0)])
    chunk_started(builder, 0, [disposition(0, "wait", SECOND_CONTROL), plain("createEntry", entryIndex=0)], session=SECOND_CONTROL)
    entry_created(builder, 0, outputs=[disposition(0, "write", SECOND_CONTROL)])
    return [builder]


def restarts_that_give_nothing():
    builder = manifest_received("receiver-restart-of-a-finishing-entry-gives-nothing", "An entryRestart for an entry with a committed outcome, for one whose outcome commit is open and for one whose publishEntry is unanswered changes nothing", [FIRST_ENTRY, SECOND_ENTRY, THIRD_ENTRY])
    for entry_index in range(3):
        entry_created(builder, entry_index)
    verified_chunk(builder, 0)
    verified_chunk(builder, 1, first_in_batch=False, length=4096)
    verified_chunk(builder, 2, first_in_batch=False, length=8192)
    acknowledge_chunks(builder, {0: 2048, 1: 4096, 2: 8192})
    sizes = ((0, 2048), (1, 4096), (2, 8192))
    builder.message(entry_ends(*sizes), "receiving", [
        builder.commit(*[record("entryEndRecorded", entryIndex=entry_index, sizeBytes=size, chunkCount=1, entryDigest=DIGEST) for entry_index, size in sizes]),
        *[trace("entryEnded", entryIndex=entry_index) for entry_index, _ in sizes], *[plain("computeEntryDigest", entryIndex=entry_index) for entry_index, _ in sizes]], via="otherwise")
    committed(builder, builder.commits, "receiving")
    for entry_index in range(3):
        digest_computed(builder, entry_index, [publish_entry(entry_index)], "equal")
    first = publication(builder, 0, "a.jpg")
    committed(builder, first["commitIdentifier"], "receiving", [start_timer("entryBatch", 250)])
    publication(builder, 1, "b.jpg")
    lost_control_session(builder)
    new_control_session(builder, answered=False)
    for entry_index, size in sizes:
        builder.message(restart_message(entry_index, size), "waitingForSender", [], via="unanswered publishEntry", session=SECOND_CONTROL)
    return [builder]


def publishing(identifier, title):
    builder = manifest_received(identifier, title, [FIRST_ENTRY, SECOND_ENTRY])
    entry_created(builder, 0)
    entry_created(builder, 1)
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    builder.message(entry_ends((0, 2048)), "receiving", [
        builder.commit(record("entryEndRecorded", entryIndex=0, sizeBytes=2048, chunkCount=1, entryDigest=DIGEST)), trace("entryEnded", entryIndex=0), plain("computeEntryDigest", entryIndex=0)], via="otherwise")
    committed(builder, builder.commits, "receiving")
    return digest_computed(builder, 0, [publish_entry(0)], "equal")


def check_during_a_publication():
    builder = publishing("receiver-check-does-not-lose-a-publishing-entry", "A check that names an entry whose publishEntry is unanswered does not count it as lost: its content is complete and its file can have its final name already")
    lost_control_session(builder)
    new_control_session(builder)
    resume_requested(builder, [0])
    reported(builder, [verified_partial(0)], lost=[0])
    return [builder]


def lost_progress_and_creation_stopped():
    records = stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), record("chunksVerified", chunks=[chunk_record(0)]))
    builder = restarted_receiver("receiver-lost-progress-commit-and-creation-both-stopped-by-full-storage", "The entryProgressLost commit and the createEntry that depends on it both end with insufficientStorage: the waiting chunk is discarded, and the lift commits first and then creates", records)
    new_control_session(builder)
    resume_requested(builder, [0])
    lost = builder.commit(record("entryProgressLost", entryIndex=0))
    reported(builder, lost=[0], before=[plain("deletePartFiles", entryIndexes=[0]), lost, trace("entryRestarted", entryIndex=0, reason="partialDataLost", restartCount=0)])
    chunk_started(builder, 0, [disposition(0, "wait", SECOND_CONTROL), plain("createEntry", entryIndex=0)], session=SECOND_CONTROL)
    builder.step("journalCommitted", "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"])), send(pause("insufficientStorage"), SECOND_CONTROL), trace("transferPaused", pausedBy="receiver", reason="insufficientStorage"), start_timer("freeSpaceCheck", 10000)], commitIdentifier=lost["commitIdentifier"], result="insufficientStorage", via="any other commit")
    entry_created(builder, 0, "paused", [disposition(0, "discard", SECOND_CONTROL)], "a storage result while", "insufficientStorage")
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    available = 6144 + RESERVE_BYTES
    builder.step("freeSpaceChecked", "receiving", [
        trace("storageChecked", availableBytes=available), builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue"), SECOND_CONTROL), trace("transferContinued", pausedBy="receiver"),
        builder.commit(record("entryProgressLost", entryIndex=0)), plain("createEntry", entryIndex=0)], availableBytes=available, bytesStillToAllocate=6144, via="at least")
    return [builder]


def entry_receiver_builders():
    return [*unavailable_during_the_creation(), *unavailable_during_the_digest(), *unavailable_after_a_stopped_creation(), *late_creation_answer(), *late_creation_answer_with_a_waiting_chunk(), *flush_of_a_lost_session(), *restarts_that_give_nothing(), *check_during_a_publication(), *lost_progress_and_creation_stopped()]
