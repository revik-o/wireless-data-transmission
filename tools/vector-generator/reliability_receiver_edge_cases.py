from reliability_builder import CONTROL, DATA_SESSIONS, close_session, completed_record, ended, plain, record, send, start_timer, cancel_timer, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, cancel, decision, error_message, manifest_batch, pause, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, committed, receiver_builder, retention_started
from reliability_receiver_flow_cases import ready_with_two_entries, settle
from reliability_receiver_lifecycle_cases import ACCEPTED, stored_records
from reliability_receiver_own_close_cases import CONSUMED_BEFORE_THE_SESSION

DATA_ONE = DATA_SESSIONS[1]
SECOND_CONTROL = "control-2"
RETRY_LIMIT = 90


def fails_with(builder, code):
    final = builder.commit(record("transferEnded", outcome="failed", errorCode=code, decision="accepted"))
    return final, [plain("deletePartFiles", allWithoutOutcome=True), final]


def failing_messages():
    malformed = ready_with_two_entries("receiver-malformed-message-fails-the-transfer", "A malformed message that names the transfer fails it with malformedMessage and the same error")
    final, outputs = fails_with(malformed, "malformedMessage")
    malformed.step("malformedMessageReceived", "ending", outputs, sessionIdentifier=CONTROL)
    settle(malformed, final, "failed", [send(error_message("malformedMessage")), trace("transferFailed", errorCode="malformedMessage"), ended("failed", "malformedMessage")])
    peer_error = ready_with_two_entries("receiver-error-from-the-sender-ends-without-an-answer", "An error with the transfer's identifier ends the transfer without a message: failed with its code")
    final, outputs = fails_with(peer_error, "internalError")
    peer_error.message(error_message("internalError"), "ending", outputs)
    settle(peer_error, final, "failed", [trace("transferFailed", errorCode="internalError"), ended("failed", "internalError")])
    unavailable = ready_with_two_entries("receiver-sender-reports-an-entry-unavailable", "entryUnavailable from the sender fails that entry with the sender's reason")
    failure = unavailable.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="sourceDeleted"))
    unavailable.message(simple("entryUnavailable", entryIndex=0, reason="sourceDeleted"), "receiving", [trace("entryUnavailable", entryIndex=0, reason="sourceDeleted"), plain("deletePartFiles", entryIndexes=[0]), failure, trace("entryFailed", entryIndex=0, errorCode="sourceDeleted")])
    return [malformed, peer_error, unavailable]


def sessions_and_streams():
    builder = receiver_builder("receiver-sessions-newest-wins-and-stream-limits", "A newer control session supersedes the older one, and a data session above the agreed maximum is refused; a data session that opens before the decision is closed", senderTrust="unknown", automaticAccept=False)
    builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=OFFER_WITHOUT_TOTAL)), trace("offerReceived"), plain("requestDecision")], records=[], offer=OFFER_WITHOUT_TOTAL, sessionIdentifier=CONTROL, via="otherwise")
    builder.step("sessionOpened", "deciding", [close_session(CONTROL)], sessionIdentifier=SECOND_CONTROL, streamIndex=0)
    builder.step("sessionOpened", "deciding", [close_session(DATA_ONE)], sessionIdentifier=DATA_ONE, streamIndex=1)
    sent = decision("accepted", 1)
    builder.step("decisionMade", "deciding", [builder.commit(record("decisionSent", decision=sent))], decision="accepted", trustSender=False)
    committed(builder, 1, "deciding")
    committed(builder, 2, "receiving", [send(sent, SECOND_CONTROL), trace("decisionSent", decision="accepted")])
    builder.step("sessionOpened", "receiving", [send(error_message("limitExceeded", False), DATA_ONE), close_session(DATA_ONE, "graceful", "refused")], sessionIdentifier=DATA_ONE, streamIndex=1, via="at or above")
    builder.message(simple("transferResumeRequest"), "receiving", [send(error_message("unexpectedMessage", False), SECOND_CONTROL)], session=SECOND_CONTROL)
    return [builder]


def undecided_receiver(identifier, title):
    builder = receiver_builder(identifier, title, senderTrust="unknown", automaticAccept=False)
    builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=OFFER_WITHOUT_TOTAL)), trace("offerReceived"), plain("requestDecision")], records=[], offer=OFFER_WITHOUT_TOTAL, sessionIdentifier=CONTROL, via="otherwise")
    return builder


def refused_record_then_accepted(builder):
    builder.step("sessionClosed", "deciding", [trace("sessionClosed", streamIndex=0, reason="protocolViolation")], sessionIdentifier=CONTROL, reason="protocolViolation", via="in deciding")
    accepted = decision("accepted", 1)
    builder.step("decisionMade", "deciding", [builder.commit(record("decisionSent", decision=accepted))], decision="accepted", trustSender=False)
    committed(builder, 1, "deciding")
    committed(builder, 2, "waitingForSender", [trace("decisionSent", decision="accepted"), *retention_started()])
    return builder


def refused_record_before_any_batch():
    builder = undecided_receiver("receiver-chunk-before-the-decision-closes-its-session", "A chunk on the control session before the decision is refused by the driver, which ends the session: the machine gets sessionClosed and no chunkStarted, and the accepted decision then sends no message and starts the retention time")
    return refused_record_then_accepted(builder)


def refused_record_after_a_refused_batch():
    builder = undecided_receiver("receiver-chunk-after-a-refused-batch-before-the-decision-closes-its-session", "A manifest batch before the decision is answered with unexpectedMessage and lists nothing, so the driver refuses the chunk behind it and ends the session; after the accepted decision and the repeated offer the same batch lists its entries for the first time")
    builder.message(manifest_batch([FIRST_ENTRY, SECOND_ENTRY]), "deciding", [send(error_message("unexpectedMessage", False))])
    refused_record_then_accepted(builder)
    consumed = builder.commit(record("retentionConsumed", retentionMilliseconds=CONSUMED_BEFORE_THE_SESSION))
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), consumed], sessionIdentifier=SECOND_CONTROL, streamIndex=0, uptimeMilliseconds=builder.time + builder.uptime_offset + CONSUMED_BEFORE_THE_SESSION)
    builder.message(OFFER_WITHOUT_TOTAL, "receiving", [send(decision("accepted", 1), SECOND_CONTROL)], session=SECOND_CONTROL, via="again")
    listing = builder.commit(record("manifestEntriesReceived", entries=[FIRST_ENTRY, SECOND_ENTRY], manifestComplete=True))
    outputs = [listing, trace("manifestBatchReceived", entryIndex=0, batchEntryCount=2), plain("createEntry", entryIndex=0), plain("createEntry", entryIndex=1)]
    builder.message(manifest_batch([FIRST_ENTRY, SECOND_ENTRY]), "receiving", outputs, session=SECOND_CONTROL, via="otherwise")
    return builder


def newest_session_wins():
    builder = ready_with_two_entries("receiver-new-control-session-supersedes-the-old-one", "A new control session closes the older one and waits for the sender's repeated offer, which gets the stored decision")
    builder.step("sessionOpened", "waitingForSender", [close_session(CONTROL)], sessionIdentifier=SECOND_CONTROL, streamIndex=0, via=None)
    builder.message(OFFER_WITHOUT_TOTAL, "receiving", [send(ACCEPTED, SECOND_CONTROL)], session=SECOND_CONTROL, via="again")
    builder.step("sessionOpened", "receiving", [], sessionIdentifier=DATA_ONE, streamIndex=1)
    builder.step("sessionClosed", "receiving", [trace("sessionClosed", streamIndex=1, reason="peerClosed")], sessionIdentifier=DATA_ONE, reason="peerClosed")
    builder.step("networkChanged", "receiving", [trace("networkChanged")])
    return [builder]


def ending_retries():
    records = stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), record("entryOutcomeRecorded", entryIndex=0, outcome="verified", savedRelativePath="a.jpg"), record("entryOutcomeRecorded", entryIndex=1, outcome="verified", savedRelativePath="b.jpg"))
    retries = receiver_builder("receiver-ending-retries-the-commit-90-times", "A transferEnded commit that keeps failing for storage is retried every 10 seconds, 90 times, then the outcome is announced although it was not recorded", senderTrust="pairing")
    commit_output = retries.commit(completed_record(decision="accepted"))
    retries.step("started", "ending", [commit_output], records=records, via="every entry")
    for failed_retries in range(RETRY_LIMIT):
        retries.step("journalCommitted", "ending", [start_timer("outcomeRetry", 10000)], commitIdentifier=commit_output["commitIdentifier"], result="insufficientStorage", via="fewer than 90")
        commit_output = retries.commit(completed_record(decision="accepted"))
        retries.step("timerFired", "ending", [commit_output], timerName="outcomeRetry")
    retries.step("journalCommitted", "completed", [trace("transferCompleted", verifiedEntryCount=2, failedEntryCount=0), ended("completed")], commitIdentifier=commit_output["commitIdentifier"], result="storageUnavailable", via="after the 90th")
    stopped = receiver_builder("receiver-ending-stopped-by-the-user", "The user stops the retries of the transferEnded commit: the outcome is announced as it was, not as a cancel", senderTrust="pairing")
    commit_output = stopped.commit(completed_record(decision="accepted"))
    stopped.step("started", "ending", [commit_output], records=records, via="every entry")
    stopped.step("journalCommitted", "ending", [start_timer("outcomeRetry", 10000)], commitIdentifier=commit_output["commitIdentifier"], result="storageUnavailable", via="fewer than 90")
    stopped.step("userCommand", "completed", [cancel_timer("outcomeRetry"), trace("transferCompleted", verifiedEntryCount=2, failedEntryCount=0), ended("completed")], command="cancel", reason="userRequested")
    return [retries, stopped]


def cancel_after_a_storage_pause():
    builder = ready_with_two_entries("receiver-cancel-after-a-storage-pause-ignores-a-second-cancel-and-the-old-check", "A user cancel during a storage pause: a second cancel and the free space check of that pause give nothing while the transferEnded commit is unanswered, and the cancel is announced after it")
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    paused = builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"]))
    builder.step("chunkFailed", "paused", [paused, send(pause("insufficientStorage")), trace("transferPaused", pausedBy="receiver", reason="insufficientStorage"), start_timer("freeSpaceCheck", 10000)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="insufficientStorage", via="insufficientStorage or")
    committed(builder, paused["commitIdentifier"], "paused")
    final = builder.commit(record("transferEnded", outcome="cancelled", reason="userRequested", decision="accepted"))
    builder.step("userCommand", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], command="cancel", reason="userRequested")
    builder.step("userCommand", "ending", [], command="cancel", reason="userRequested")
    builder.step("timerFired", "ending", [], timerName="freeSpaceCheck")
    committed(builder, final["commitIdentifier"], "cancelled", [send(cancel()), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])
    return builder


def receiver_edge_builders():
    return [*failing_messages(), *sessions_and_streams(), refused_record_before_any_batch(), refused_record_after_a_refused_batch(), *newest_session_wins(), *ending_retries(), cancel_after_a_storage_pause()]
