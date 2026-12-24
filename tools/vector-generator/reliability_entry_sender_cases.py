from message_bases import DIGEST, manifest_entry
from reliability_builder import CONTROL, cancel_timer, close_session, completed_record, ended, open_session, plain, record, send, start_timer, trace
from reliability_done_entry_cases import lose_control_alone, read_failed, unavailable_outputs
from reliability_messages import FIRST_ENTRY, OTHER_DIGEST, SECOND_ENTRY, acknowledgement, completed_message, completion, error_message, resume_page, simple
from reliability_moved_cases import two_chunk_sender
from reliability_report_cases import acknowledged, hash_chunk, hashed, list_from, lose_control_with_a_data_stream, partial, resumed_sender, start_chunk, stored
from reliability_sender_cases import DATA_ONE, accept_with_two_streams, chunk, connect_and_offer, sender_builder
from reliability_sender_flow_cases import reconnect_after_accept, sending_all_acknowledged, sending_with_chunks_started
from reliability_sender_restart_cases import CHANGED_MODIFIED, CHANGED_SIZE, restart_message, restart_record
from reliability_wait_sender_cases import TIMED_WINDOW_MILLISECONDS, directory, listed

CHANGED = {"sizeBytes": CHANGED_SIZE, "modifiedAtEpochMilliseconds": CHANGED_MODIFIED}


def restart_request(builder, entry_index, restart_count, outputs, via, reason="sourceChanged"):
    return builder.message(simple("entryRestartRequest", entryIndex=entry_index, reason=reason, restartCount=restart_count), "sending", outputs, via=via)


def inspect_source(entry_index):
    return plain("inspectSource", entryIndex=entry_index)


def compute_digest(entry_index):
    return plain("computeEntryDigest", entryIndex=entry_index)


def closed_for_the_restart(data_sessions=(DATA_ONE,)):
    progress = [cancel_timer("streamProgress1")] if data_sessions else []
    return [close_session(CONTROL), *[close_session(session) for session in data_sessions], cancel_timer("sessionStable"), *progress, start_timer("timedWindow", TIMED_WINDOW_MILLISECONDS), open_session(0)]


def restarted_entry(builder, entry_index, restart_count, data_sessions=(DATA_ONE,), reason="sourceChanged"):
    outputs = [builder.commit(restart_record(entry_index, restart_count, reason)), trace("entryRestarted", entryIndex=entry_index, reason=reason, restartCount=restart_count), *closed_for_the_restart(data_sessions)]
    return builder.step("sourceInspected", "connecting", outputs, entryIndex=entry_index, via="with sizes", **CHANGED)


def confirmed(builder, entry_index, restart_count):
    return builder.commit(record("entryRestartConfirmed", entryIndex=entry_index, restartCount=restart_count))


def data_session_opened(builder, outputs=()):
    return builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000), *outputs], sessionIdentifier=DATA_ONE, streamIndex=1)


def chunk_sent(builder, entry_index, byte_count, session=CONTROL, stream_index=0):
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=entry_index, chunkIndex=0, streamIndex=stream_index, byteCount=byte_count)], sessionIdentifier=session, **chunk(entry_index, 0), chunkLength=byte_count)


def digest_computed(builder, entry_index, outputs, via, digest=DIGEST):
    return builder.step("entryDigestComputed", "sending", outputs, via, entryIndex=entry_index, entryDigest=digest)


def inspected(builder, entry_index, outputs, via):
    return builder.step("sourceInspected", "sending", outputs, via, entryIndex=entry_index, **CHANGED)


def directory_request():
    builder = sender_builder("sender-restart-request-for-a-told-directory-is-malformed", "Only files restart: an entryRestartRequest that names a directory of which the receiver was told fails the transfer with malformedMessage (7.14, names in messages)")
    connect_and_offer(builder)
    accept_with_two_streams(builder)
    listed(builder, [directory(0), SECOND_ENTRY], True, following=[start_chunk(1, 0)])
    builder.message(simple("entryRestartRequest", entryIndex=0, reason="sourceChanged", restartCount=0), "failed", [
        send(error_message("malformedMessage")), builder.commit(record("transferEnded", outcome="failed", errorCode="malformedMessage")),
        close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"), trace("transferFailed", errorCode="malformedMessage"), {"kind": "transferEnded", "outcome": "failed", "errorCode": "malformedMessage"}], via="listed directory")
    return [builder]


def repeated_request():
    builder = sending_with_chunks_started("sender-repeated-restart-request-waits-for-the-inspection", "A restart request that repeats while inspectSource is unanswered gives nothing and replaces the kept request; the answer restarts the entry once, with the later reason")
    restart_request(builder, 1, 0, [inspect_source(1)], "equals")
    restart_request(builder, 1, 0, [], "unanswered", reason="entryDigestMismatch")
    restarted_entry(builder, 1, 1, reason="entryDigestMismatch")
    return [builder]


def requests_for_done_entries():
    builder = sending_with_chunks_started("sender-restart-request-for-a-done-entry-gives-nothing", "A restart request for an entry that has an outcome, or whose entryUnavailable has gone out, gives nothing")
    builder.message(completion((0, "verified")), "sending", [builder.commit(record("entryOutcomeReceived", entryIndex=0, outcome="verified")), trace("entryCompleted", entryIndex=0)])
    restart_request(builder, 0, 0, [], "a done entry")
    read_failed(builder, 1, 0, "sourceDeleted", unavailable_outputs(builder, 1, "sourceDeleted"), "sourceDeleted", session=DATA_ONE)
    restart_request(builder, 1, 0, [], "a done entry")
    return [builder]


def restarted_after_both_digests(identifier, title):
    builder = sending_all_acknowledged(identifier, title)
    restart_request(builder, 1, 0, [inspect_source(1)], "equals")
    restarted_entry(builder, 1, 1)
    reconnect_after_accept(builder, [send(restart_message(1, 1))], first_session=False)
    builder.message(resume_page(True, partial=[partial(0, 0, (0, 0)), partial(1, 1)]), "sending", [
        trace("transferResumed"), confirmed(builder, 1, 1), list_from(0), open_session(1), start_chunk(1, 0)], via="no pause")
    data_session_opened(builder)
    return builder


def acknowledge_the_restarted_entry(builder, following):
    chunk_sent(builder, 1, CHANGED_SIZE)
    builder.message(acknowledgement((1, [(0, 0)])), "sending", [
        trace("chunkAcknowledged", entryIndex=1, chunkIndex=0, streamIndex=0, byteCount=CHANGED_SIZE), builder.commit(record("chunksAcknowledged", chunks=[chunk(1, 0)])), *following])


def overtaken_digest_that_is_not_due():
    builder = restarted_after_both_digests("sender-overtaken-digest-of-an-incomplete-entry-gives-nothing", "The entry restarts while its computeEntryDigest is unanswered: the answer counts for nothing, and before the chunks of the new content are acknowledged nothing is due")
    digest_computed(builder, 1, [], "overtaken", OTHER_DIGEST)
    acknowledge_the_restarted_entry(builder, [compute_digest(1)])
    digest_computed(builder, 1, [start_timer("entryBatch", 250)], "fewer than 64")
    return [builder]


def overtaken_digest_that_is_due():
    builder = restarted_after_both_digests("sender-overtaken-digest-is-asked-again-when-the-entry-is-complete", "The chunks of the restarted entry are acknowledged while the computeEntryDigest from before the restart is unanswered: no second one then, and the step of the overtaken answer asks again")
    acknowledge_the_restarted_entry(builder, [])
    digest_computed(builder, 1, [compute_digest(1)], "overtaken", OTHER_DIGEST)
    digest_computed(builder, 1, [start_timer("entryBatch", 250)], "fewer than 64")
    return [builder]


def restarted_during_the_inspection(identifier, title):
    builder = two_chunk_sender(identifier, title)
    restart_request(builder, 0, 0, [inspect_source(0)], "equals")
    outputs = [builder.commit(restart_record(0, 1)), trace("entryRestarted", entryIndex=0, reason="sourceChanged", restartCount=1), *closed_for_the_restart()]
    builder.step("chunkReadFailed", "connecting", outputs, sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=1, reason="sourceChanged", via="sourceChanged", **CHANGED)
    reconnect_after_accept(builder, [send(restart_message(0, 1))], first_session=False)
    builder.message(resume_page(True, partial=[partial(0, 1)], count=1), "sending", [trace("transferResumed"), confirmed(builder, 0, 1), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    return builder


def overtaken_inspection_without_a_request():
    builder = restarted_during_the_inspection("sender-overtaken-inspection-without-a-new-request-gives-nothing", "A source change that a read finds restarts the entry while inspectSource is unanswered: the restart ends the kept request, and the late answer gives nothing")
    inspected(builder, 0, [], "without a kept request")
    return [builder]


def overtaken_inspection_with_a_request():
    builder = restarted_during_the_inspection("sender-overtaken-inspection-is-asked-again-for-a-new-request", "A new restart request arrives while the inspectSource from before the restart is unanswered: it is kept, the overtaken answer counts for nothing and asks again, and the second answer restarts")
    restart_request(builder, 0, 1, [], "unanswered")
    inspected(builder, 0, [inspect_source(0)], "overtaken")
    restarted_entry(builder, 0, 2, data_sessions=())
    return [builder]


def hash_from_before_a_restart():
    builder = resumed_sender("sender-hash-from-before-a-restart-is-asked-again", "A hashChunk is unanswered when its entry restarts and a later report lists the chunk again: the old digest is of the old content, is not recorded and only asks again", stored([FIRST_ENTRY, SECOND_ENTRY]))
    builder.message(resume_page(True, partial=[partial(1, 0, (0, 0))]), "sending", [trace("transferResumed"), hash_chunk(1, 0), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    data_session_opened(builder)
    restart_request(builder, 1, 0, [inspect_source(1)], "equals")
    restarted_entry(builder, 1, 1)
    reconnect_after_accept(builder, [send(restart_message(1, 1))], first_session=False)
    builder.message(resume_page(True, partial=[partial(1, 1)]), "sending", [trace("transferResumed"), confirmed(builder, 1, 1), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    data_session_opened(builder, [start_chunk(1, 0, DATA_ONE)])
    chunk_sent(builder, 1, CHANGED_SIZE, DATA_ONE, 1)
    lose_control_with_a_data_stream(builder)
    reconnect_after_accept(builder, first_session=False)
    builder.message(resume_page(True, partial=[partial(1, 1, (0, 0))]), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    hashed(builder, 1, 0, "sending", [hash_chunk(1, 0)], via="overtaken")
    hashed(builder, 1, 0, "sending", [acknowledged(builder, 1, 0), compute_digest(1)])
    return [builder]


def report_outcomes():
    builder = resumed_sender("sender-report-outcomes-are-journaled-once", "A report with a completed and a failed entry that the journal does not have journals one entryOutcomeReceived for each, the failed one without errorCode; a later report that leaves both out sends neither again, and transferCompleted counts the failed entry", stored([FIRST_ENTRY, SECOND_ENTRY]))
    builder.message(resume_page(True, completed=[(0, 0)], failed=[(1, 1)]), "sending", [
        trace("transferResumed"), builder.commit(record("entryOutcomeReceived", entryIndex=0, outcome="verified"), record("entryOutcomeReceived", entryIndex=1, outcome="failed")), list_from(2), open_session(1)], via="no pause")
    lose_control_alone(builder)
    reconnect_after_accept(builder, first_session=False)
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(2)], via="no pause")
    builder.message(completed_message(1, 1, 2048), "completed", [builder.commit(completed_record(1, 1, 2048)), close_session(CONTROL, "graceful", "completed"), trace("transferCompleted", verifiedEntryCount=1, failedEntryCount=1), ended("completed")])
    return [builder]


def unlisted_directory_of_a_report():
    entries = [manifest_entry(0, 0, "folder", "directory", 0), SECOND_ENTRY]
    builder = resumed_sender("sender-report-that-leaves-out-a-directory-asks-for-no-digest", "A directory has no chunk and no digest: a report that does not list it gives no computeEntryDigest for it", stored(entries, record("chunksAcknowledged", chunks=[chunk(1, 0)])))
    builder.message(resume_page(True, partial=[partial(1, 0, (0, 0))]), "sending", [trace("transferResumed"), compute_digest(1), list_from(0), open_session(1)], via="no pause")
    return [builder]


def entry_sender_builders():
    return [*directory_request(), *repeated_request(), *requests_for_done_entries(), *overtaken_digest_that_is_not_due(), *overtaken_digest_that_is_due(), *overtaken_inspection_without_a_request(), *overtaken_inspection_with_a_request(), *hash_from_before_a_restart(), *report_outcomes(), *unlisted_directory_of_a_report()]
