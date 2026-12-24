from message_bases import manifest_entry
from reliability_builder import CONTROL, cancel_timer, close_session, ended, open_session, plain, record, send, start_timer, trace
from reliability_messages import acknowledgement, cancel, decision, listed_entry, manifest_batch, resume_page, simple, error_message
from reliability_sender_cases import DATA_ONE, accept_with_two_streams, connect_and_offer, sender_builder
from reliability_sender_flow_cases import CHANGED_MODIFIED, IMAGE_OFFER, MAXIMUM_SAFE_INTEGER, reconnect_after_accept, restarted_sender, sending_all_acknowledged, sending_with_chunks_started, stored_records

CHANGED_SIZE = 5000


def restart_record(entry_index, restart_count, reason="sourceChanged", size_bytes=CHANGED_SIZE):
    return record("entryRestarted", entryIndex=entry_index, restartCount=restart_count, sizeBytes=size_bytes, modifiedAtEpochMilliseconds=CHANGED_MODIFIED, reason=reason)


def restart_message(entry_index, restart_count, reason="sourceChanged", size_bytes=CHANGED_SIZE):
    return simple("entryRestart", entryIndex=entry_index, reason=reason, restartCount=restart_count, sizeBytes=size_bytes, modifiedAtEpochMilliseconds=CHANGED_MODIFIED)


def restart_outputs(builder, entry_index, restart_count, reason, progress_timers, size_bytes=CHANGED_SIZE):
    outputs = [builder.commit(restart_record(entry_index, restart_count, reason, size_bytes)), trace("entryRestarted", entryIndex=entry_index, reason=reason, restartCount=restart_count)]
    outputs += [close_session(CONTROL), close_session(DATA_ONE)]
    outputs += [cancel_timer("sessionStable"), *[cancel_timer(name) for name in progress_timers]]
    return outputs + [start_timer("timedWindow", 900000), open_session(0)]


def resumed_after_restart(builder, entry_index, restart_count, first_session=False):
    reconnect_after_accept(builder, [send(restart_message(entry_index, restart_count))], first_session=first_session)
    page = resume_page(True, partial=[{"entryIndex": entry_index, "restartCount": restart_count, "verifiedChunkIndexRanges": []}])
    builder.message(page, "sending", [
        trace("transferResumed"), builder.commit(record("entryRestartConfirmed", entryIndex=entry_index, restartCount=restart_count)), plain("listManifestEntries", fromEntryIndex=0),
        open_session(1), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)], via="no pause")
    return builder


def source_changed_before_a_chunk():
    builder = sending_with_chunks_started("sender-source-changed-before-a-chunk-restarts-the-entry", "A source that changed before its chunk is read restarts the entry at the next resume; a stale request for it changes nothing")
    builder.step("chunkReadFailed", "connecting", restart_outputs(builder, 0, 1, "sourceChanged", ["streamProgress1"]), sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="sourceChanged", sizeBytes=CHANGED_SIZE, modifiedAtEpochMilliseconds=CHANGED_MODIFIED, via="sourceChanged")
    builder.message(acknowledgement((1, [(0, 0)])), "connecting", [], session=DATA_ONE)
    resumed_after_restart(builder, 0, 1)
    builder.message(simple("entryRestartRequest", entryIndex=0, reason="sourceChanged", restartCount=0), "sending", [], via="stale")
    lost = sending_with_chunks_started("sender-restart-message-lost-with-its-session-is-sent-again", "A restart that the resumed session did not confirm is sent again after the next connect")
    lost.step("chunkReadFailed", "connecting", restart_outputs(lost, 0, 1, "sourceChanged", ["streamProgress1"]), sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="sourceChanged", sizeBytes=CHANGED_SIZE, modifiedAtEpochMilliseconds=CHANGED_MODIFIED, via="sourceChanged")
    reconnect_after_accept(lost, [send(restart_message(0, 1))], first_session=False)
    lost.step("sessionClosed", "connecting", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), cancel_timer("sessionStable"), start_timer("timedWindow", 900000), start_timer("reconnect", 800), trace("reconnectScheduled", attempt=1, delayMilliseconds=800)], sessionIdentifier=CONTROL, reason="peerClosed", jitterPermille=0)
    lost.step("timerFired", "connecting", [open_session(0)], timerName="reconnect")
    reconnect_after_accept(lost, [send(restart_message(0, 1))], first_session=False)
    return [builder, lost]


def receiver_requests():
    cases = []
    for reason, identifier in (("sourceChanged", "sender-receiver-requests-a-restart-for-a-changed-source"), ("entryDigestMismatch", "sender-receiver-requests-a-restart-for-a-digest-mismatch")):
        builder = sending_all_acknowledged(identifier, f"The receiver asks for a restart with {reason}: the sender inspects the source and restarts the entry")
        builder.message(simple("entryRestartRequest", entryIndex=1, reason=reason, restartCount=0), "sending", [plain("inspectSource", entryIndex=1)], via="equals")
        builder.step("sourceInspected", "connecting", restart_outputs(builder, 1, 1, reason, ["streamProgress1"], 8192), entryIndex=1, sizeBytes=8192, modifiedAtEpochMilliseconds=CHANGED_MODIFIED, via="with sizes")
        cases.append(builder)
    gone = sending_all_acknowledged("sender-receiver-request-for-a-deleted-source", "A request for an entry whose source is gone ends in entryUnavailable")
    gone.message(simple("entryRestartRequest", entryIndex=1, reason="sourceChanged", restartCount=0), "sending", [plain("inspectSource", entryIndex=1)], via="equals")
    gone.step("sourceInspected", "sending", [send(simple("entryUnavailable", entryIndex=1, reason="sourceDeleted")), gone.commit(record("entryUnavailableSent", entryIndex=1, reason="sourceDeleted")), trace("entryUnavailable", entryIndex=1, reason="sourceDeleted")], entryIndex=1, reason="sourceDeleted", via="with a reason")
    return cases + [gone]


def fourth_change():
    records = stored_records(restart_record(0, 1), record("entryRestartConfirmed", entryIndex=0, restartCount=1), restart_record(0, 2), record("entryRestartConfirmed", entryIndex=0, restartCount=2), restart_record(0, 3))
    builder = restarted_sender("sender-fourth-source-change-is-entryUnavailable", "After three restarts a fourth source change is reported with entryUnavailable sourceChanged", records)
    reconnect_after_accept(builder, [send(restart_message(0, 3))])
    page = resume_page(True, partial=[{"entryIndex": 0, "restartCount": 3, "verifiedChunkIndexRanges": []}])
    builder.message(page, "sending", [trace("transferResumed"), builder.commit(record("entryRestartConfirmed", entryIndex=0, restartCount=3)), plain("listManifestEntries", fromEntryIndex=0), open_session(1), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)], via="no pause")
    builder.step("chunkReadFailed", "sending", [send(simple("entryUnavailable", entryIndex=0, reason="sourceChanged")), builder.commit(record("entryUnavailableSent", entryIndex=0, reason="sourceChanged")), trace("entryUnavailable", entryIndex=0, reason="sourceChanged"), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="sourceChanged", sizeBytes=CHANGED_SIZE, modifiedAtEpochMilliseconds=CHANGED_MODIFIED, via="sourceChanged")
    return [builder]


def read_retries():
    builder = sending_with_chunks_started("sender-unreadable-source-retries-three-times", "An unreadable source is retried after 1, 3 and 6 seconds, then the entry is reported with entryUnavailable sourceUnreadable")
    failed = dict(sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="sourceUnreadable")
    for delay in (1000, 3000, 6000):
        builder.step("chunkReadFailed", "sending", [start_timer("sourceReadRetry0", delay)], via="retries 1 to 3", **failed)
        builder.step("timerFired", "sending", [plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)], timerName="sourceReadRetry0", after=delay)
    builder.step("chunkReadFailed", "sending", [send(simple("entryUnavailable", entryIndex=0, reason="sourceUnreadable")), builder.commit(record("entryUnavailableSent", entryIndex=0, reason="sourceUnreadable")), trace("entryUnavailable", entryIndex=0, reason="sourceUnreadable")], via="after the third", **failed)
    return [builder]


def size_limit():
    first = manifest_entry(0, 0, "a.bin", "file", MAXIMUM_SAFE_INTEGER)
    second = manifest_entry(1, 1, "b.bin", "file", MAXIMUM_SAFE_INTEGER)
    small = manifest_entry(1, 1, "b.bin", "file", 1)
    one = sender_builder("sender-listing-past-the-size-limit-in-one-batch", "A listing whose file sizes add up past 2^53 - 1 fails the transfer with limitExceeded and the same error")
    for stage in (connect_and_offer, accept_with_two_streams):
        stage(one)
    one.step("manifestEntriesListed", "failed", [send(error_message("limitExceeded")), one.commit(record("transferEnded", outcome="failed", errorCode="limitExceeded")), close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"), trace("transferFailed", errorCode="limitExceeded"), ended("failed", "limitExceeded")], entries=[listed_entry(first), listed_entry(second)], listingComplete=True, via="would pass")
    two = sender_builder("sender-listing-past-the-size-limit-across-two-batches", "The second batch passes the limit that the first batch left at exactly 2^53 - 1")
    for stage in (connect_and_offer, accept_with_two_streams):
        stage(two)
    two.step("manifestEntriesListed", "sending", [
        two.commit(record("manifestEntriesListed", entries=[listed_entry(first)], listingComplete=False)), send(manifest_batch([first], False)), trace("manifestBatchSent", entryIndex=0, batchEntryCount=1),
        plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0), plain("startChunk", sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=1), plain("listManifestEntries", fromEntryIndex=1)], entries=[listed_entry(first)], listingComplete=False, via="otherwise")
    two.step("manifestEntriesListed", "failed", [send(error_message("limitExceeded")), two.commit(record("transferEnded", outcome="failed", errorCode="limitExceeded")), close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"), trace("transferFailed", errorCode="limitExceeded"), ended("failed", "limitExceeded")], entries=[listed_entry(small)], listingComplete=True, via="would pass")
    return [one, two]


def clipboard_cases():
    restarted = sender_builder("sender-clipboard-restart-cancels-with-superseded", "A sender that restarts with an unfinished clipboard transfer sends transferCancel superseded when it reaches the receiver again")
    restarted.step("started", "connecting", [restarted.commit(record("cancelRequested", reason="superseded")), start_timer("timedWindow", 900000), open_session(0)], records=[record("offerSent", offer=IMAGE_OFFER), record("decisionReceived", decision=decision("accepted", 1))], via="clipboard")
    restarted.step("sessionOpened", "cancelling", [start_timer("sessionStable", 60000), send(cancel("superseded"))], sessionIdentifier=CONTROL, streamIndex=0, via="pending cancel")
    restarted.message(cancel("superseded"), "cancelled", [restarted.commit(record("transferEnded", outcome="cancelled", reason="superseded")), close_session(CONTROL, "graceful", "completed"), trace("transferCancelled", reason="superseded"), ended("cancelled", reason="superseded")])
    disabled = sender_builder("sender-clipboard-sync-turned-off", "Clipboard sync turned off during a clipboard transfer cancels it with clipboardSyncDisabled", maximumParallelStreams=1)
    connect_and_offer(disabled, IMAGE_OFFER)
    accepted = decision("accepted", 1)
    disabled.message(accepted, "sending", [disabled.commit(record("decisionReceived", decision=accepted)), trace("decisionReceived", decision="accepted"), plain("listManifestEntries", fromEntryIndex=0)])
    disabled.step("userCommand", "cancelling", [disabled.commit(record("cancelRequested", reason="clipboardSyncDisabled")), send(cancel("clipboardSyncDisabled")), start_timer("timedWindow", 900000)], command="cancel", reason="clipboardSyncDisabled")
    disabled.message(cancel("clipboardSyncDisabled"), "cancelled", [disabled.commit(record("transferEnded", outcome="cancelled", reason="clipboardSyncDisabled")), close_session(CONTROL, "graceful", "completed"), trace("transferCancelled", reason="clipboardSyncDisabled"), ended("cancelled", reason="clipboardSyncDisabled")])
    return [restarted, disabled]


def sender_restart_builders():
    return [*source_changed_before_a_chunk(), *receiver_requests(), *fourth_change(), *read_retries(), *size_limit(), *clipboard_cases()]
