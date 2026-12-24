from message_bases import manifest_entry
from reliability_builder import CONTROL, cancel_timer, close_session, ended, plain, record, send, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, error_message, listed_entry, manifest_batch, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, accept_automatically, committed, receiver_builder
from reliability_receiver_lifecycle_cases import FIRST_RUN_UPTIME, restarted_receiver, stored_records
from reliability_sender_cases import DATA_ONE, accept_with_two_streams, connect_and_offer, sender_builder
from reliability_sender_flow_cases import MAXIMUM_SAFE_INTEGER
from reliability_sender_restart_cases import CHANGED_MODIFIED, fourth_change

SMALL_BYTES = 4096
LARGE_BYTES = MAXIMUM_SAFE_INTEGER - SMALL_BYTES
MODIFIED = 1766400000000


def failed_with_limit(builder):
    return builder.commit(record("transferEnded", outcome="failed", errorCode="limitExceeded", decision="accepted"))


def restart_applied(builder, entry_index, restart_count, size_bytes):
    message = simple("entryRestart", entryIndex=entry_index, reason="sourceChanged", restartCount=restart_count, sizeBytes=size_bytes)
    outputs = [plain("deletePartFiles", entryIndexes=[entry_index]), builder.commit(record("entryRestartApplied", entryIndex=entry_index, restartCount=restart_count, sizeBytes=size_bytes, modifiedAtEpochMilliseconds=MODIFIED, reason="sourceChanged")), trace("entryRestarted", entryIndex=entry_index, reason="sourceChanged", restartCount=restart_count)]
    builder.message(message, "waitingForSender", outputs, via="a count above")
    return message


def entry_restart_size_cases():
    cases = []
    for identifier, title in (("receiver-entry-restart-past-the-size-limit", "An entryRestart whose new size makes the size sum pass 2^53 - 1 fails the transfer with limitExceeded; the same restart at exactly 2^53 - 1 is applied"), ("receiver-stale-entry-restart-is-ignored-before-the-size-check", "An entryRestart with a count that is not above the entry's changes nothing, even with a size that would pass the limit")):
        entries = (manifest_entry(0, 0, "a.bin", "file", LARGE_BYTES), manifest_entry(1, 1, "b.bin", "file", SMALL_BYTES))
        builder = restarted_receiver(identifier, title, stored_records(OFFER_WITHOUT_TOTAL, entries))
        builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 1000)
        restart_applied(builder, 1, 1, SMALL_BYTES)
        committed(builder, 1, "waitingForSender")
        committed(builder, 2, "waitingForSender")
        cases.append(builder)
    failing, stale = cases
    final = failed_with_limit(failing)
    failing.message(simple("entryRestart", entryIndex=1, reason="sourceChanged", restartCount=2, sizeBytes=SMALL_BYTES + 1), "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], via="the new size passes")
    committed(failing, final["commitIdentifier"], "failed", [send(error_message("limitExceeded")), trace("transferFailed", errorCode="limitExceeded"), ended("failed", "limitExceeded")])
    stale.message(simple("entryRestart", entryIndex=1, reason="sourceChanged", restartCount=1, sizeBytes=MAXIMUM_SAFE_INTEGER), "waitingForSender", [], via="otherwise")
    return cases


def sender_restart_size_cases():
    small = manifest_entry(0, 0, "a.bin", "file", SMALL_BYTES)
    large = manifest_entry(1, 1, "b.bin", "file", LARGE_BYTES)
    builder = sender_builder("sender-restart-past-the-size-limit", "A source change that grows an entry so that the size sum of the listed entries passes 2^53 - 1 fails the transfer with limitExceeded and the same error")
    connect_and_offer(builder)
    accept_with_two_streams(builder)
    builder.step("manifestEntriesListed", "sending", [
        builder.commit(record("manifestEntriesListed", entries=[listed_entry(small), listed_entry(large)], listingComplete=True)), send(manifest_batch([small, large])), trace("manifestBatchSent", entryIndex=0, batchEntryCount=2),
        plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0), plain("startChunk", sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0)], entries=[listed_entry(small), listed_entry(large)], listingComplete=True)
    final = builder.commit(record("transferEnded", outcome="failed", errorCode="limitExceeded"))
    builder.step("chunkReadFailed", "failed", [send(error_message("limitExceeded")), final, close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"), trace("transferFailed", errorCode="limitExceeded"), ended("failed", "limitExceeded")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="sourceChanged", sizeBytes=SMALL_BYTES + 1, modifiedAtEpochMilliseconds=CHANGED_MODIFIED, via="sourceChanged")
    ordered = fourth_change()[0]
    ordered.identifier = "sender-fourth-source-change-with-a-huge-size-is-entryUnavailable"
    ordered.title = "After three restarts a fourth source change is entryUnavailable even when its new size would pass the size limit: the count of restarts is checked first"
    last = ordered.steps[-1]
    last["input"] = {**last["input"], "sizeBytes": MAXIMUM_SAFE_INTEGER}
    return [builder, ordered]


def repeated_batches():
    builder = accept_automatically(receiver_builder("receiver-repeated-manifest-batches-act-on-new-entries-only", "A batch with no new entry and no new completion gives no output; a batch with new entries journals and traces only those; a batch that only completes the manifest traces the next expected index with a count of 0"))
    first = builder.commit(record("manifestEntriesReceived", entries=[FIRST_ENTRY], manifestComplete=False))
    builder.message(manifest_batch([FIRST_ENTRY], False), "receiving", [first, trace("manifestBatchReceived", entryIndex=0, batchEntryCount=1), plain("createEntry", entryIndex=0)], via="otherwise")
    builder.message(manifest_batch([FIRST_ENTRY], False), "receiving", [], via="no new entry")
    second = builder.commit(record("manifestEntriesReceived", entries=[SECOND_ENTRY], manifestComplete=False))
    builder.message(manifest_batch([FIRST_ENTRY, SECOND_ENTRY], False), "receiving", [second, trace("manifestBatchReceived", entryIndex=1, batchEntryCount=1), plain("createEntry", entryIndex=1)], via="otherwise")
    completion = builder.commit(record("manifestEntriesReceived", entries=[], manifestComplete=True))
    builder.message(manifest_batch([FIRST_ENTRY, SECOND_ENTRY], True), "receiving", [completion, trace("manifestBatchReceived", entryIndex=2, batchEntryCount=0)], via="otherwise")
    builder.message(manifest_batch([FIRST_ENTRY, SECOND_ENTRY], True), "receiving", [], via="no new entry")
    builder.message(manifest_batch([], True), "receiving", [], via="no new entry")
    return [builder]


def amended_builders():
    return [*entry_restart_size_cases(), *sender_restart_size_cases(), *repeated_batches()]
