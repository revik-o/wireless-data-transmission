from message_bases import file_item, variant
from protocol_constants import SAFE_INTEGER_MAXIMUM
from reliability_builder import CONTROL, cancel_timer, ended, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, insufficient_storage_decision, pause, resume_page, simple
from reliability_receiver_cases import committed, receiver_builder, verified_chunk
from reliability_receiver_flow_cases import acknowledge_chunks, chunk_record, publish_entry, ready_with_two_entries, settle
from reliability_receiver_lifecycle_cases import FIRST_RUN_UPTIME, restarted_receiver, stored_records

CONTROL_TWO = "control-2"
LARGEST_OFFER = variant("transferOffer", {"itemCount": 1, "items": [file_item(0, "largest.bin", SAFE_INTEGER_MAXIMUM)], "totalBytesEstimate": SAFE_INTEGER_MAXIMUM, "totalEntryCountEstimate": 1})


def required_bytes_stop_at_the_safe_integer_maximum():
    builder = receiver_builder("receiver-decision-insufficient-storage-at-the-safe-integer-maximum", "An offer of 2^53 - 1 bytes: requiredBytes would be 128 MiB larger and is sent as 2^53 - 1", senderTrust="pairing", automaticAccept=False)
    builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=LARGEST_OFFER)), trace("offerReceived"), plain("checkFreeSpace")], records=[], offer=LARGEST_OFFER, sessionIdentifier=CONTROL)
    sent = insufficient_storage_decision(SAFE_INTEGER_MAXIMUM, 1000, 4)
    builder.step("freeSpaceChecked", "deciding", [builder.commit(record("decisionSent", decision=sent), record("transferEnded", outcome="failed", errorCode="insufficientStorage", decision="insufficientStorage"))], availableBytes=1000, via="below")
    committed(builder, 1, "deciding")
    committed(builder, 2, "failed", [send(sent), trace("decisionSent", decision="insufficientStorage"), trace("transferFailed", errorCode="insufficientStorage"), ended("failed", "insufficientStorage")])
    return [builder]


def restart_with_a_failed_commit():
    applied = record("entryRestartApplied", entryIndex=0, restartCount=1, sizeBytes=4096, modifiedAtEpochMilliseconds=1766400000000, reason="sourceChanged")
    builder = restarted_receiver("receiver-restart-whose-commit-failed-is-reported-with-the-count-before", "The commit of a second restart fails for storage: the resumeState reports restart count 1, the committed one, so that the restart stays pending on the sender", stored_records() + [applied])
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 1000)
    committed(builder, 1, "waitingForSender")
    restart = simple("entryRestart", entryIndex=0, reason="sourceChanged", restartCount=2, sizeBytes=8192)
    builder.message(restart, "waitingForSender", [plain("deletePartFiles", entryIndexes=[0]), builder.commit(record("entryRestartApplied", entryIndex=0, restartCount=2, sizeBytes=8192, modifiedAtEpochMilliseconds=1766400000000, reason="sourceChanged")), trace("entryRestarted", entryIndex=0, reason="sourceChanged", restartCount=2)], via="a count above")
    builder.step("journalCommitted", "waitingForSender", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"])), send(pause("insufficientStorage")), trace("transferPaused", pausedBy="receiver", reason="insufficientStorage"), start_timer("freeSpaceCheck", 10000)], commitIdentifier=2, result="insufficientStorage", via="any other commit")
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    page = resume_page(True, partial=[{"entryIndex": 0, "restartCount": 1, "verifiedChunkIndexRanges": []}])
    builder.step("partialEntriesChecked", "paused", [send(pause("insufficientStorage")), send(page), trace("transferResumed")], lostEntryIndexes=[], via="a pause of either side")
    return [builder]


def free_space_at_the_safe_integer_maximum():
    builder = receiver_builder("receiver-free-space-at-the-safe-integer-maximum-covers-the-largest-offer", "requiredBytes of an offer of 2^53 - 1 bytes stops at 2^53 - 1, so a device that reports that much is not judged insufficient", senderTrust="unknown", automaticAccept=False)
    builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=LARGEST_OFFER)), trace("offerReceived"), plain("checkFreeSpace")], records=[], offer=LARGEST_OFFER, sessionIdentifier=CONTROL)
    builder.step("freeSpaceChecked", "deciding", [plain("requestDecision")], availableBytes=SAFE_INTEGER_MAXIMUM, via="otherwise")
    return [builder]


def pause_check_at_the_safe_integer_maximum():
    builder = ready_with_two_entries("receiver-free-space-at-the-safe-integer-maximum-lifts-the-storage-pause", "bytesStillToAllocate of 2^53 - 1 plus the reserve counts as 2^53 - 1, so that much free space lifts the pause")
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    builder.step("chunkFailed", "paused", [*paused_for_storage(builder)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="insufficientStorage", via="insufficientStorage or")
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    builder.step("freeSpaceChecked", "receiving", [
        trace("storageChecked", availableBytes=SAFE_INTEGER_MAXIMUM), builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")],
        availableBytes=SAFE_INTEGER_MAXIMUM, bytesStillToAllocate=SAFE_INTEGER_MAXIMUM, via="at least")
    return [builder]


def paused_for_storage(builder):
    return [
        builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"])), send(pause("insufficientStorage")),
        trace("transferPaused", pausedBy="receiver", reason="insufficientStorage"), start_timer("freeSpaceCheck", 10000)]


def unavailable(entry_index):
    return simple("entryUnavailable", entryIndex=entry_index, reason="sourceDeleted")


def unavailable_that_crosses_an_open_outcome():
    builder = ready_with_two_entries("receiver-entry-unavailable-that-crosses-an-open-outcome-is-ignored", "entryUnavailable arrives while the commit of the entry's verified outcome is open: nothing, and the outcome goes out after the commit")
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    outcome = publish_entry(builder, 0, 2048)
    builder.message(unavailable(0), "receiving", [], via="has an outcome")
    settle(builder, outcome, "receiving", [start_timer("entryBatch", 250)])
    builder.step("timerFired", "receiving", [send(simple("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "verified"}]))], timerName="entryBatch")
    return [builder]


def repeated_unavailable():
    builder = ready_with_two_entries("receiver-repeated-entry-unavailable-is-ignored", "A second entryUnavailable for an entry that already has its outcome changes nothing, before and after the completion went out")
    failure = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="sourceDeleted"))
    builder.message(unavailable(0), "receiving", [trace("entryUnavailable", entryIndex=0, reason="sourceDeleted"), plain("deletePartFiles", entryIndexes=[0]), failure, trace("entryFailed", entryIndex=0, errorCode="sourceDeleted")], via="otherwise")
    builder.message(unavailable(0), "receiving", [], via="has an outcome")
    settle(builder, failure, "receiving", [start_timer("entryBatch", 250)])
    builder.step("timerFired", "receiving", [send(simple("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "failed", "errorCode": "sourceDeleted"}]))], timerName="entryBatch")
    builder.message(unavailable(0), "receiving", [], via="has an outcome")
    return [builder]


def open_outcome_reported_as_partial():
    builder = ready_with_two_entries("receiver-outcome-with-an-open-commit-is-reported-as-partial", "The control session is lost while the commit of an outcome is open: the report lists the entry as partial, not as completed, and the outcome follows in entryCompletionBatch after the commit")
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    outcome = publish_entry(builder, 0, 2048)
    builder.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), start_timer("retention", 900000, "uptime"), start_timer("retentionPersist", 60000, "uptime")], sessionIdentifier=CONTROL, reason="peerClosed")
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1))], sessionIdentifier=CONTROL_TWO, streamIndex=0)
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])], session=CONTROL_TWO)
    page = resume_page(True, partial=[{"entryIndex": 0, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}])
    builder.step("partialEntriesChecked", "receiving", [send(page, CONTROL_TWO), trace("transferResumed")], lostEntryIndexes=[], via="no pause")
    settle(builder, outcome, "receiving", [start_timer("entryBatch", 250)])
    builder.step("timerFired", "receiving", [send(simple("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "verified"}]), CONTROL_TWO)], timerName="entryBatch")
    return [builder]


def open_restarts_reported_with_the_counts_before():
    applied = record("entryRestartApplied", entryIndex=0, restartCount=1, sizeBytes=4096, modifiedAtEpochMilliseconds=1766400000000, reason="sourceChanged")
    verified = record("chunksVerified", chunks=[chunk_record(0), chunk_record(1)])
    builder = restarted_receiver("receiver-restarts-with-open-commits-are-reported-with-the-counts-before", "Two restarts are still being committed when the pages are built: entry 0 is reported with count 1 and no chunk range, and entry 1, whose count before is 0, is not listed", stored_records() + [applied, verified])
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 1000)
    committed(builder, 1, "waitingForSender")
    for entry_index, count in ((0, 2), (1, 1)):
        restart = simple("entryRestart", entryIndex=entry_index, reason="sourceChanged", restartCount=count, sizeBytes=8192)
        builder.message(restart, "waitingForSender", [plain("deletePartFiles", entryIndexes=[entry_index]), builder.commit(record("entryRestartApplied", entryIndex=entry_index, restartCount=count, sizeBytes=8192, modifiedAtEpochMilliseconds=1766400000000, reason="sourceChanged")), trace("entryRestarted", entryIndex=entry_index, reason="sourceChanged", restartCount=count)], via="a count above")
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    page = resume_page(True, partial=[{"entryIndex": 0, "restartCount": 1, "verifiedChunkIndexRanges": []}])
    builder.step("partialEntriesChecked", "receiving", [send(page), trace("transferResumed")], lostEntryIndexes=[], via="no pause")
    committed(builder, 2, "receiving")
    committed(builder, 3, "receiving")
    return [builder]


def report_receiver_builders():
    return [
        *required_bytes_stop_at_the_safe_integer_maximum(), *restart_with_a_failed_commit(), *free_space_at_the_safe_integer_maximum(), *pause_check_at_the_safe_integer_maximum(),
        *unavailable_that_crosses_an_open_outcome(), *repeated_unavailable(), *open_outcome_reported_as_partial(), *open_restarts_reported_with_the_counts_before()]
