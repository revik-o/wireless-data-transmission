from message_bases import DIGEST, file_item, manifest_entry, variant
from reliability_builder import CONTROL, DATA_SESSIONS, SECOND_DATA, cancel_timer, close_session, completed_record, ended, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, OTHER_DIGEST, SECOND_ENTRY, cancel, decision, entry_ends, error_message, manifest_batch, pause, resume_page, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, accept_automatically, committed, receiver_builder, retention_started
from reliability_receiver_cases import receive_manifest, verified_chunk
from reliability_receiver_flow_cases import acknowledge_chunks, chunk_record, ready_with_two_entries, settle

FIRST_RUN_UPTIME = 2000000
MAXIMUM_SAFE_INTEGER = 2**53 - 1
DATA_ONE = DATA_SESSIONS[1]
IMAGE_OFFER = variant("transferOffer", {"clipboardContentKind": "image", "itemCount": 1, "items": [file_item(0, "image.png", 1000)], "totalBytesEstimate": 1000, "totalEntryCountEstimate": 1})
ACCEPTED = decision("accepted", 4)
SECOND_CONTROL = "control-2"


def stored_records(offer=OFFER_WITHOUT_TOTAL, entries=(FIRST_ENTRY, SECOND_ENTRY), *more):
    return [record("offerReceived", offer=offer), record("decisionSent", decision=ACCEPTED), record("manifestEntriesReceived", entries=list(entries), manifestComplete=True), *more]


def restarted_receiver(identifier, title, records, **configuration):
    builder = receiver_builder(identifier, title, **configuration)
    builder.step("started", "waitingForSender", [start_timer("retention", 900000, "uptime"), start_timer("retentionPersist", 60000, "uptime")], records=records, uptimeMilliseconds=FIRST_RUN_UPTIME, via="otherwise")
    return builder


def persist_retention(builder, count, consumed_before=0, answered=False):
    for number in range(1, count + 1):
        builder.step("timerFired", "waitingForSender", [builder.commit(record("retentionConsumed", retentionMilliseconds=consumed_before + 60000 * number)), start_timer("retentionPersist", 60000, "uptime")], timerName="retentionPersist")
        if answered:
            committed(builder, builder.commits, "waitingForSender", after=0)


def retention_cases():
    before = restarted_receiver("receiver-retention-resume-just-before-expiry", "A sender that returns 1 ms before 15 minutes of retention time resumes the transfer", stored_records())
    persist_retention(before, 14)
    consumed = 899999
    before.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), before.commit(record("retentionConsumed", retentionMilliseconds=consumed))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + consumed)
    before.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    before.step("partialEntriesChecked", "receiving", [send(resume_page(count=2)), trace("transferResumed")], lostEntryIndexes=[], via="no pause")
    after = restarted_receiver("receiver-retention-expires-at-15-minutes", "Retention time of 15 minutes is used up: the transfer fails with transferExpired and its partial files are deleted", stored_records())
    persist_retention(after, 15, answered=True)
    after.step("timerFired", "ending", [plain("deletePartFiles", allWithoutOutcome=True), after.commit(record("transferEnded", outcome="failed", errorCode="transferExpired", decision="accepted"))], timerName="retention", uptimeMilliseconds=FIRST_RUN_UPTIME + 900000)
    committed(after, after.commits, "failed", [trace("transferFailed", errorCode="transferExpired"), ended("failed", "transferExpired")])
    asleep = restarted_receiver("receiver-retention-does-not-run-with-a-session-or-asleep", "Retention time stops while a session is open and while the device sleeps, and counts again afterwards", stored_records())
    asleep.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), asleep.commit(record("retentionConsumed", retentionMilliseconds=5000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 5000)
    asleep.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), start_timer("retention", 895000, "uptime"), start_timer("retentionPersist", 60000, "uptime")], sessionIdentifier=CONTROL, reason="peerClosed", uptimeMilliseconds=FIRST_RUN_UPTIME + 3600000, via="in waitingForSender")
    asleep.step("timerFired", "waitingForSender", [asleep.commit(record("retentionConsumed", retentionMilliseconds=5000 + 60000)), start_timer("retentionPersist", 60000, "uptime")], timerName="retentionPersist")
    asleep.step("stopping", "waitingForSender", [asleep.commit(record("retentionConsumed", retentionMilliseconds=5000 + 120000))], uptimeMilliseconds=FIRST_RUN_UPTIME + 3600000 + 120000, via="retention time runs")
    return [before, after, asleep]


def completed_before_the_commit():
    records = stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), record("entryOutcomeRecorded", entryIndex=0, outcome="verified", savedRelativePath="a.jpg"), record("entryOutcomeRecorded", entryIndex=1, outcome="verified", savedRelativePath="b.jpg"))
    builder = receiver_builder("receiver-restart-with-every-outcome-ends-completed", "A receiver that starts with the manifest complete and every outcome committed but no transferEnded ends completed at once, and a later resume gets no output from the machine")
    final = builder.commit(completed_record(decision="accepted"))
    builder.step("started", "ending", [final], records=records, via="every entry")
    settle(builder, final, "completed", [trace("transferCompleted", verifiedEntryCount=2, failedEntryCount=0), ended("completed")])
    builder.step("sessionOpened", "completed", [], sessionIdentifier=CONTROL, streamIndex=0)
    builder.message(simple("transferResumeRequest"), "completed", [])
    return [builder]


def cancel_cases():
    user = ready_with_two_entries("receiver-cancel-by-user-with-a-session", "A user cancel deletes the partial files, commits the outcome, then sends transferCancel and ends cancelled")
    final = user.commit(record("transferEnded", outcome="cancelled", reason="userRequested", decision="accepted"))
    user.step("userCommand", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], command="cancel", reason="userRequested")
    settle(user, final, "cancelled", [send(cancel()), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])
    sender = ready_with_two_entries("receiver-cancel-from-sender-is-answered", "A transferCancel from the sender is answered with the same reason and ends the transfer as cancelled")
    final = sender.commit(record("transferEnded", outcome="cancelled", reason="userRequested", decision="accepted"))
    sender.message(cancel(), "ending", [plain("deletePartFiles", allWithoutOutcome=True), final])
    settle(sender, final, "cancelled", [send(cancel()), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])
    lonely = ready_with_two_entries("receiver-cancel-without-a-session", "A user cancel without a control session sends no message; the sender learns it from the answer to its next message")
    lonely.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), start_timer("retention", 900000, "uptime"), start_timer("retentionPersist", 60000, "uptime")], sessionIdentifier=CONTROL, reason="peerClosed", via="resuming, receiving or paused")
    final = lonely.commit(record("transferEnded", outcome="cancelled", reason="userRequested", decision="accepted"))
    lonely.step("userCommand", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], command="cancel", reason="userRequested")
    settle(lonely, final, "cancelled", [trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])
    return [user, sender, lonely]


def pause_cases():
    builder = ready_with_two_entries("receiver-pauses-by-each-side-lifted-in-either-order", "A receiver pause and a sender pause are independent: data moves again only when both are lifted")
    receiver_pause = builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"]))
    builder.step("userCommand", "paused", [receiver_pause, send(pause()), trace("transferPaused", pausedBy="receiver", reason="userRequested")], command="pause")
    builder.message(pause(), "paused", [builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"])), trace("transferPaused", pausedBy="sender", reason="userRequested")], via="in receiving or paused")
    builder.step("userCommand", "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")], command="continue")
    builder.step("userCommand", "paused", [], command="continue", via="is not in force")
    builder.message(simple("transferContinue"), "receiving", [builder.commit(record("pauseChanged", pausedBy="sender", reasons=[])), trace("transferContinued", pausedBy="sender")], via="is in force")
    other = ready_with_two_entries("receiver-pauses-lifted-in-the-other-order", "The sender lifts its pause first, then the receiver lifts its own")
    other.step("userCommand", "paused", [other.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"])), send(pause()), trace("transferPaused", pausedBy="receiver", reason="userRequested")], command="pause")
    other.message(pause(), "paused", [other.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"])), trace("transferPaused", pausedBy="sender", reason="userRequested")], via="in receiving or paused")
    other.message(simple("transferContinue"), "paused", [other.commit(record("pauseChanged", pausedBy="sender", reasons=[])), trace("transferContinued", pausedBy="sender")], via="is in force")
    other.step("userCommand", "receiving", [other.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")], command="continue")
    other.step("userCommand", "paused", [other.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"])), send(pause()), trace("transferPaused", pausedBy="receiver", reason="userRequested")], command="pause", via="is not in force")
    other.step("userCommand", "paused", [], command="pause", via="is in force")
    return [builder, other]


def restart_on_a_new_session(builder, entry_index, reason):
    builder.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), *retention_started()], sessionIdentifier=CONTROL, reason="peerClosed")
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1))], sessionIdentifier=SECOND_CONTROL, streamIndex=0)
    committed(builder, builder.commits, "waitingForSender")
    restart = simple("entryRestart", entryIndex=entry_index, reason=reason, restartCount=1, sizeBytes=2048)
    builder.message(restart, "waitingForSender", [plain("deletePartFiles", entryIndexes=[entry_index]), builder.commit(record("entryRestartApplied", entryIndex=entry_index, restartCount=1, sizeBytes=2048, modifiedAtEpochMilliseconds=1766400000000, reason=reason)), trace("entryRestarted", entryIndex=entry_index, reason=reason, restartCount=1)], via="a count above", session=SECOND_CONTROL)
    committed(builder, builder.commits, "waitingForSender")
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])], session=SECOND_CONTROL)
    page = resume_page(True, partial=[{"entryIndex": entry_index, "restartCount": 1, "verifiedChunkIndexRanges": []}])
    builder.step("partialEntriesChecked", "receiving", [send(page, SECOND_CONTROL), trace("transferResumed")], lostEntryIndexes=[], via="no pause")


def created_again_for_its_chunk(builder, session):
    disposition = {"sessionIdentifier": session, "entryIndex": 0, "chunkIndex": 0}
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", disposition="wait", **disposition), plain("createEntry", entryIndex=0)], **disposition)
    builder.step("entryCreated", "receiving", [plain("setChunkDisposition", disposition="write", **disposition)], entryIndex=0, result="created", via="a file")
    builder.step("chunkVerified", "receiving", [trace("chunkVerified", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048), start_timer("acknowledgementBatch0", 250)], chunkLength=2048, chunkDigest=DIGEST, **disposition)


def end_the_first_entry(builder, session):
    acknowledge_chunks(builder, {0: 2048}, session=session)
    builder.message(entry_ends((0, 2048)), "receiving", [
        builder.commit(record("entryEndRecorded", entryIndex=0, sizeBytes=2048, chunkCount=1, entryDigest=DIGEST)), trace("entryEnded", entryIndex=0), plain("computeEntryDigest", entryIndex=0)], via="otherwise", session=session)
    committed(builder, builder.commits, "receiving")


def entry_digest_mismatch():
    builder = ready_with_two_entries("receiver-entry-digest-mismatch-restart-then-failure", "The first entry digest mismatch asks for a restart; after the restart and the new chunk a second one fails the entry with entryDigestMismatch")
    verified_chunk(builder, 0)
    end_the_first_entry(builder, CONTROL)
    request = builder.commit(record("entryRestartRequested", entryIndex=0, restartCount=0, reason="entryDigestMismatch"))
    builder.step("entryDigestComputed", "receiving", [request, send(simple("entryRestartRequest", entryIndex=0, reason="entryDigestMismatch", restartCount=0))], entryIndex=0, entryDigest=OTHER_DIGEST, via="the first time")
    committed(builder, request["commitIdentifier"], "receiving")
    restart_on_a_new_session(builder, 0, "entryDigestMismatch")
    created_again_for_its_chunk(builder, SECOND_CONTROL)
    end_the_first_entry(builder, SECOND_CONTROL)
    failure = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="entryDigestMismatch"))
    builder.step("entryDigestComputed", "receiving", [plain("deletePartFiles", entryIndexes=[0]), failure, trace("entryFailed", entryIndex=0, errorCode="entryDigestMismatch")], entryIndex=0, entryDigest=OTHER_DIGEST, via="again")
    return [builder]


def restart_cases():
    records = stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), record("chunksVerified", chunks=[chunk_record(0)]))
    applied = restarted_receiver("receiver-entry-restart-applied-then-late-restart-refused", "An entryRestart on the newly bound session, before the resume request, restarts the entry; after the resume request it is unexpectedMessage", records)
    applied.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), applied.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 1000)
    restart = simple("entryRestart", entryIndex=0, reason="sourceChanged", restartCount=1, sizeBytes=4096)
    applied.message(restart, "waitingForSender", [plain("deletePartFiles", entryIndexes=[0]), applied.commit(record("entryRestartApplied", entryIndex=0, restartCount=1, sizeBytes=4096, modifiedAtEpochMilliseconds=1766400000000, reason="sourceChanged")), trace("entryRestarted", entryIndex=0, reason="sourceChanged", restartCount=1)], via="a count above")
    applied.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    applied.message(restart, "resuming", [send(error_message("unexpectedMessage", False))])
    return [applied]


def clipboard_cases():
    def clipboard_receiver(identifier, title):
        builder = receiver_builder(identifier, title, automaticAccept=False)
        builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=IMAGE_OFFER)), trace("offerReceived"), plain("checkFreeSpace")], records=[], offer=IMAGE_OFFER, sessionIdentifier=CONTROL)
        builder.step("freeSpaceChecked", "deciding", [plain("requestDecision")], availableBytes=10**12, via="otherwise")
        builder.step("decisionMade", "deciding", [builder.commit(record("decisionSent", decision=ACCEPTED))], decision="accepted", trustSender=False)
        committed(builder, 1, "deciding")
        committed(builder, 2, "receiving", [send(ACCEPTED), trace("decisionSent", decision="accepted")])
        return builder
    limit = clipboard_receiver("receiver-clipboard-manifest-past-the-offered-totals", "A clipboard manifest that passes the offered totals is cancelled with limitExceeded")
    final = limit.commit(record("transferEnded", outcome="cancelled", reason="limitExceeded", decision="accepted"))
    limit.message(manifest_batch([manifest_entry(0, 0, "image.png", "file", 5000)]), "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], via="clipboard")
    settle(limit, final, "cancelled", [send(cancel("limitExceeded")), trace("transferCancelled", reason="limitExceeded"), ended("cancelled", reason="limitExceeded")])
    disabled = clipboard_receiver("receiver-clipboard-sync-turned-off", "Clipboard sync turned off during a clipboard transfer cancels it with clipboardSyncDisabled")
    final = disabled.commit(record("transferEnded", outcome="cancelled", reason="clipboardSyncDisabled", decision="accepted"))
    disabled.step("userCommand", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], command="cancel", reason="clipboardSyncDisabled")
    settle(disabled, final, "cancelled", [send(cancel("clipboardSyncDisabled")), trace("transferCancelled", reason="clipboardSyncDisabled"), ended("cancelled", reason="clipboardSyncDisabled")])
    expired = receiver_builder("receiver-clipboard-restart-expires-the-transfer", "A receiver that restarts with an unfinished clipboard transfer records it as failed with transferExpired", automaticAccept=False)
    final = expired.commit(record("transferEnded", outcome="failed", errorCode="transferExpired", decision="accepted"))
    expired.step("started", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], records=[record("offerReceived", offer=IMAGE_OFFER), record("decisionSent", decision=ACCEPTED)], via="a clipboard transfer")
    settle(expired, final, "failed", [trace("transferFailed", errorCode="transferExpired"), ended("failed", "transferExpired")])
    return [limit, disabled, expired]


def two_open_streams_of_an_incomplete_manifest(identifier, title):
    builder = receiver_builder(identifier, title)
    accept_automatically(builder)
    receive_manifest(builder, complete=False)
    builder.step("sessionOpened", "receiving", [], sessionIdentifier=DATA_ONE, streamIndex=1)
    builder.step("sessionOpened", "receiving", [], sessionIdentifier=SECOND_DATA, streamIndex=2)
    verified_chunk(builder, 0, session=DATA_ONE, stream_index=1)
    verified_chunk(builder, 1, session=SECOND_DATA, stream_index=2, length=4096)
    return builder


def waiting_chunk(builder, session, entry_index):
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=session, entryIndex=entry_index, chunkIndex=0, disposition="wait")], sessionIdentifier=session, entryIndex=entry_index, chunkIndex=0)


def completing_batch(builder):
    third = manifest_entry(2, 1, "c.jpg", "file", 1024)
    completing = builder.commit(record("manifestEntriesReceived", entries=[third], manifestComplete=True))
    builder.message(manifest_batch([third], True), "receiving", [completing, trace("manifestBatchReceived", entryIndex=2, batchEntryCount=1), plain("createEntry", entryIndex=2)], via="otherwise")
    return completing


def refused_stream(builder, session, stream_index, entry_index):
    outputs = [trace("sessionClosed", streamIndex=stream_index, reason="protocolViolation"), cancel_timer(f"acknowledgementBatch{stream_index}"), builder.flush(entry_index)]
    builder.step("sessionClosed", "receiving", outputs, sessionIdentifier=session, reason="protocolViolation")
    return builder.flushes


def committed_without_acknowledgement(builder, flush_identifier, entry_index):
    closed_batch = builder.commit(record("chunksVerified", chunks=[chunk_record(entry_index)]))
    builder.step("filesFlushed", "receiving", [closed_batch], flushIdentifier=flush_identifier, result="flushed")
    builder.step("journalCommitted", "receiving", [trace("journalCommitted", chunkCount=1)], commitIdentifier=closed_batch["commitIdentifier"], result="committed")


def manifest_completes_without_a_waited_entry():
    builder = two_open_streams_of_an_incomplete_manifest("receiver-manifest-completes-without-a-waited-entry", "A manifest that completes without the entry that a data stream waits for: the step of the batch closes nothing, the driver ends that stream, and its sessionClosed closes its open batch, which is committed and never acknowledged, while the batch of another stream stays open")
    waiting_chunk(builder, DATA_ONE, 5)
    completing = completing_batch(builder)
    flushed = refused_stream(builder, DATA_ONE, 1, 0)
    settle(builder, completing, "receiving")
    committed_without_acknowledgement(builder, flushed, 0)
    acknowledge_chunks(builder, {1: 4096}, stream_index=2, session=SECOND_DATA)
    return builder


def manifest_completes_with_two_waiting_streams():
    builder = two_open_streams_of_an_incomplete_manifest("receiver-manifest-completes-with-two-waiting-streams", "A manifest that completes without the entries that streams 1 and 2 wait for: the step of the batch closes nothing, then the driver ends stream 1 and after it stream 2, although stream 2 began to wait first, and each sessionClosed closes the batch of its stream")
    waiting_chunk(builder, SECOND_DATA, 6)
    waiting_chunk(builder, DATA_ONE, 5)
    completing = completing_batch(builder)
    first_flush = refused_stream(builder, DATA_ONE, 1, 0)
    second_flush = refused_stream(builder, SECOND_DATA, 2, 1)
    settle(builder, completing, "receiving")
    committed_without_acknowledgement(builder, first_flush, 0)
    committed_without_acknowledgement(builder, second_flush, 1)
    return builder


def manifest_races():
    huge = manifest_entry(0, 0, "huge-a.bin", "file", MAXIMUM_SAFE_INTEGER)
    other_huge = manifest_entry(1, 1, "huge-b.bin", "file", MAXIMUM_SAFE_INTEGER)
    sum_limit = receiver_builder("receiver-manifest-size-sum-past-the-limit", "Two files of 2^53 - 1 bytes in one batch are each valid but pass the limit: the transfer fails with limitExceeded")
    accept_automatically(sum_limit)
    final = sum_limit.commit(record("transferEnded", outcome="failed", errorCode="limitExceeded", decision="accepted"))
    sum_limit.message(manifest_batch([huge, other_huge]), "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], via="pass 2^53")
    settle(sum_limit, final, "failed", [send(error_message("limitExceeded")), trace("transferFailed", errorCode="limitExceeded"), ended("failed", "limitExceeded")])
    skipped = receiver_builder("receiver-manifest-batch-skips-an-index", "A manifest batch whose first entry index is above the next expected one is malformed")
    accept_automatically(skipped)
    final = skipped.commit(record("transferEnded", outcome="failed", errorCode="malformedMessage", decision="accepted"))
    skipped.message(manifest_batch([manifest_entry(5, 0, "late.jpg")], False), "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], via="above the next")
    settle(skipped, final, "failed", [send(error_message("malformedMessage")), trace("transferFailed", errorCode="malformedMessage"), ended("failed", "malformedMessage")])
    waits = receiver_builder("receiver-chunk-waits-for-an-unlisted-entry", "A chunk on a data stream of an entry that the manifest has not listed yet waits, and continues once the entry is created")
    accept_automatically(waits)
    waits.step("sessionOpened", "receiving", [], sessionIdentifier=DATA_ONE, streamIndex=1)
    waits.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0, disposition="wait")], sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0)
    receive_batch = [waits.commit(record("manifestEntriesReceived", entries=[FIRST_ENTRY, SECOND_ENTRY], manifestComplete=False)), trace("manifestBatchReceived", entryIndex=0, batchEntryCount=2), plain("createEntry", entryIndex=0), plain("createEntry", entryIndex=1)]
    waits.message(manifest_batch([FIRST_ENTRY, SECOND_ENTRY], False), "receiving", receive_batch, via="otherwise")
    waits.step("entryCreated", "receiving", [plain("setChunkDisposition", sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0, disposition="write")], entryIndex=1, result="created", via="a file")
    return [sum_limit, skipped, waits, manifest_completes_without_a_waited_entry(), manifest_completes_with_two_waiting_streams()]


def storage_returns_with_lost_progress():
    builder = ready_with_two_entries("receiver-lost-storage-returns-with-lost-progress", "Storage returns and a partial entry lost its progress: the receiver closes the sessions so that resumeState reports the actual state")
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    builder.step("storageStateChanged", "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["storageUnavailable"])), send(pause("storageUnavailable")), trace("transferPaused", pausedBy="receiver", reason="storageUnavailable")], available=False, via="false")
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[0])], available=True, via="true")
    builder.step("partialEntriesChecked", "waitingForSender", [
        plain("deletePartFiles", entryIndexes=[0]), builder.commit(record("entryProgressLost", entryIndex=0)), trace("entryRestarted", entryIndex=0, reason="partialDataLost", restartCount=0),
        builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), close_session(CONTROL, "abort", "superseded"), start_timer("retention", 900000, "uptime"), start_timer("retentionPersist", 60000, "uptime")], lostEntryIndexes=[0], via="some entry")
    return [builder]


def start_without_a_decision():
    builder = receiver_builder("receiver-start-with-an-offer-and-no-decision-asks-again", "A receiver that stopped before its user decided asks again after the start, without journaling the offer again, and waits for the sender once the decision is committed", senderTrust="unknown", automaticAccept=False)
    builder.step("started", "deciding", [plain("requestDecision")], records=[record("offerReceived", offer=OFFER_WITHOUT_TOTAL)], uptimeMilliseconds=FIRST_RUN_UPTIME, via="no decision yet")
    accepted = decision("accepted", 1)
    builder.step("decisionMade", "deciding", [builder.commit(record("decisionSent", decision=accepted))], decision="accepted", trustSender=False)
    committed(builder, builder.commits, "waitingForSender", [trace("decisionSent", decision="accepted"), *retention_started()])
    return [builder]


def receiver_lifecycle_builders():
    return [*retention_cases(), *completed_before_the_commit(), *cancel_cases(), *pause_cases(), *entry_digest_mismatch(), *restart_cases(), *clipboard_cases(), *manifest_races(), *storage_returns_with_lost_progress(), *start_without_a_decision()]
