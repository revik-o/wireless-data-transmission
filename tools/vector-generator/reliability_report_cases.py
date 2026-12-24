from message_bases import DIGEST, file_item, manifest_entry, variant
from protocol_constants import CHUNK_BYTES, SAFE_INTEGER_MAXIMUM
from reliability_builder import CONTROL, cancel_timer, close_session, ended, open_session, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, decision, error_message, insufficient_storage_decision, listed_entry, resume_page
from reliability_sender_cases import DATA_ONE, chunk, connect_and_offer, sender_builder
from reliability_sender_flow_cases import reconnect_after_accept, restarted_sender
from reliability_sender_restart_cases import CHANGED_MODIFIED, CHANGED_SIZE, restart_message, restart_record

FOUR_CHUNK_ENTRY = manifest_entry(0, 0, "four.bin", "file", 4 * CHUNK_BYTES)
TWO_CHUNK_ENTRY = manifest_entry(1, 1, "two.bin", "file", 2 * CHUNK_BYTES)
SIX_CHUNK_ENTRY = manifest_entry(0, 0, "six.bin", "file", 6 * CHUNK_BYTES)
LONG_FIRST_ENTRY = manifest_entry(0, 0, "two.bin", "file", 2 * CHUNK_BYTES)


def offered_item(entry):
    if entry["entryKind"] == "file":
        return file_item(entry["itemIndex"], entry["relativePath"], entry["sizeBytes"])
    return {"itemIndex": entry["itemIndex"], "displayName": entry["relativePath"], "itemKind": "folder"}


def offer_of(entries):
    items = [offered_item(entry) for entry in entries]
    return variant("transferOffer", {"itemCount": len(items), "items": items, "totalBytesEstimate": sum(entry["sizeBytes"] for entry in entries), "totalEntryCountEstimate": len(entries)})


def stored(entries, *more):
    accepted = record("decisionReceived", decision=decision("accepted", 2))
    listing = record("manifestEntriesListed", entries=[listed_entry(entry) for entry in entries], listingComplete=True)
    return [record("offerSent", offer=offer_of(entries)), accepted, listing, *more]


def resumed_sender(identifier, title, records, extra_messages=()):
    builder = restarted_sender(identifier, title, records)
    return reconnect_after_accept(builder, extra_messages)


def partial(entry_index, restart_count=0, *chunk_ranges):
    return {"entryIndex": entry_index, "restartCount": restart_count, "verifiedChunkIndexRanges": [list(pair) for pair in chunk_ranges]}


def hash_chunk(entry_index, chunk_index):
    return plain("hashChunk", entryIndex=entry_index, chunkIndex=chunk_index)


def start_chunk(entry_index, chunk_index, session=CONTROL):
    return plain("startChunk", sessionIdentifier=session, entryIndex=entry_index, chunkIndex=chunk_index)


def list_from(entry_index):
    return plain("listManifestEntries", fromEntryIndex=entry_index)


def hashed(builder, entry_index, chunk_index, state, outputs=(), via="with a digest"):
    return builder.step("chunkHashed", state, outputs, via, entryIndex=entry_index, chunkIndex=chunk_index, chunkDigest=DIGEST)


def acknowledged(builder, entry_index, chunk_index):
    return builder.commit(record("chunksAcknowledged", chunks=[chunk(entry_index, chunk_index)]))


def lose_control_with_a_data_stream(builder):
    builder.step("sessionClosed", "connecting", [
        trace("sessionClosed", streamIndex=0, reason="peerClosed"), close_session(DATA_ONE), cancel_timer("sessionStable"), cancel_timer("streamProgress1"),
        start_timer("timedWindow", 900000), start_timer("reconnect", 800), trace("reconnectScheduled", attempt=1, delayMilliseconds=800)], sessionIdentifier=CONTROL, reason="peerClosed", jitterPermille=0)
    return builder.step("timerFired", "connecting", [open_session(0)], timerName="reconnect")


def five_hashes():
    journaled = record("chunksAcknowledged", chunks=[chunk(0, 0)])
    builder = resumed_sender("sender-five-reported-chunks-without-a-digest-are-hashed-four-at-a-time", "Five reported chunks have no journaled digest and one has one: four hashChunk in ascending order, and the fifth after the first chunkHashed", stored([FOUR_CHUNK_ENTRY, TWO_CHUNK_ENTRY], journaled))
    builder.message(resume_page(True, partial=[partial(0, 0, (0, 3)), partial(1, 0, (0, 1))]), "sending", [
        trace("transferResumed"), hash_chunk(0, 1), hash_chunk(0, 2), hash_chunk(0, 3), hash_chunk(1, 0), list_from(0), open_session(1)], via="no pause")
    hashed(builder, 0, 1, "sending", [acknowledged(builder, 0, 1), hash_chunk(1, 1)])
    hashed(builder, 0, 2, "sending", [acknowledged(builder, 0, 2)])
    hashed(builder, 0, 3, "sending", [acknowledged(builder, 0, 3), plain("computeEntryDigest", entryIndex=0)])
    hashed(builder, 1, 0, "sending", [acknowledged(builder, 1, 0)])
    hashed(builder, 1, 1, "sending", [acknowledged(builder, 1, 1), plain("computeEntryDigest", entryIndex=1)])
    return [builder]


def failed_hashes():
    builder = resumed_sender("sender-failed-hash-asks-for-the-next-chunk-until-the-control-session-ends", "A hash that fails frees its place for the next reported chunk; a hash that finds a changed source ends the control session, and the sixth chunk is not asked for", stored([SIX_CHUNK_ENTRY]))
    builder.message(resume_page(True, partial=[partial(0, 0, (0, 5))], count=1), "sending", [
        trace("transferResumed"), hash_chunk(0, 0), hash_chunk(0, 1), hash_chunk(0, 2), hash_chunk(0, 3), list_from(0), open_session(1)], via="no pause")
    builder.step("chunkHashed", "sending", [start_timer("sourceReadRetry0", 1000), hash_chunk(0, 4)], via="with a reason", entryIndex=0, chunkIndex=0, reason="sourceUnreadable")
    builder.step("chunkHashed", "connecting", [
        builder.commit(restart_record(0, 1)), trace("entryRestarted", entryIndex=0, reason="sourceChanged", restartCount=1),
        close_session(CONTROL), cancel_timer("sessionStable"), start_timer("timedWindow", 900000), open_session(0)],
        via="with a reason", entryIndex=0, chunkIndex=1, reason="sourceChanged", sizeBytes=CHANGED_SIZE, modifiedAtEpochMilliseconds=CHANGED_MODIFIED)
    hashed(builder, 0, 2, "connecting", via=None)
    return [builder]


def stale_hashes():
    builder = resumed_sender("sender-hash-asked-for-before-a-reconnect-is-ignored", "Results of hashChunk from before a reconnect are ignored, before the report and after a report that no longer lists the chunk", stored([FIRST_ENTRY, SECOND_ENTRY]))
    builder.message(resume_page(True, partial=[partial(0, 0, (0, 0)), partial(1, 0, (0, 0))]), "sending", [
        trace("transferResumed"), hash_chunk(0, 0), hash_chunk(1, 0), list_from(0), open_session(1)], via="no pause")
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000)], sessionIdentifier=DATA_ONE, streamIndex=1)
    lose_control_with_a_data_stream(builder)
    reconnect_after_accept(builder, first_session=False)
    hashed(builder, 1, 0, "resuming", via=None)
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    hashed(builder, 0, 0, "sending", via="not outstanding")
    return [builder]


def known_outcome():
    outcome = record("entryOutcomeReceived", entryIndex=0, outcome="verified")
    builder = resumed_sender("sender-known-outcome-outlasts-a-partial-report", "The journal has the outcome of entry 0 and the report lists it as partial: it is not hashed or sent again", stored([FIRST_ENTRY, SECOND_ENTRY], outcome))
    builder.message(resume_page(True, partial=[partial(0, 0, (0, 0))]), "sending", [trace("transferResumed"), list_from(1), open_session(1), start_chunk(1, 0)], via="no pause")
    return [builder]


def lower_restart_count():
    restarted = restart_record(0, 1)
    builder = resumed_sender("sender-report-with-a-lower-restart-count-acknowledges-nothing", "The receiver reports entry 0 with the restart count before the sender's, with ranges past the new chunk count: nothing of it counts, its chunk is sent and the restart stays pending until a report with the sender's count", stored([LONG_FIRST_ENTRY, SECOND_ENTRY], restarted), [send(restart_message(0, 1))])
    builder.message(resume_page(True, partial=[partial(0, 0, (0, 1))]), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000), start_chunk(1, 0, DATA_ONE)], sessionIdentifier=DATA_ONE, streamIndex=1)
    lose_control_with_a_data_stream(builder)
    reconnect_after_accept(builder, [send(restart_message(0, 1))], first_session=False)
    builder.message(resume_page(True, partial=[partial(0, 1)]), "sending", [
        trace("transferResumed"), builder.commit(record("entryRestartConfirmed", entryIndex=0, restartCount=1)), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    return [builder]


def malformed_report():
    builder = resumed_sender("sender-report-that-fails-the-driver-check-ends-the-transfer", "A page that fails the driver's check in resuming reaches the machine as a malformed message: the transfer fails with malformedMessage", stored([FIRST_ENTRY, SECOND_ENTRY]))
    builder.message(resume_page(False, partial=[partial(0, 0, (0, 0))]), "resuming", [], via="not the last")
    builder.step("malformedMessageReceived", "failed", [
        send(error_message("malformedMessage")), builder.commit(record("transferEnded", outcome="failed", errorCode="malformedMessage")), close_session(CONTROL, "graceful", "completed"),
        trace("transferFailed", errorCode="malformedMessage"), ended("failed", "malformedMessage")], sessionIdentifier=CONTROL)
    return [builder]


def decision_at_the_largest_size():
    offer = offer_of([manifest_entry(0, 0, "largest.bin", "file", SAFE_INTEGER_MAXIMUM)])
    builder = sender_builder("sender-decision-insufficientStorage-at-the-safe-integer-maximum", "An offer of 2^53 - 1 bytes is answered with requiredBytes 2^53 - 1: the transfer fails with insufficientStorage, without a message")
    connect_and_offer(builder, offer)
    builder.message(insufficient_storage_decision(SAFE_INTEGER_MAXIMUM, 1000), "failed", [
        trace("decisionReceived", decision="insufficientStorage"), builder.commit(record("transferEnded", outcome="failed", errorCode="insufficientStorage")),
        close_session(CONTROL, "graceful", "completed"), trace("transferFailed", errorCode="insufficientStorage"), ended("failed", "insufficientStorage")])
    return [builder]


def report_builders():
    return [*five_hashes(), *failed_hashes(), *stale_hashes(), *known_outcome(), *lower_restart_count(), *malformed_report(), *decision_at_the_largest_size()]
