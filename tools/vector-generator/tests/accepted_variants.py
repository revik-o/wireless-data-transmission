from message_bases import DIGEST
from reliability_builder import CONTROL, DATA_SESSIONS, cancel_timer, close_session, ended, open_session, plain, record, send, start_timer, trace
from reliability_entry_receiver_cases import chunk_started, chunk_verified, disposition, entry_created, lost_control_session, new_control_session, received_batch, reported, restart_applied, resume_requested
from reliability_messages import FIRST_ENTRY, OFFER, SECOND_ENTRY, acknowledgement, cancel, decision, pause, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, accept_automatically, accepted_decision, committed, receiver_builder, retention_started, verified_chunk
from reliability_receiver_flow_cases import chunk_record, ready_with_two_entries
from reliability_receiver_lifecycle_cases import FIRST_RUN_UPTIME, SECOND_CONTROL, restarted_receiver, stored_records
from reliability_sender_cases import chunk, connect_and_offer, sender_builder
from reliability_sender_flow_cases import sending_all_acknowledged, sending_with_chunks_started
from reliability_wait_sender_cases import chunk_sent, directory

DATA_ONE = DATA_SESSIONS[1]
REOPENED_DATA_ONE = "data-1-reopened"
DELETE_UNFINISHED = plain("deletePartFiles", allWithoutOutcome=True)


def variant_builder(**configuration):
    return receiver_builder("receiver-accepted-variant", "A correct variant", **configuration)


def ready():
    return ready_with_two_entries("receiver-accepted-variant", "A correct variant")


def cancelled_record(builder):
    return builder.commit(record("transferEnded", outcome="cancelled", reason="userRequested", decision="accepted"))


def user_cancel(builder, *following):
    final = cancelled_record(builder)
    builder.step("userCommand", "ending", [DELETE_UNFINISHED, final, *following], command="cancel", reason="userRequested")
    return final["commitIdentifier"]


def end_cancelled(builder, commit_identifier, messages=(send(cancel()),)):
    return committed(builder, commit_identifier, "cancelled", [*messages, trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])


def ignored(builder, kind, state, **fields):
    return builder.step(kind, state, [], **fields)


def answered(builder, commit_identifier, state, result="committed"):
    return ignored(builder, "journalCommitted", state, commitIdentifier=commit_identifier, result=result)


def transfer_cancel_with_the_decision_commit_open():
    builder = variant_builder()
    offer = builder.commit(record("offerReceived", offer=OFFER_WITHOUT_TOTAL))
    sent = builder.commit(record("decisionSent", decision=accepted_decision()))
    builder.step("started", "deciding", [offer, trace("offerReceived"), sent], records=[], offer=OFFER_WITHOUT_TOTAL, sessionIdentifier=CONTROL, via="without")
    committed(builder, 1, "deciding")
    final = cancelled_record(builder)
    builder.message(cancel(), "ending", [DELETE_UNFINISHED, final])
    answered(builder, sent["commitIdentifier"], "ending")
    return end_cancelled(builder, final["commitIdentifier"])


def user_cancel_with_the_manifest_commit_open():
    builder = accept_automatically(variant_builder())
    received_batch(builder, [FIRST_ENTRY], True, "receiving", answered=False)
    manifest_commit = builder.commits
    final = user_cancel(builder)
    ignored(builder, "entryCreated", "ending", entryIndex=0, result="created")
    answered(builder, manifest_commit, "ending")
    end_cancelled(builder, final)
    return ignored(builder, "networkChanged", "cancelled")


def new_control_session_while_ending():
    builder = ready()
    builder.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), *retention_started()], sessionIdentifier=CONTROL, reason="peerClosed", via="resuming, receiving or paused")
    final = user_cancel(builder)
    ignored(builder, "sessionOpened", "ending", sessionIdentifier=SECOND_CONTROL, streamIndex=0)
    return end_cancelled(builder, final, messages=())


def inputs_in_a_terminal_state():
    builder = ready()
    verified_chunk(builder, 0)
    builder.step("timerFired", "receiving", [builder.flush(0)], timerName="acknowledgementBatch0")
    final = user_cancel(builder)
    ignored(builder, "filesFlushed", "ending", flushIdentifier=builder.flushes, result="flushed")
    end_cancelled(builder, final)
    chunk_verified(builder, 0, [], "cancelled")
    return ignored(builder, "sessionClosed", "cancelled", sessionIdentifier=CONTROL, reason="peerClosed")


def second_cancel_with_the_commit_in_flight():
    builder = ready()
    final = user_cancel(builder)
    ignored(builder, "userCommand", "ending", command="cancel", reason="userRequested")
    return end_cancelled(builder, final)


def cancel_with_the_retry_commit_in_flight():
    builder = ready()
    final = user_cancel(builder)
    builder.step("journalCommitted", "ending", [start_timer("outcomeRetry", 10000)], commitIdentifier=final, result="storageUnavailable", via="fewer than 90")
    retry = cancelled_record(builder)
    builder.step("timerFired", "ending", [retry], timerName="outcomeRetry")
    ignored(builder, "userCommand", "ending", command="cancel", reason="userRequested")
    return end_cancelled(builder, retry["commitIdentifier"])


def pause_of(builder, side, reason="userRequested"):
    reasons = [reason]
    return [builder.commit(record("pauseChanged", pausedBy=side, reasons=reasons)), trace("transferPaused", pausedBy=side, reason=reason)]


def sender_pause_arrives(builder, outputs=None):
    builder.message(pause(), "paused", pause_of(builder, "sender") if outputs is None else outputs)
    return committed(builder, builder.commits, "paused")


def own_pause_outputs(builder, reasons):
    changed = builder.commit(record("pauseChanged", pausedBy="receiver", reasons=reasons))
    return [changed, send(pause(reasons[-1])), trace("transferPaused", pausedBy="receiver", reason=reasons[-1])]


def paused_with_an_open_batch():
    builder = ready()
    chunk_started(builder, 0, [disposition(0, "write")])
    sender_pause_arrives(builder)
    builder.step("chunkVerified", "paused", [trace("chunkVerified", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048), start_timer("acknowledgementBatch0", 250)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, chunkLength=2048, chunkDigest=DIGEST)
    return builder


def own_pause_on_a_sender_pause_with_an_open_batch():
    builder = paused_with_an_open_batch()
    builder.step("userCommand", "paused", own_pause_outputs(builder, ["userRequested"]), command="pause", reason="userRequested")
    ignored(builder, "userCommand", "paused", command="pause", reason="userRequested", via="the user pause is in force")
    return builder


def repeated_sender_pause_with_an_open_batch():
    builder = paused_with_an_open_batch()
    return sender_pause_arrives(builder, pause_of(builder, "sender"))


def storage_pause_on_a_sender_pause_with_an_open_batch():
    builder = paused_with_an_open_batch()
    builder.step("storageStateChanged", "paused", own_pause_outputs(builder, ["storageUnavailable"]), available=False)
    return builder


def batch_of_a_replaced_session(identifier_of_the_replacement=REOPENED_DATA_ONE):
    builder = ready()
    ignored(builder, "sessionOpened", "receiving", sessionIdentifier=DATA_ONE, streamIndex=1)
    verified_chunk(builder, 1, DATA_ONE, 1, length=4096)
    builder.step("timerFired", "receiving", [builder.flush(1)], timerName="acknowledgementBatch1")
    return builder


def replace_the_data_session(builder):
    builder.step("sessionClosed", "receiving", [trace("sessionClosed", streamIndex=1, reason="peerClosed")], sessionIdentifier=DATA_ONE, reason="peerClosed")
    return ignored(builder, "sessionOpened", "receiving", sessionIdentifier=REOPENED_DATA_ONE, streamIndex=1)


def commit_after_the_session_was_replaced():
    builder = batch_of_a_replaced_session()
    batch = builder.commit(record("chunksVerified", chunks=[chunk_record(1)]))
    builder.step("filesFlushed", "receiving", [batch], flushIdentifier=builder.flushes, result="flushed")
    replace_the_data_session(builder)
    return builder.step("journalCommitted", "receiving", [trace("journalCommitted", chunkCount=1)], commitIdentifier=batch["commitIdentifier"], result="committed")


def failed_flush_after_the_session_was_replaced():
    builder = batch_of_a_replaced_session()
    replace_the_data_session(builder)
    return ignored(builder, "filesFlushed", "receiving", flushIdentifier=builder.flushes, result="writeFailed")


def lost_progress_in_the_stored_records():
    records = stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), record("chunksVerified", chunks=[chunk_record(0)]), record("entryProgressLost", entryIndex=0))
    builder = restarted_receiver("receiver-accepted-variant", "A correct variant", records)
    new_control_session(builder)
    resume_requested(builder)
    reported(builder)
    chunk_started(builder, 0, [disposition(0, "wait", SECOND_CONTROL), plain("createEntry", entryIndex=0)], session=SECOND_CONTROL)
    return entry_created(builder, 0, outputs=[disposition(0, "write", SECOND_CONTROL)])


def restart_while_the_sender_is_away(builder, answered=True):
    lost_control_session(builder)
    new_control_session(builder, answered)
    restart_applied(builder, 0)
    return builder.commits


def flushing_batch():
    builder = ready()
    verified_chunk(builder, 0)
    builder.step("timerFired", "receiving", [builder.flush(0)], timerName="acknowledgementBatch0")
    return builder


def emptied_batch_whose_flush_ends(result):
    builder = flushing_batch()
    committed(builder, restart_while_the_sender_is_away(builder), "waitingForSender")
    return ignored(builder, "filesFlushed", "waitingForSender", flushIdentifier=builder.flushes, result=result)


def emptied_batch_whose_flush_fails_for_the_write():
    return emptied_batch_whose_flush_ends("writeFailed")


def emptied_batch_whose_flush_succeeds():
    return emptied_batch_whose_flush_ends("flushed")


def storage_pause_without_the_sender(builder):
    changed = builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"]))
    return [changed, send(pause("insufficientStorage"), SECOND_CONTROL), trace("transferPaused", pausedBy="receiver", reason="insufficientStorage"), start_timer("freeSpaceCheck", 10000)]


def emptied_batch_whose_flush_fails_for_the_storage():
    builder = flushing_batch()
    committed(builder, restart_while_the_sender_is_away(builder), "waitingForSender")
    return builder.step("filesFlushed", "waitingForSender", storage_pause_without_the_sender(builder), flushIdentifier=builder.flushes, result="insufficientStorage")


def emptied_batch_being_committed():
    builder = flushing_batch()
    batch = builder.commit(record("chunksVerified", chunks=[chunk_record(0)]))
    builder.step("filesFlushed", "receiving", [batch], flushIdentifier=builder.flushes, result="flushed")
    return builder, batch["commitIdentifier"], restart_while_the_sender_is_away(builder, answered=False)


def answer_the_commits_behind_the_batch(builder, restart):
    committed(builder, restart - 1, "waitingForSender")
    return committed(builder, restart, "waitingForSender")


def emptied_batch_whose_commit_succeeds():
    builder, batch, restart = emptied_batch_being_committed()
    builder.step("journalCommitted", "waitingForSender", [trace("journalCommitted", chunkCount=1)], commitIdentifier=batch, result="committed")
    return answer_the_commits_behind_the_batch(builder, restart)


def emptied_batch_whose_commit_fails():
    builder, batch, restart = emptied_batch_being_committed()
    answered(builder, batch, "waitingForSender", "failed")
    return answer_the_commits_behind_the_batch(builder, restart)


def emptied_batch_whose_commit_fails_for_the_storage():
    builder, batch, restart = emptied_batch_being_committed()
    builder.step("journalCommitted", "waitingForSender", storage_pause_without_the_sender(builder), commitIdentifier=batch, result="insufficientStorage")
    return answer_the_commits_behind_the_batch(builder, restart)


def lost_control_session_with_an_emptied_batch():
    builder = ready()
    ignored(builder, "sessionOpened", "receiving", sessionIdentifier=DATA_ONE, streamIndex=1)
    verified_chunk(builder, 0)
    builder.step("timerFired", "receiving", [builder.flush(0)], timerName="acknowledgementBatch0")
    batch = builder.commit(record("chunksVerified", chunks=[chunk_record(0)]))
    builder.step("filesFlushed", "receiving", [batch], flushIdentifier=builder.flushes, result="flushed")
    acknowledged = [send(acknowledgement((0, [(0, 0)]))), trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048)]
    builder.step("journalCommitted", "receiving", [trace("journalCommitted", chunkCount=1), *acknowledged], commitIdentifier=batch["commitIdentifier"], result="committed")
    chunk_started(builder, 0, [disposition(0, "compare")])
    chunk_started(builder, 1, [disposition(1, "write", DATA_ONE)], session=DATA_ONE)
    builder.step("storageStateChanged", "paused", own_pause_outputs(builder, ["storageUnavailable"]), available=False)
    builder.step("chunkVerified", "paused", [start_timer("acknowledgementBatch0", 250)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, chunkLength=2048, chunkDigest=DIGEST)
    builder.step("chunkVerified", "paused", [trace("chunkVerified", entryIndex=1, chunkIndex=0, streamIndex=1, byteCount=4096), start_timer("acknowledgementBatch1", 250)], sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0, chunkLength=4096, chunkDigest=DIGEST)
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[0])], available=True)
    lost = [plain("deletePartFiles", entryIndexes=[0]), builder.commit(record("entryProgressLost", entryIndex=0)), trace("entryRestarted", entryIndex=0, reason="partialDataLost", restartCount=0)]
    lifted = builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[]))
    closed = [close_session(CONTROL), close_session(DATA_ONE), cancel_timer("acknowledgementBatch1"), builder.flush(1)]
    builder.step("partialEntriesChecked", "waitingForSender", [*lost, lifted, *closed, *retention_started()], lostEntryIndexes=[0])
    ignored(builder, "timerFired", "waitingForSender", timerName="acknowledgementBatch0")
    return builder


def sender_paused_by_the_receiver_with_a_late_data_stream():
    builder = connect_and_offer(sender_builder("sender-accepted-variant", "A correct variant"))
    accepted = decision("accepted", 2)
    builder.message(accepted, "sending", [builder.commit(record("decisionReceived", decision=accepted)), trace("decisionReceived", decision="accepted"), open_session(1), plain("listManifestEntries", fromEntryIndex=0)])
    builder.message(pause(), "paused", pause_of(builder, "receiver"))
    builder.step("sessionOpened", "paused", [start_timer("streamProgress1", 30000)], sessionIdentifier=DATA_ONE, streamIndex=1)
    return builder


def sender_pause_on_a_receiver_pause():
    builder = sender_paused_by_the_receiver_with_a_late_data_stream()
    changed = builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"]))
    builder.step("userCommand", "paused", [send(pause()), changed, trace("transferPaused", pausedBy="sender", reason="userRequested")], command="pause")
    return builder


def acknowledgement_that_names_nothing_in_a_pause():
    builder = sender_paused_by_the_receiver_with_a_late_data_stream()
    builder.message(acknowledgement((0, [(0, 0)])), "paused", [])
    return builder


def retry_command_in_a_pause():
    builder = sender_paused_by_the_receiver_with_a_late_data_stream()
    return ignored(builder, "userCommand", "paused", command="retry")


def repeated_own_pause_of_the_sender():
    builder = sender_pause_on_a_receiver_pause()
    return ignored(builder, "userCommand", "paused", command="pause")


def continue_of_the_sender_without_its_own_pause():
    builder = sender_paused_by_the_receiver_with_a_late_data_stream()
    return ignored(builder, "userCommand", "paused", command="continue")


def commit_after_the_session_was_replaced_then_a_chunk_on_the_new_session():
    builder = commit_after_the_session_was_replaced()
    chunk_started(builder, 1, [disposition(1, "compare", REOPENED_DATA_ONE)], session=REOPENED_DATA_ONE)
    builder.step("chunkVerified", "receiving", [start_timer("acknowledgementBatch1", 250)], sessionIdentifier=REOPENED_DATA_ONE, entryIndex=1, chunkIndex=0, chunkLength=4096, chunkDigest=DIGEST)
    traced_chunk = trace("chunkAcknowledged", entryIndex=1, chunkIndex=0, streamIndex=1, byteCount=4096)
    builder.step("timerFired", "receiving", [send(acknowledgement((1, [(0, 0)])), REOPENED_DATA_ONE), traced_chunk], timerName="acknowledgementBatch1")
    return builder


def continue_from_a_sender_without_a_pause():
    builder = ready()
    builder.step("userCommand", "paused", own_pause_outputs(builder, ["userRequested"]), command="pause", reason="userRequested")
    builder.message(simple("transferContinue"), "paused", [])
    return builder


def storage_lift_under_the_user_pause():
    builder = ready()
    builder.step("userCommand", "paused", own_pause_outputs(builder, ["userRequested"]), command="pause", reason="userRequested")
    builder.step("storageStateChanged", "paused", own_pause_outputs(builder, ["userRequested", "storageUnavailable"]), available=False)
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[])], available=True)
    lifted = builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"]))
    builder.step("partialEntriesChecked", "paused", [lifted], lostEntryIndexes=[])
    return builder


def decision_committed_after_the_session_was_lost():
    builder = variant_builder(senderTrust="unknown", automaticAccept=False)
    offer = builder.commit(record("offerReceived", offer=OFFER_WITHOUT_TOTAL))
    builder.step("started", "deciding", [offer, trace("offerReceived"), plain("requestDecision")], records=[], offer=OFFER_WITHOUT_TOTAL, sessionIdentifier=CONTROL, via="otherwise")
    committed(builder, offer["commitIdentifier"], "deciding")
    accepted = accepted_decision(1)
    sent = builder.commit(record("decisionSent", decision=accepted))
    builder.step("decisionMade", "deciding", [sent], decision="accepted", trustSender=False)
    builder.step("sessionClosed", "deciding", [trace("sessionClosed", streamIndex=0, reason="peerClosed")], sessionIdentifier=CONTROL, reason="peerClosed")
    return committed(builder, sent["commitIdentifier"], "waitingForSender", [trace("decisionSent", decision="accepted"), *retention_started()])


def chunk_discarded_on_a_data_session_that_is_replaced():
    builder = ready()
    ignored(builder, "sessionOpened", "receiving", sessionIdentifier=DATA_ONE, streamIndex=1)
    builder.step("storageStateChanged", "paused", own_pause_outputs(builder, ["storageUnavailable"]), available=False)
    builder.step("chunkStarted", "paused", [plain("setChunkDisposition", sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0, disposition="discard")], sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0)
    builder.step("sessionClosed", "paused", [trace("sessionClosed", streamIndex=1, reason="peerClosed")], sessionIdentifier=DATA_ONE, reason="peerClosed")
    ignored(builder, "sessionOpened", "paused", sessionIdentifier=REOPENED_DATA_ONE, streamIndex=1)
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[])], available=True)
    lifted = builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[]))
    builder.step("partialEntriesChecked", "receiving", [lifted, send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")], lostEntryIndexes=[])
    chunk_started(builder, 1, [disposition(1, "write", REOPENED_DATA_ONE)], session=REOPENED_DATA_ONE)
    builder.step("chunkVerified", "receiving", [trace("chunkVerified", entryIndex=1, chunkIndex=0, streamIndex=1, byteCount=4096), start_timer("acknowledgementBatch1", 250)], sessionIdentifier=REOPENED_DATA_ONE, entryIndex=1, chunkIndex=0, chunkLength=4096, chunkDigest=DIGEST)
    return builder


def paused_sender():
    builder = sending_with_chunks_started("sender-accepted-variant", "A correct variant")
    changed = builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"]))
    builder.step("userCommand", "paused", [send(pause()), changed, trace("transferPaused", pausedBy="sender", reason="userRequested")], command="pause", via="from sending")
    return builder


def continue_from_a_receiver_without_a_pause():
    builder = paused_sender()
    builder.message(simple("transferContinue"), "paused", [])
    return builder


def failed_entry_of_the_receiver(builder, entry_index, state="sending"):
    failed = {"entryIndex": entry_index, "outcome": "failed", "errorCode": "sourceDeleted"}
    received = builder.commit(record("entryOutcomeReceived", **failed))
    builder.message(simple("entryCompletionBatch", entries=[failed]), state, [received, trace("entryFailed", entryIndex=entry_index, errorCode="sourceDeleted")])
    return builder


def read_failure_of_a_done_entry():
    builder = sending_with_chunks_started("sender-accepted-variant", "A correct variant")
    failed_entry_of_the_receiver(builder, 1)
    return builder.step("chunkReadFailed", "sending", [], sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0, reason="sourceUnreadable")


def digest_of_a_done_entry():
    builder = sending_all_acknowledged("sender-accepted-variant", "A correct variant")
    failed_entry_of_the_receiver(builder, 0)
    return ignored(builder, "entryDigestComputed", "sending", entryIndex=0, entryDigest=DIGEST)


def start_again_without_a_decision(offer, outputs_of_the_start, **configuration):
    builder = variant_builder(**configuration)
    builder.step("started", "deciding", outputs_of_the_start(builder), records=[record("offerReceived", offer=offer)], uptimeMilliseconds=FIRST_RUN_UPTIME, via="no decision yet")
    return builder


def start_with_an_estimate_and_no_decision():
    return start_again_without_a_decision(OFFER, lambda builder: [plain("checkFreeSpace")])


def start_with_automatic_accept_and_no_decision():
    builder = start_again_without_a_decision(OFFER_WITHOUT_TOTAL, lambda builder: [builder.commit(record("decisionSent", decision=accepted_decision()))])
    return committed(builder, builder.commits, "waitingForSender", [trace("decisionSent", decision="accepted"), *retention_started()])


def failure_of_a_directory():
    builder = accept_automatically(variant_builder())
    received_batch(builder, [directory(0), SECOND_ENTRY], True, "receiving")
    failure = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="pathRejected"))
    builder.step("entryCreated", "receiving", [failure, trace("entryFailed", entryIndex=0, errorCode="pathRejected")], entryIndex=0, result="pathRejected", via="pathRejected")
    return builder


def paused_sender_with_two_chunks_sent():
    builder = sending_with_chunks_started("sender-accepted-variant", "A correct variant")
    chunk_sent(builder, CONTROL, 0, 0, 2048, "sending")
    chunk_sent(builder, DATA_ONE, 1, 1, 4096, "sending")
    builder.message(acknowledgement((0, [(0, 0)])), "sending", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)])), plain("computeEntryDigest", entryIndex=0)])
    changed = builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"]))
    builder.step("userCommand", "paused", [send(pause()), changed, trace("transferPaused", pausedBy="sender", reason="userRequested")], command="pause", via="from sending")
    return builder


def stall_of_a_stream_during_a_pause():
    builder = paused_sender_with_two_chunks_sent()
    builder.step("timerFired", "paused", [close_session(DATA_ONE)], timerName="streamProgress1", via="another stream")
    return builder


def failed_read_during_a_pause():
    builder = sending_with_chunks_started("sender-accepted-variant", "A correct variant")
    changed = builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"]))
    builder.step("userCommand", "paused", [send(pause()), changed, trace("transferPaused", pausedBy="sender", reason="userRequested")], command="pause", via="from sending")
    builder.step("chunkReadFailed", "paused", [start_timer("sourceReadRetry1", 1000)], sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0, reason="sourceUnreadable")
    return builder


def late_comparison_that_differs():
    builder = batch_of_a_replaced_session()
    batch = builder.commit(record("chunksVerified", chunks=[chunk_record(1)]))
    builder.step("filesFlushed", "receiving", [batch], flushIdentifier=builder.flushes, result="flushed")
    chunk_started(builder, 1, [disposition(1, "wait")])
    acknowledged = [send(acknowledgement((1, [(0, 0)])), DATA_ONE), trace("chunkAcknowledged", entryIndex=1, chunkIndex=0, streamIndex=1, byteCount=4096)]
    compared = plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0, disposition="compare")
    builder.step("journalCommitted", "receiving", [trace("journalCommitted", chunkCount=1), *acknowledged, compared], commitIdentifier=batch["commitIdentifier"], result="committed")
    requested = builder.commit(record("entryRestartRequested", entryIndex=1, reason="sourceChanged", restartCount=0))
    builder.step("chunkFailed", "receiving", [requested, send(simple("entryRestartRequest", entryIndex=1, reason="sourceChanged", restartCount=0))], sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0, reason="differsFromVerified")
    return builder


ACCEPTED_VARIANTS = (
    transfer_cancel_with_the_decision_commit_open,
    user_cancel_with_the_manifest_commit_open,
    new_control_session_while_ending,
    inputs_in_a_terminal_state,
    second_cancel_with_the_commit_in_flight,
    cancel_with_the_retry_commit_in_flight,
    own_pause_on_a_sender_pause_with_an_open_batch,
    repeated_sender_pause_with_an_open_batch,
    storage_pause_on_a_sender_pause_with_an_open_batch,
    commit_after_the_session_was_replaced,
    failed_flush_after_the_session_was_replaced,
    lost_progress_in_the_stored_records,
    emptied_batch_whose_flush_fails_for_the_write,
    emptied_batch_whose_flush_succeeds,
    emptied_batch_whose_flush_fails_for_the_storage,
    emptied_batch_whose_commit_succeeds,
    emptied_batch_whose_commit_fails,
    emptied_batch_whose_commit_fails_for_the_storage,
    lost_control_session_with_an_emptied_batch,
    sender_pause_on_a_receiver_pause,
    acknowledgement_that_names_nothing_in_a_pause,
    retry_command_in_a_pause,
    repeated_own_pause_of_the_sender,
    continue_of_the_sender_without_its_own_pause,
    commit_after_the_session_was_replaced_then_a_chunk_on_the_new_session,
    continue_from_a_sender_without_a_pause,
    storage_lift_under_the_user_pause,
    decision_committed_after_the_session_was_lost,
    chunk_discarded_on_a_data_session_that_is_replaced,
    continue_from_a_receiver_without_a_pause,
    read_failure_of_a_done_entry,
    digest_of_a_done_entry,
    start_with_an_estimate_and_no_decision,
    start_with_automatic_accept_and_no_decision,
    failure_of_a_directory,
    stall_of_a_stream_during_a_pause,
    failed_read_during_a_pause,
    late_comparison_that_differs,
)


def added(*outputs):
    return lambda expected: [*expected, *outputs]


def journaled(kind, **fields):
    return {"kind": "commitJournal", "commitIdentifier": 99, "records": [record(kind, **fields)]}


TRACED_COMMIT = trace("journalCommitted", chunkCount=0)
OWN_SENDER_PAUSE = journaled("pauseChanged", pausedBy="sender", reasons=["userRequested"])
ACKNOWLEDGED_ON_THE_REPLACEMENT = send(acknowledgement((1, [(0, 0)])), REOPENED_DATA_ONE)


REJECTED_AFTER_THE_RESTART = (
    send(simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="writeFailed"), SECOND_CONTROL),
    trace("chunkRejected", entryIndex=0, chunkIndex=0, streamIndex=0, reason="writeFailed"))


REFUSED_VARIANTS = (
    (transfer_cancel_with_the_decision_commit_open, "journalCommitted", -2, added(TRACED_COMMIT), r"ignores the input journalCommitted"),
    (user_cancel_with_the_manifest_commit_open, "journalCommitted", -2, added(TRACED_COMMIT), r"ignores the input journalCommitted"),
    (new_control_session_while_ending, "sessionOpened", -1, added(send(cancel(), SECOND_CONTROL)), r"ignores the input sessionOpened"),
    (second_cancel_with_the_commit_in_flight, "userCommand", -1, added(DELETE_UNFINISHED), r"ignores the input userCommand"),
    (repeated_own_pause_of_the_sender, "userCommand", -1, added(send(pause()), OWN_SENDER_PAUSE), r"ignores the input userCommand"),
    (commit_after_the_session_was_replaced, "journalCommitted", -1, added(ACKNOWLEDGED_ON_THE_REPLACEMENT), r"name other chunks than the closed batches"),
    (own_pause_on_a_sender_pause_with_an_open_batch, "userCommand", 0, added(cancel_timer("acknowledgementBatch0")), r"0 table branches fit"),
    (repeated_sender_pause_with_an_open_batch, "controlMessageReceived", -1, added(cancel_timer("acknowledgementBatch0")), r"0 table branches fit"),
    (lost_control_session_with_an_emptied_batch, "partialEntriesChecked", 0, added(cancel_timer("acknowledgementBatch0")), r"0 table branches fit"),
    (emptied_batch_whose_commit_fails, "journalCommitted", -3, added(TRACED_COMMIT), r"0 table branches fit"),
)
