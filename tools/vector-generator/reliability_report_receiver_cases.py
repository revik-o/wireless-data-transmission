from message_bases import file_item, variant
from reliability_builder import CONTROL, cancel_timer, ended, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, insufficient_storage_decision, pause, resume_page, simple
from reliability_receiver_cases import committed, receiver_builder
from reliability_receiver_lifecycle_cases import FIRST_RUN_UPTIME, restarted_receiver, stored_records

SAFE_INTEGER_MAXIMUM = 2**53 - 1
LARGEST_OFFER = variant("transferOffer", {"itemCount": 1, "items": [file_item(0, "largest.bin", SAFE_INTEGER_MAXIMUM)], "totalBytesEstimate": SAFE_INTEGER_MAXIMUM, "totalEntryCountEstimate": 1})


def required_bytes_stop_at_the_safe_integer_maximum():
    builder = receiver_builder("receiver-decision-insufficient-storage-at-the-safe-integer-maximum", "An offer of 2^53 - 1 bytes: requiredBytes would be 128 MiB larger and is sent as 2^53 - 1", senderTrust="unknown", automaticAccept=False)
    builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=LARGEST_OFFER)), trace("offerReceived"), plain("checkFreeSpace")], records=[], offer=LARGEST_OFFER, sessionIdentifier=CONTROL)
    sent = insufficient_storage_decision(SAFE_INTEGER_MAXIMUM, 1000)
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


def report_receiver_builders():
    return [*required_bytes_stop_at_the_safe_integer_maximum(), *restart_with_a_failed_commit()]
