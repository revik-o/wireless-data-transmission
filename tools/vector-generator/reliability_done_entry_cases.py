from message_bases import manifest_entry
from protocol_constants import CHUNK_BYTES
from reliability_builder import CONTROL, cancel_timer, open_session, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, completion, listed_entry, manifest_batch, resume_page, simple
from reliability_report_cases import acknowledged, hash_chunk, hashed, list_from, lose_control_with_a_data_stream, partial, resumed_sender, start_chunk, stored
from reliability_sender_cases import DATA_ONE, accept_with_two_streams, connect_and_offer, list_two_entries, sender_builder
from reliability_sender_flow_cases import reconnect_after_accept
from reliability_sender_restart_cases import restart_message, restart_record

SEVEN_CHUNK_ENTRY = manifest_entry(0, 0, "seven.bin", "file", 7 * CHUNK_BYTES)
THREE_CHUNK_ENTRY = manifest_entry(1, 1, "three.bin", "file", 3 * CHUNK_BYTES)
SIX_CHUNK_ENTRY = manifest_entry(0, 0, "six.bin", "file", 6 * CHUNK_BYTES)
TWO_CHUNK_ENTRY = manifest_entry(1, 1, "two.bin", "file", 2 * CHUNK_BYTES)
THIRD_ENTRY = manifest_entry(2, 2, "c.jpg", "file", 8192)


def outcome_record(entry_index, error_code):
    return record("entryOutcomeReceived", entryIndex=entry_index, outcome="failed", errorCode=error_code)


def unavailable_outputs(builder, entry_index, reason):
    return [
        send(simple("entryUnavailable", entryIndex=entry_index, reason=reason)), builder.commit(record("entryUnavailableSent", entryIndex=entry_index, reason=reason)),
        trace("entryUnavailable", entryIndex=entry_index, reason=reason)]


def read_failed(builder, entry_index, chunk_index, reason, outputs, via, session=CONTROL):
    return builder.step("chunkReadFailed", "sending", outputs, via, sessionIdentifier=session, entryIndex=entry_index, chunkIndex=chunk_index, reason=reason)


def hash_failed(builder, entry_index, chunk_index, reason, outputs, via):
    return builder.step("chunkHashed", "sending", outputs, via, entryIndex=entry_index, chunkIndex=chunk_index, reason=reason)


def lose_control_alone(builder):
    builder.step("sessionClosed", "connecting", [
        trace("sessionClosed", streamIndex=0, reason="peerClosed"), cancel_timer("sessionStable"),
        start_timer("timedWindow", 900000), start_timer("reconnect", 800), trace("reconnectScheduled", attempt=1, delayMilliseconds=800)], sessionIdentifier=CONTROL, reason="peerClosed", jitterPermille=0)
    return builder.step("timerFired", "connecting", [open_session(0)], timerName="reconnect")


def lost_unavailable():
    builder = resumed_sender("sender-entry-unavailable-lost-with-its-session-is-sent-again", "The control session is lost after entryUnavailable and the next report does not list the entry: it is sent again, its source fails again and entryUnavailable goes out again", stored([FIRST_ENTRY, SECOND_ENTRY]))
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000), start_chunk(1, 0, DATA_ONE)], sessionIdentifier=DATA_ONE, streamIndex=1)
    read_failed(builder, 0, 0, "sourceDeleted", unavailable_outputs(builder, 0, "sourceDeleted"), "sourceDeleted")
    lose_control_with_a_data_stream(builder)
    reconnect_after_accept(builder, first_session=False)
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    read_failed(builder, 0, 0, "sourceDeleted", [*unavailable_outputs(builder, 0, "sourceDeleted"), start_chunk(1, 0)], "sourceDeleted")
    return [builder]


def late_results():
    builder = resumed_sender("sender-late-results-for-an-unavailable-entry-give-only-the-next-hash", "An entry becomes unavailable while hashes and a chunk of it are under way: its waiting chunks are skipped, a late hash result gives only the next hashChunk, a late read failure only schedules, and the receiver's completion is still journaled", stored([SEVEN_CHUNK_ENTRY, THREE_CHUNK_ENTRY]))
    builder.message(resume_page(True, partial=[partial(0, 0, (0, 5)), partial(1, 0, (0, 1))]), "sending", [
        trace("transferResumed"), hash_chunk(0, 0), hash_chunk(0, 1), hash_chunk(0, 2), hash_chunk(0, 3), list_from(0), open_session(1), start_chunk(0, 6)], via="no pause")
    hash_failed(builder, 0, 0, "sourceDeleted", [*unavailable_outputs(builder, 0, "sourceDeleted"), hash_chunk(1, 0)], "with a reason")
    hashed(builder, 0, 1, "sending", [hash_chunk(1, 1)], via="for a done entry")
    read_failed(builder, 0, 6, "sourceUnreadable", [start_chunk(1, 2)], "for a done entry")
    hash_failed(builder, 0, 2, "sourceUnreadable", [], "for a done entry")
    hashed(builder, 0, 3, "sending", via="for a done entry")
    hashed(builder, 1, 0, "sending", [acknowledged(builder, 1, 0)])
    hashed(builder, 1, 1, "sending", [acknowledged(builder, 1, 1)])
    builder.message(completion((0, "sourceDeleted")), "sending", [builder.commit(outcome_record(0, "sourceDeleted")), trace("entryFailed", entryIndex=0, errorCode="sourceDeleted")])
    return [builder]


def completed_while_hashing():
    builder = resumed_sender("sender-completion-skips-the-reported-chunks-that-wait-for-a-hash", "The receiver ends an entry whose reported chunks still wait for their hash: they are skipped, and the next hashChunk is one of another entry", stored([SIX_CHUNK_ENTRY, TWO_CHUNK_ENTRY]))
    builder.message(resume_page(True, partial=[partial(0, 0, (0, 5)), partial(1, 0, (0, 1))]), "sending", [
        trace("transferResumed"), hash_chunk(0, 0), hash_chunk(0, 1), hash_chunk(0, 2), hash_chunk(0, 3), list_from(0), open_session(1)], via="no pause")
    builder.message(completion((0, "permissionDenied")), "sending", [builder.commit(outcome_record(0, "permissionDenied")), trace("entryFailed", entryIndex=0, errorCode="permissionDenied")])
    hashed(builder, 0, 0, "sending", [hash_chunk(1, 0)], via="for a done entry")
    hashed(builder, 0, 1, "sending", [hash_chunk(1, 1)], via="for a done entry")
    return [builder]


def dropped_pages():
    builder = resumed_sender("sender-pages-of-a-lost-session-are-dropped", "The control session is lost after a page that is not the last: the next report starts empty, so its chunk is not reported and is sent", stored([FIRST_ENTRY, SECOND_ENTRY]))
    builder.message(resume_page(False, partial=[partial(0, 0, (0, 0))]), "resuming", [], via="not the last")
    lose_control_alone(builder)
    reconnect_after_accept(builder, first_session=False)
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    return [builder]


def batch_of_an_earlier_session():
    builder = sender_builder("sender-batch-of-an-earlier-session-is-sent-again-before-its-chunks-start", "A batch went out on an earlier session of the same run and the next report has a lower manifestEntryCount: no chunk of its entry starts before the batch is sent again")
    connect_and_offer(builder)
    accept_with_two_streams(builder)
    list_two_entries(builder)
    lose_control_with_a_data_stream(builder)
    reconnect_after_accept(builder, first_session=False)
    builder.message(resume_page(True, count=1), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000)], sessionIdentifier=DATA_ONE, streamIndex=1)
    entries = [listed_entry(FIRST_ENTRY), listed_entry(SECOND_ENTRY)]
    builder.step("manifestEntriesListed", "sending", [
        builder.commit(record("manifestEntriesListed", entries=entries, listingComplete=True)), send(manifest_batch([SECOND_ENTRY])), trace("manifestBatchSent", entryIndex=1, batchEntryCount=1),
        start_chunk(1, 0, DATA_ONE)], entries=entries, listingComplete=True, via="otherwise")
    return [builder]


def restarts_confirmed_by_ranges():
    records = stored([FIRST_ENTRY, SECOND_ENTRY, THIRD_ENTRY], restart_record(0, 1), restart_record(1, 1))
    builder = resumed_sender("sender-pending-restarts-are-confirmed-by-completed-and-failed-ranges", "A completed range and a failed range each confirm the pending restart of their entry", records, [send(restart_message(0, 1)), send(restart_message(1, 1))])
    builder.message(resume_page(True, completed=[(0, 0)], failed=[(1, 1)], count=3), "sending", [
        trace("transferResumed"),
        builder.commit(record("entryRestartConfirmed", entryIndex=0, restartCount=1), record("entryRestartConfirmed", entryIndex=1, restartCount=1), record("entryOutcomeReceived", entryIndex=0, outcome="verified"), record("entryOutcomeReceived", entryIndex=1, outcome="failed")),
        list_from(2), open_session(1), start_chunk(2, 0)], via="no pause")
    return [builder]


def done_entry_builders():
    return [*lost_unavailable(), *late_results(), *completed_while_hashing(), *dropped_pages(), *batch_of_an_earlier_session(), *restarts_confirmed_by_ranges()]
