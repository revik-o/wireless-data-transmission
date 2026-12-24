from message_bases import DIGEST
from reliability_builder import CONTROL, cancel_timer, close_session, ended, open_session, plain, record, send, start_timer, trace
from reliability_messages import OFFER, acknowledgement, completion, error_message, pause, resume_page, simple
from reliability_receiver_cases import committed
from reliability_sender_cases import DATA_ONE, chunk, connect_and_offer, sender_builder
from reliability_sender_flow_cases import reconnect_after_accept, restarted_sender, sending_with_chunks_started, stored_records

ACKNOWLEDGED = [record("chunksAcknowledged", chunks=[chunk(0, 0)])]
FIRST_PARTIAL = {"entryIndex": 0, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}


def network_and_commands():
    builder = sender_builder("sender-network-change-and-commands-before-a-decision", "A network change reconnects at once; a pause or continue before a decision does nothing")
    builder.step("started", "connecting", [builder.commit(record("offerSent", offer=OFFER)), start_timer("timedWindow", 900000), open_session(0)], records=[], offer=OFFER, via="without")
    builder.step("connectFailed", "connecting", [trace("sessionClosed", streamIndex=0, reason="unreachable"), start_timer("reconnect", 800), trace("reconnectScheduled", attempt=1, delayMilliseconds=800)], streamIndex=0, reason="unreachable", jitterPermille=0)
    builder.step("networkChanged", "connecting", [trace("networkChanged"), cancel_timer("reconnect"), open_session(0)], via="no connect attempt")
    builder.step("userCommand", "connecting", [], command="pause", via="before a decision")
    builder.step("sessionOpened", "offering", [cancel_timer("timedWindow"), start_timer("sessionStable", 60000), send(OFFER), trace("offerSent")], sessionIdentifier=CONTROL, streamIndex=0, via="without a decision")
    builder.step("userCommand", "offering", [], command="continue", via="before a decision")
    builder.step("timerFired", "offering", [], timerName="sessionStable")
    builder.step("networkChanged", "offering", [trace("networkChanged")])
    return [builder]


def messages_that_need_a_decision():
    builder = sender_builder("sender-messages-that-need-a-decision-in-offering", "In offering, a message that needs an accepted transfer is answered with unexpectedMessage and changes nothing")
    connect_and_offer(builder)
    for message in (acknowledgement((0, [(0, 0)])), simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="digestMismatch"), completion((0, "verified")), simple("entryRestartRequest", entryIndex=0, reason="sourceChanged"), pause(), simple("transferContinue"), resume_page(False), resume_page(True)):
        builder.message(message, "offering", [send(error_message("unexpectedMessage", False))])
    return [builder]


def waiting_with_failed_attempt():
    builder = sender_builder("sender-attempt-fails-while-waiting-for-the-device", "A connect attempt that ends after the timed window only leaves a trace line")
    builder.step("started", "connecting", [builder.commit(record("offerSent", offer=OFFER)), start_timer("timedWindow", 900000), open_session(0)], records=[], offer=OFFER, via="without")
    builder.step("timerFired", "waitingForDevice", [], timerName="timedWindow", via="otherwise")
    builder.step("connectFailed", "waitingForDevice", [trace("sessionClosed", streamIndex=0, reason="unreachable")], streamIndex=0, reason="unreachable", jitterPermille=0)
    return [builder]


def paged_resume_with_receiver_pause():
    builder = restarted_sender("sender-resume-pages-and-a-receiver-pause-in-force", "The sender waits for the last resumeState page; a receiver pause that arrives meanwhile keeps the transfer paused afterwards", stored_records(*ACKNOWLEDGED))
    reconnect_after_accept(builder)
    builder.message(resume_page(False, partial=[FIRST_PARTIAL]), "resuming", [], via="not the last")
    builder.message(pause("userRequested"), "resuming", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"])), trace("transferPaused", pausedBy="receiver", reason="userRequested")])
    builder.message(simple("transferContinue"), "resuming", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), trace("transferContinued", pausedBy="receiver")], via="a receiver pause is in force")
    builder.message(simple("transferContinue"), "resuming", [], via="no receiver pause")
    builder.message(pause("userRequested"), "resuming", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"])), trace("transferPaused", pausedBy="receiver", reason="userRequested")])
    builder.message(resume_page(True, completed=[(1, 1)]), "paused", [trace("transferResumed"), builder.commit(record("entryOutcomeReceived", entryIndex=1, outcome="verified")), plain("computeEntryDigest", entryIndex=0), plain("listManifestEntries", fromEntryIndex=0)], via="a pause is in force")
    return [builder]


def hashes_unjournaled_chunk():
    builder = restarted_sender("sender-hashes-a-chunk-that-the-receiver-verified", "A chunk that the receiver reports verified but the sender never journaled is hashed again without being sent", stored_records())
    reconnect_after_accept(builder)
    builder.message(resume_page(True, partial=[FIRST_PARTIAL]), "sending", [trace("transferResumed"), plain("hashChunk", entryIndex=0, chunkIndex=0), plain("listManifestEntries", fromEntryIndex=0), open_session(1), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0)], via="no pause")
    builder.step("chunkHashed", "sending", [builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)])), plain("computeEntryDigest", entryIndex=0)], entryIndex=0, chunkIndex=0, chunkDigest=DIGEST, via="with a digest")
    return [builder]


def chunk_rejection():
    builder = sending_with_chunks_started("sender-chunk-rejection-sends-the-chunk-again", "A chunkRejection puts the chunk back into the re-send queue and the free stream sends it again; writes to the socket are only counted")
    builder.step("dataWritten", "sending", [], sessionIdentifier=CONTROL, byteCount=2048)
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048)], sessionIdentifier=CONTROL, **chunk(0, 0), chunkLength=2048)
    builder.message(simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="digestMismatch"), "sending", [trace("chunkRejected", entryIndex=0, chunkIndex=0, streamIndex=0, reason="digestMismatch"), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)])
    return [builder]


def timers_and_streams():
    builder = sending_with_chunks_started("sender-stalled-data-stream-is-closed-and-reopened", "A data stream without an acknowledgement for 30 seconds while another stream progresses is closed and opened again; its chunks go to the re-send queue")
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048)], sessionIdentifier=CONTROL, **chunk(0, 0), chunkLength=2048)
    builder.step("timerFired", "sending", [start_timer("streamProgress1", 30000)], timerName="streamProgress1", via="otherwise")
    builder.message(acknowledgement((0, [(0, 0)])), "sending", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)])), plain("computeEntryDigest", entryIndex=0)])
    builder.step("timerFired", "sending", [], timerName="sessionStable")
    builder.step("timerFired", "sending", [close_session(DATA_ONE), open_session(1), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0)], timerName="streamProgress1", via="another stream")
    for commit_identifier in range(1, builder.commits):
        committed(builder, commit_identifier, "sending")
    builder.step("journalCommitted", "sending", [trace("journalCommitted", chunkCount=1)], commitIdentifier=builder.commits, result="committed")
    builder.step("networkChanged", "sending", [trace("networkChanged")])
    return [builder]


def commit_failure():
    builder = sending_with_chunks_started("sender-journal-commit-failure-fails-the-transfer", "A commit that is not committed fails the transfer with internalError and the same error")
    committed(builder, 1, "sending")
    builder.step("journalCommitted", "failed", [send(error_message("internalError")), builder.commit(record("transferEnded", outcome="failed", errorCode="internalError")), close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"), trace("transferFailed", errorCode="internalError"), ended("failed", "internalError")], commitIdentifier=2, result="failed")
    return [builder]


def paused_stream_reconnect():
    builder = sending_with_chunks_started("sender-no-stream-opens-during-a-pause", "A stream reconnect timer that fires during a pause opens nothing; the streams reopen when the last pause lifts")
    builder.step("sessionClosed", "sending", [trace("sessionClosed", streamIndex=1, reason="peerClosed"), cancel_timer("streamProgress1"), start_timer("streamReconnect1", 1000)], sessionIdentifier=DATA_ONE, reason="peerClosed", jitterPermille=200)
    builder.step("userCommand", "paused", [send(pause()), builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"])), trace("transferPaused", pausedBy="sender", reason="userRequested")], command="pause", via="from sending")
    builder.step("timerFired", "paused", [], timerName="streamReconnect1")
    builder.step("userCommand", "sending", [send(simple("transferContinue")), builder.commit(record("pauseChanged", pausedBy="sender", reasons=[])), trace("transferContinued", pausedBy="sender"), open_session(1)], command="continue", via="no pause left")
    return [builder]


def sender_edge_builders():
    return [*network_and_commands(), *messages_that_need_a_decision(), *waiting_with_failed_attempt(), *paged_resume_with_receiver_pause(), *hashes_unjournaled_chunk(), *chunk_rejection(), *timers_and_streams(), *commit_failure(), *paused_stream_reconnect()]
