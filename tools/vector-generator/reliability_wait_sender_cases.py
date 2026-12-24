from message_bases import manifest_entry
from reliability_builder import CONTROL, cancel_timer, close_session, completed_record, ended, open_session, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, acknowledgement, cancel, completed_message, completion, decision, listed_entry, manifest_batch, pause, resume_page, simple
from reliability_sender_cases import DATA_ONE, accept_with_two_streams, chunk, connect_and_offer, sender_builder
from reliability_sender_flow_cases import reconnect_after_accept, restarted_sender, sending_all_acknowledged, sending_with_chunks_started, stored_records
from reliability_sender_restart_cases import CHANGED_MODIFIED, CHANGED_SIZE, restart_message, restart_record

THIRD_ENTRY = manifest_entry(2, 1, "c.jpg", "file", 1024)
TWO_CHUNK_ENTRY = manifest_entry(0, 0, "a.bin", "file", 16 * 1024 * 1024)
CHUNK_BYTES = 8 * 1024 * 1024
WIDEST_CHUNK_RANGE = (0, 1073741823)
TIMED_WINDOW_MILLISECONDS = 900000


def directory(entry_index):
    return manifest_entry(entry_index, 0, f"folder-{entry_index}", "directory", 0)


def chunk_sent(builder, session, stream_index, entry_index, length, state, following=(), chunk_index=0):
    outputs = [trace("chunkSent", entryIndex=entry_index, chunkIndex=chunk_index, streamIndex=stream_index, byteCount=length), *following]
    return builder.step("chunkSent", state, outputs, sessionIdentifier=session, **chunk(entry_index, chunk_index), chunkLength=length)


def start_chunk(session, entry_index, chunk_index=0):
    return plain("startChunk", sessionIdentifier=session, entryIndex=entry_index, chunkIndex=chunk_index)


def listed(builder, entries, complete, state="sending", following=()):
    sources = [listed_entry(entry) for entry in entries]
    outputs = [builder.commit(record("manifestEntriesListed", entries=sources, listingComplete=complete)), send(manifest_batch(entries, complete)), trace("manifestBatchSent", entryIndex=entries[0]["entryIndex"], batchEntryCount=len(entries)), *following]
    return builder.step("manifestEntriesListed", state, outputs, entries=sources, listingComplete=complete)


def lost_control_session(builder, data_sessions=(DATA_ONE,), progress_timers=("streamProgress1",)):
    outputs = [trace("sessionClosed", streamIndex=0, reason="peerClosed"), *[close_session(session) for session in data_sessions], cancel_timer("sessionStable"), *[cancel_timer(name) for name in progress_timers]]
    outputs += [start_timer("timedWindow", TIMED_WINDOW_MILLISECONDS), start_timer("reconnect", 800), trace("reconnectScheduled", attempt=1, delayMilliseconds=800)]
    return builder.step("sessionClosed", "connecting", outputs, sessionIdentifier=CONTROL, reason="peerClosed", jitterPermille=0)


def reconnect_timer(builder):
    return builder.step("timerFired", "connecting", [open_session(0)], timerName="reconnect")


def storage_pause_with_a_chunk_in_progress():
    builder = sender_builder("sender-storage-pause-continue-resends-the-chunks-of-stream-0", "The continue of a storage pause finds one chunk of stream 0 unacknowledged and another in progress: both are sent again, and so is the chunk in progress on the data stream (7.12 step 3)")
    connect_and_offer(builder)
    accept_with_two_streams(builder)
    listed(builder, [FIRST_ENTRY, SECOND_ENTRY, THIRD_ENTRY], True, following=[start_chunk(CONTROL, 0), start_chunk(DATA_ONE, 1)])
    chunk_sent(builder, CONTROL, 0, 0, 2048, "sending", [start_chunk(CONTROL, 2)])
    builder.message(pause("insufficientStorage"), "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"])), trace("transferPaused", pausedBy="receiver", reason="insufficientStorage")])
    builder.message(simple("transferContinue"), "sending", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), trace("transferContinued", pausedBy="receiver")], via="no pause is left")
    chunk_sent(builder, CONTROL, 0, 2, 1024, "sending", [start_chunk(CONTROL, 0)])
    chunk_sent(builder, DATA_ONE, 1, 1, 4096, "sending", [start_chunk(DATA_ONE, 1)])
    chunk_sent(builder, CONTROL, 0, 0, 2048, "sending", [start_chunk(CONTROL, 2)])
    return [builder]


def widest_range():
    builder = sending_with_chunks_started("sender-acknowledgement-of-the-widest-range-names-only-the-unacknowledged-chunk", "An acknowledgement with the chunk range [0, 1073741823] counts for the one chunk of that entry that is unacknowledged on its stream, and the range is never expanded")
    chunk_sent(builder, CONTROL, 0, 0, 2048, "sending")
    chunk_sent(builder, DATA_ONE, 1, 1, 4096, "sending")
    builder.message(acknowledgement((0, [WIDEST_CHUNK_RANGE])), "sending", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)])), plain("computeEntryDigest", entryIndex=0)], via="a named chunk is unacknowledged")
    return [builder]


def foreign_names():
    builder = sending_with_chunks_started("sender-names-of-chunks-that-never-waited-give-nothing", "An acknowledgement and a rejection that name only chunks which were never sent on their stream give nothing and are no error, and the stall timer of the stream goes on")
    chunk_sent(builder, CONTROL, 0, 0, 2048, "sending")
    chunk_sent(builder, DATA_ONE, 1, 1, 4096, "sending")
    builder.message(acknowledgement((0, [(0, 0)])), "sending", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)])), plain("computeEntryDigest", entryIndex=0)])
    builder.message(acknowledgement((0, [(1, 5)]), (1, [(1, 1)])), "sending", [], via="no named chunk", session=DATA_ONE)
    builder.message(simple("chunkRejection", entryIndex=1, chunkIndex=1, reason="digestMismatch"), "sending", [], via="is not unacknowledged", session=DATA_ONE)
    builder.message(simple("chunkRejection", entryIndex=1, chunkIndex=0, reason="digestMismatch"), "sending", [], via="is not unacknowledged")
    builder.step("timerFired", "sending", [close_session(DATA_ONE), open_session(1), start_chunk(CONTROL, 1)], timerName="streamProgress1", via="another stream")
    return [builder]


def unanswered_cancel():
    builder = sending_with_chunks_started("sender-cancel-without-an-answer-on-an-open-session-ends-cancelled", "A receiver that keeps the session alive and never answers the transferCancel: the sender ends the transfer as cancelled one timed window after the cancel (7.5 step 6)")
    builder.step("userCommand", "cancelling", [builder.commit(record("cancelRequested", reason="userRequested")), send(cancel()), close_session(DATA_ONE), cancel_timer("streamProgress1"), start_timer("timedWindow", TIMED_WINDOW_MILLISECONDS)], command="cancel", reason="userRequested")
    builder.step("timerFired", "cancelling", [], timerName="sessionStable")
    builder.step("timerFired", "cancelled", [builder.commit(record("transferEnded", outcome="cancelled", reason="userRequested")), close_session(CONTROL, "graceful", "completed"), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")], timerName="timedWindow", via="pending cancel")
    return [builder]


def retry_timer_without_a_session():
    builder = sending_with_chunks_started("sender-read-retry-timer-that-fires-without-a-session-loses-nothing", "The timer of a read retry fires while the control session is lost and is ignored: the report of the next session frees the held chunk and it is started again")
    builder.step("chunkReadFailed", "sending", [start_timer("sourceReadRetry0", 1000)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="sourceUnreadable", via="retries 1 to 3")
    lost_control_session(builder)
    reconnect_timer(builder)
    builder.step("timerFired", "connecting", [], timerName="sourceReadRetry0")
    reconnect_after_accept(builder, first_session=False)
    builder.message(resume_page(True), "sending", [trace("transferResumed"), plain("listManifestEntries", fromEntryIndex=0), open_session(1), start_chunk(CONTROL, 0)], via="no pause")
    return [builder]


def two_held_chunks():
    builder = sender_builder("sender-one-retry-timer-frees-both-held-chunks-of-an-entry", "Two chunks of one entry are held for a read retry under the one timer of the entry, and its fire puts both back into the re-send queue")
    connect_and_offer(builder)
    accept_with_two_streams(builder)
    listed(builder, [TWO_CHUNK_ENTRY], True, following=[start_chunk(CONTROL, 0), start_chunk(DATA_ONE, 0, 1)])
    for session, chunk_index, delay in ((CONTROL, 0, 1000), (DATA_ONE, 1, 3000)):
        builder.step("chunkReadFailed", "sending", [start_timer("sourceReadRetry0", delay)], sessionIdentifier=session, entryIndex=0, chunkIndex=chunk_index, reason="sourceUnreadable", via="retries 1 to 3")
    builder.step("timerFired", "sending", [start_chunk(CONTROL, 0), start_chunk(DATA_ONE, 0, 1)], timerName="sourceReadRetry0")
    return [builder]


def requested_restart(builder, restart_count, outputs_of_the_restart):
    builder.message(simple("entryRestartRequest", entryIndex=1, reason="sourceChanged", restartCount=restart_count - 1), "sending", [plain("inspectSource", entryIndex=1)], via="equals")
    outputs = [builder.commit(restart_record(1, restart_count)), trace("entryRestarted", entryIndex=1, reason="sourceChanged", restartCount=restart_count), *outputs_of_the_restart]
    return builder.step("sourceInspected", "connecting", outputs, entryIndex=1, sizeBytes=CHANGED_SIZE, modifiedAtEpochMilliseconds=CHANGED_MODIFIED, via="with sizes")


def report_after_requested_restart(builder, restart_count):
    reconnect_after_accept(builder, [send(restart_message(1, restart_count))], first_session=False)
    partial = [{"entryIndex": 0, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}, {"entryIndex": 1, "restartCount": restart_count, "verifiedChunkIndexRanges": []}]
    builder.message(resume_page(True, partial=partial), "sending", [
        trace("transferResumed"), builder.commit(record("entryRestartConfirmed", entryIndex=1, restartCount=restart_count)),
        plain("listManifestEntries", fromEntryIndex=0), open_session(1), start_chunk(CONTROL, 1)], via="no pause")


def second_requested_restart():
    builder = sending_all_acknowledged("sender-second-restart-that-the-receiver-asks-for-waits-for-the-backoff", "The first restart that the receiver asks for reconnects at once, the second one before 60 stable seconds waits for the backoff of 1,000 ms, and one after 60 stable seconds is at once again (7.13 step 2)")
    closed = [close_session(CONTROL), close_session(DATA_ONE), cancel_timer("sessionStable"), cancel_timer("streamProgress1"), start_timer("timedWindow", TIMED_WINDOW_MILLISECONDS)]
    requested_restart(builder, 1, [*closed, open_session(0)])
    report_after_requested_restart(builder, 1)
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000)], sessionIdentifier=DATA_ONE, streamIndex=1)
    requested_restart(builder, 2, [*closed, start_timer("reconnect", 1000), trace("reconnectScheduled", attempt=1, delayMilliseconds=1000)])
    reconnect_timer(builder)
    report_after_requested_restart(builder, 2)
    builder.step("timerFired", "sending", [], timerName="sessionStable")
    requested_restart(builder, 3, [close_session(CONTROL), start_timer("timedWindow", TIMED_WINDOW_MILLISECONDS), open_session(0)])
    builder.step("connectFailed", "connecting", [], streamIndex=1, reason="connectionReset", jitterPermille=0)
    return [builder]


def listing_of_directories():
    builder = sender_builder("sender-listing-of-directories-waits-for-their-outcomes", "A directory has no chunk, so its listing stays open until it has an outcome: the third listing is asked for only when the first one has its outcomes (7.14 schedule (3))")
    connect_and_offer(builder)
    accept_with_two_streams(builder)
    listed(builder, [directory(0)], False, following=[plain("listManifestEntries", fromEntryIndex=1)])
    listed(builder, [directory(1)], False)
    builder.message(simple("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "verified"}]), "sending", [builder.commit(record("entryOutcomeReceived", entryIndex=0, outcome="verified")), trace("entryCompleted", entryIndex=0), plain("listManifestEntries", fromEntryIndex=2)])
    listed(builder, [directory(2)], False)
    return [builder]


def pause_command(builder):
    return builder.step("userCommand", "paused", [send(pause()), builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"])), trace("transferPaused", pausedBy="sender", reason="userRequested"), close_session(DATA_ONE, "graceful", "completed"), cancel_timer("streamProgress1")], command="pause", via="from sending")


def no_listing_while_paused():
    builder = sender_builder("sender-asks-for-no-listing-while-paused", "A listing that arrives during a pause asks for no further one, the continue asks for it, and in paused only the last resumeState page asks for a listing (7.14 schedule (3))")
    connect_and_offer(builder)
    accept_with_two_streams(builder)
    pause_command(builder)
    listed(builder, [directory(0)], False, state="paused")
    builder.step("userCommand", "sending", [send(simple("transferContinue")), builder.commit(record("pauseChanged", pausedBy="sender", reasons=[])), trace("transferContinued", pausedBy="sender"), open_session(1), plain("listManifestEntries", fromEntryIndex=1)], command="continue", via="no pause left")
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000)], sessionIdentifier=DATA_ONE, streamIndex=1)
    listed(builder, [directory(1)], False)
    pause_command(builder)
    lost_control_session(builder, (), ())
    reconnect_timer(builder)
    reconnect_after_accept(builder, first_session=False)
    builder.steps[-1]["expectedOutputs"].append(send(pause()))
    builder.message(resume_page(True), "paused", [trace("transferResumed"), plain("listManifestEntries", fromEntryIndex=0)], via="a pause is in force")
    entries = [listed_entry(directory(0))]
    builder.step("manifestEntriesListed", "paused", [builder.commit(record("manifestEntriesListed", entries=entries, listingComplete=False))], entries=entries, listingComplete=False)
    return [builder]


def completed_answers_the_resume_request():
    builder = sending_all_acknowledged("sender-resume-request-answered-with-transferCompleted", "A sender that returns after the receiver ended the transfer alone gets transferCompleted as the answer to its transferResumeRequest and ends completed (7.3 steps 5 and 8)")
    lost_control_session(builder)
    reconnect_timer(builder)
    reconnect_after_accept(builder, first_session=False)
    builder.message(completed_message(), "completed", [builder.commit(completed_record()), close_session(CONTROL, "graceful", "completed"), trace("transferCompleted", verifiedEntryCount=2, failedEntryCount=0), ended("completed")])
    return [builder]


def two_elements_for_one_entry():
    builder = sender_builder("sender-two-elements-for-one-entry-count-both-chunks-and-the-first-outcome", "Both elements of an acknowledgement for one entry count, and of two elements of an entryCompletionBatch for one entry the first counts (7.14, names in messages)")
    connect_and_offer(builder)
    accepted = decision("accepted", 1)
    builder.message(accepted, "sending", [builder.commit(record("decisionReceived", decision=accepted)), trace("decisionReceived", decision="accepted"), plain("listManifestEntries", fromEntryIndex=0)])
    listed(builder, [TWO_CHUNK_ENTRY], True, following=[start_chunk(CONTROL, 0)])
    chunk_sent(builder, CONTROL, 0, 0, CHUNK_BYTES, "sending", [start_chunk(CONTROL, 0, 1)])
    chunk_sent(builder, CONTROL, 0, 0, CHUNK_BYTES, "sending", chunk_index=1)
    traces = [trace("chunkAcknowledged", entryIndex=0, chunkIndex=chunk_index, streamIndex=0, byteCount=CHUNK_BYTES) for chunk_index in (0, 1)]
    builder.message(acknowledgement((0, [(0, 0)]), (0, [(1, 1)])), "sending", [*traces, builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 0), chunk(0, 1)])), plain("computeEntryDigest", entryIndex=0)], via="a named chunk is unacknowledged")
    builder.message(completion((0, "verified"), (0, "sourceDeleted")), "sending", [builder.commit(record("entryOutcomeReceived", entryIndex=0, outcome="verified")), trace("entryCompleted", entryIndex=0)])
    return [builder]


def names_the_receiver_was_not_told_of():
    builder = restarted_sender("sender-names-of-an-entry-the-receiver-was-not-told-of-give-nothing", "An outcome and a restart request for an entry of the journal that is at the manifestEntryCount of the report, before its batch is sent, give nothing, and the entry is sent as usual after its batch (7.14, names in messages)", stored_records())
    reconnect_after_accept(builder)
    builder.message(resume_page(True, completed=[(0, 0)], count=1), "sending", [trace("transferResumed"), builder.commit(record("entryOutcomeReceived", entryIndex=0, outcome="verified")), plain("listManifestEntries", fromEntryIndex=1), open_session(1)], via="no pause")
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000)], sessionIdentifier=DATA_ONE, streamIndex=1)
    builder.message(completion((1, "verified")), "sending", [], via="no entry of the batch counts")
    builder.message(simple("entryRestartRequest", entryIndex=1, reason="sourceChanged", restartCount=0), "sending", [], via="was not told")
    listed(builder, [SECOND_ENTRY], True, following=[start_chunk(CONTROL, 1)])
    return [builder]


def repeated_pause_reasons():
    builder = sending_with_chunks_started("sender-repeated-pause-reason-keeps-its-place", "A transferPause with a reason that is in force already writes the record again with the reasons in the order in which they were added (7.14 records)")
    reasons = []
    for reason, state in (("storageUnavailable", "paused"), ("insufficientStorage", "paused"), ("storageUnavailable", "paused")):
        reasons += [] if reason in reasons else [reason]
        builder.message(pause(reason), state, [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=list(reasons))), trace("transferPaused", pausedBy="receiver", reason=reason)])
    return [builder]


def wait_sender_builders():
    return [
        *storage_pause_with_a_chunk_in_progress(), *widest_range(), *foreign_names(), *unanswered_cancel(), *retry_timer_without_a_session(), *two_held_chunks(),
        *second_requested_restart(), *listing_of_directories(), *no_listing_while_paused(), *completed_answers_the_resume_request(),
        *two_elements_for_one_entry(), *names_the_receiver_was_not_told_of(), *repeated_pause_reasons()]
