from message_bases import EPOCH_MILLISECONDS, file_item, variant
from reliability_builder import CONTROL, cancel_timer, close_session, ended, open_session, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, OFFER, SECOND_ENTRY, cancel, completed_message, decision, error_message, insufficient_storage_decision, listed_entry, pause, resume_page, simple
from reliability_sender_cases import DATA_ONE, accept_with_two_streams, chunk, connect_and_offer, list_two_entries, send_and_acknowledge_both, sender_builder

CHANGED_MODIFIED = EPOCH_MILLISECONDS + 60000
MAXIMUM_SAFE_INTEGER = 2**53 - 1
IMAGE_OFFER = variant("transferOffer", {"clipboardContentKind": "image", "itemCount": 1, "items": [file_item(0, "image.png", 1000)], "totalBytesEstimate": 1000, "totalEntryCountEstimate": 1})


def sending_with_chunks_started(identifier, title, **configuration):
    builder = sender_builder(identifier, title, **configuration)
    for stage in (connect_and_offer, accept_with_two_streams, list_two_entries):
        stage(builder)
    return builder


def sending_all_acknowledged(identifier, title):
    builder = sending_with_chunks_started(identifier, title)
    return send_and_acknowledge_both(builder)


def stored_records(*more, accepted=2):
    return [record("offerSent", offer=OFFER), record("decisionReceived", decision=decision("accepted", accepted)), record("manifestEntriesListed", entries=[listed_entry(FIRST_ENTRY), listed_entry(SECOND_ENTRY)], listingComplete=True), *more]


def restarted_sender(identifier, title, records):
    builder = sender_builder(identifier, title)
    builder.step("started", "connecting", [start_timer("timedWindow", 900000), plain("openSession", streamIndex=0)], records=records, via="with records")
    return builder


def reconnect_after_accept(builder, extra_messages=(), first_session=True):
    outputs = [cancel_timer("timedWindow"), start_timer("sessionStable", 60000)]
    outputs += [] if first_session else [trace("reconnectSucceeded")]
    return builder.step("sessionOpened", "resuming", [*outputs, *extra_messages, send(simple("transferResumeRequest"))], sessionIdentifier=CONTROL, streamIndex=0)


def backoff_cases():
    cases = []
    for jitter in (0, 200, 400):
        builder = sender_builder(f"sender-backoff-jitter-{jitter}", f"Reconnect attempts with jitterPermille {jitter}: the delay doubles from 1 second to the 30 second cap, with floor(base * (800 + jitter) / 1000)")
        builder.step("started", "connecting", [builder.commit(record("offerSent", offer=OFFER)), start_timer("timedWindow", 900000), open_session(0)], records=[], offer=OFFER, via="without")
        base = 1000
        for attempt in range(1, 9):
            delay = base * (800 + jitter) // 1000
            builder.step("connectFailed", "connecting", [trace("sessionClosed", streamIndex=0, reason="connectionRefused"), start_timer("reconnect", delay), trace("reconnectScheduled", attempt=attempt, delayMilliseconds=delay)], streamIndex=0, reason="connectionRefused", jitterPermille=jitter)
            builder.step("timerFired", "connecting", [open_session(0)], timerName="reconnect", after=delay)
            base = min(2 * base, 30000)
        cases.append(builder)
    return cases


def refused_decisions():
    cases = []
    for name, code, message in (("declined", "transferDeclined", decision("declined", 1)), ("busy", "busy", decision("busy", 1)), ("insufficientStorage", "insufficientStorage", insufficient_storage_decision(6144 + 134217728, 1000))):
        builder = sender_builder(f"sender-decision-{name}", f"A {name} decision ends the transfer as failed with {code}, without a message")
        connect_and_offer(builder)
        builder.message(message, "failed", [trace("decisionReceived", decision=name), builder.commit(record("transferEnded", outcome="failed", errorCode=code)), close_session(CONTROL, "graceful", "completed"), trace("transferFailed", errorCode=code), ended("failed", code)])
        cases.append(builder)
    return cases


def cancel_cases():
    answered = sending_with_chunks_started("sender-cancel-with-a-session-and-crossing-answer", "A sender cancel waits for the receiver's transferCancel, which is also the crossing case: both end cancelled")
    answered.step("userCommand", "cancelling", [answered.commit(record("cancelRequested", reason="userRequested")), send(cancel()), close_session(DATA_ONE), cancel_timer("streamProgress1"), start_timer("timedWindow", 900000)], command="cancel", reason="userRequested")
    answered.message(cancel(), "cancelled", [answered.commit(record("transferEnded", outcome="cancelled", reason="userRequested")), close_session(CONTROL, "graceful", "completed"), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])
    meets = sending_with_chunks_started("sender-cancel-meets-transferCompleted", "A sender cancel that meets transferCompleted ends completed")
    meets.step("userCommand", "cancelling", [meets.commit(record("cancelRequested", reason="userRequested")), send(cancel()), close_session(DATA_ONE), cancel_timer("streamProgress1"), start_timer("timedWindow", 900000)], command="cancel", reason="userRequested")
    meets.message(completed_message(), "completed", [meets.commit(record("transferEnded", outcome="completed")), close_session(CONTROL, "graceful", "completed"), trace("transferCompleted", verifiedEntryCount=2, failedEntryCount=0), ended("completed")])
    by_receiver = sending_with_chunks_started("sender-receiver-cancels-first", "A transferCancel from the receiver ends the transfer as cancelled without an answer")
    by_receiver.message(cancel(), "cancelled", [by_receiver.commit(record("transferEnded", outcome="cancelled", reason="userRequested")), close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")], via="from the receiver")
    offline = sender_builder("sender-cancel-without-a-session-then-connects", "A cancel without a session is sent first when a control session opens")
    offline.step("started", "connecting", [offline.commit(record("offerSent", offer=OFFER)), start_timer("timedWindow", 900000), open_session(0)], records=[], offer=OFFER, via="without")
    offline.step("userCommand", "connecting", [offline.commit(record("cancelRequested", reason="userRequested"))], command="cancel", reason="userRequested")
    offline.step("sessionOpened", "cancelling", [start_timer("sessionStable", 60000), send(cancel())], sessionIdentifier=CONTROL, streamIndex=0, via="pending cancel")
    offline.message(cancel(), "cancelled", [offline.commit(record("transferEnded", outcome="cancelled", reason="userRequested")), close_session(CONTROL, "graceful", "completed"), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])
    unanswered = sender_builder("sender-cancel-never-reaches-the-receiver", "A cancel that no session carries within the timed window ends cancelled on the sender")
    unanswered.step("started", "connecting", [unanswered.commit(record("offerSent", offer=OFFER)), start_timer("timedWindow", 900000), open_session(0)], records=[], offer=OFFER, via="without")
    unanswered.step("userCommand", "connecting", [unanswered.commit(record("cancelRequested", reason="userRequested"))], command="cancel", reason="userRequested")
    unanswered.step("timerFired", "cancelled", [unanswered.commit(record("transferEnded", outcome="cancelled", reason="userRequested")), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")], timerName="timedWindow", via="pending cancel")
    waiting = sender_builder("sender-waits-for-the-device-and-cancels", "After the timed window the sender waits for the device; a cancel there ends cancelled without a message")
    waiting.step("started", "connecting", [waiting.commit(record("offerSent", offer=OFFER)), start_timer("timedWindow", 900000), open_session(0)], records=[], offer=OFFER, via="without")
    waiting.step("timerFired", "waitingForDevice", [], timerName="timedWindow", via="otherwise")
    waiting.step("userCommand", "cancelled", [waiting.commit(record("transferEnded", outcome="cancelled", reason="userRequested")), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")], command="cancel", reason="userRequested")
    seen = sender_builder("sender-waits-for-the-device-then-sees-it", "Discovery sees the receiver again after the timed window: the backoff and the window start over")
    seen.step("started", "connecting", [seen.commit(record("offerSent", offer=OFFER)), start_timer("timedWindow", 900000), open_session(0)], records=[], offer=OFFER, via="without")
    seen.step("timerFired", "waitingForDevice", [], timerName="timedWindow", via="otherwise")
    seen.step("connectFailed", "waitingForDevice", [trace("sessionClosed", streamIndex=0, reason="unreachable")], streamIndex=0, reason="unreachable", jitterPermille=0)
    seen.step("peerSeen", "connecting", [start_timer("timedWindow", 900000), open_session(0)], via="no attempt")
    running = sender_builder("sender-sees-the-device-while-a-connect-attempt-runs", "Discovery sees the receiver after the timed window while the first connect attempt still runs: the window starts over without a second openSession")
    running.step("started", "connecting", [running.commit(record("offerSent", offer=OFFER)), start_timer("timedWindow", 900000), open_session(0)], records=[], offer=OFFER, via="without")
    running.step("timerFired", "waitingForDevice", [], timerName="timedWindow", via="otherwise")
    running.step("peerSeen", "connecting", [start_timer("timedWindow", 900000)], via="an attempt runs")
    return [answered, meets, by_receiver, offline, unanswered, waiting, seen, running]


def pause_cases():
    first = sending_all_acknowledged("sender-pauses-by-each-side-lifted-in-either-order", "A sender pause and a receiver pause are independent: streams restart only when both are lifted")
    first.step("userCommand", "paused", [send(pause()), first.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"])), trace("transferPaused", pausedBy="sender", reason="userRequested"), close_session(DATA_ONE, "graceful", "completed"), cancel_timer("streamProgress1")], command="pause", via="from sending")
    first.message(pause(), "paused", [first.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"])), trace("transferPaused", pausedBy="receiver", reason="userRequested")])
    first.step("userCommand", "paused", [send(simple("transferContinue")), first.commit(record("pauseChanged", pausedBy="sender", reasons=[])), trace("transferContinued", pausedBy="sender")], command="continue", via="otherwise")
    first.message(simple("transferContinue"), "sending", [first.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), trace("transferContinued", pausedBy="receiver"), open_session(1)], via="no pause is left")
    second = sending_all_acknowledged("sender-pauses-lifted-in-the-other-order", "The receiver lifts its pause first and the sender lifts its own last")
    second.step("userCommand", "paused", [send(pause()), second.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"])), trace("transferPaused", pausedBy="sender", reason="userRequested"), close_session(DATA_ONE, "graceful", "completed"), cancel_timer("streamProgress1")], command="pause", via="from sending")
    second.message(pause(), "paused", [second.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"])), trace("transferPaused", pausedBy="receiver", reason="userRequested")])
    second.message(simple("transferContinue"), "paused", [second.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), trace("transferContinued", pausedBy="receiver")], via="another pause remains")
    second.step("userCommand", "sending", [send(simple("transferContinue")), second.commit(record("pauseChanged", pausedBy="sender", reasons=[])), trace("transferContinued", pausedBy="sender"), open_session(1)], command="continue", via="no pause left")
    storage = sending_with_chunks_started("sender-receiver-storage-pause-resends-after-continue", "A receiver storage pause closes the data stream whose chunks are never acknowledged; after the continue the chunk is sent again")
    storage.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048)], sessionIdentifier=CONTROL, **chunk(0, 0), chunkLength=2048)
    storage.step("chunkSent", "sending", [trace("chunkSent", entryIndex=1, chunkIndex=0, streamIndex=1, byteCount=4096)], sessionIdentifier=DATA_ONE, **chunk(1, 0), chunkLength=4096)
    storage.message(pause("insufficientStorage"), "paused", [storage.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"])), trace("transferPaused", pausedBy="receiver", reason="insufficientStorage"), close_session(DATA_ONE, "graceful", "completed"), cancel_timer("streamProgress1")])
    storage.message(simple("transferContinue"), "sending", [storage.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), trace("transferContinued", pausedBy="receiver"), open_session(1), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)], via="no pause is left")
    return [first, second, storage]


def pause_survives_reconnect():
    builder = sending_all_acknowledged("sender-pause-survives-a-reconnect", "The sender's pause is sent again after the resume request, and the transfer stays paused after the last resumeState page")
    builder.step("userCommand", "paused", [send(pause()), builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"])), trace("transferPaused", pausedBy="sender", reason="userRequested"), close_session(DATA_ONE, "graceful", "completed"), cancel_timer("streamProgress1")], command="pause", via="from sending")
    builder.step("sessionClosed", "connecting", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), cancel_timer("sessionStable"), start_timer("timedWindow", 900000), start_timer("reconnect", 800), trace("reconnectScheduled", attempt=1, delayMilliseconds=800)], sessionIdentifier=CONTROL, reason="peerClosed", jitterPermille=0)
    builder.step("timerFired", "connecting", [open_session(0)], timerName="reconnect")
    reconnect_after_accept(builder, first_session=False)
    builder.steps[-1]["expectedOutputs"].append(send(pause()))
    builder.steps[-1]["state"] = "resuming"
    page = resume_page(True, partial=[{"entryIndex": 0, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}, {"entryIndex": 1, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}])
    builder.message(page, "paused", [trace("transferResumed"), plain("computeEntryDigest", entryIndex=0), plain("computeEntryDigest", entryIndex=1), plain("listManifestEntries", fromEntryIndex=0)], via="a pause is in force")
    return [builder]


def resume_cases():
    acked = [record("chunksAcknowledged", chunks=[chunk(0, 0)])]
    resumed = restarted_sender("sender-restart-resumes-from-the-journal", "A sender that restarts resumes: the receiver's report is the acknowledged set", stored_records(*acked))
    reconnect_after_accept(resumed)
    page = resume_page(True, partial=[{"entryIndex": 0, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}])
    resumed.message(page, "sending", [trace("transferResumed"), plain("computeEntryDigest", entryIndex=0), plain("listManifestEntries", fromEntryIndex=0), open_session(1), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0)], via="no pause")
    lost = restarted_sender("sender-chunk-missing-from-the-report-is-sent-again", "A chunk that the receiver lost is no longer acknowledged and is sent again", stored_records(*acked))
    reconnect_after_accept(lost)
    lost.message(resume_page(True), "sending", [trace("transferResumed"), plain("listManifestEntries", fromEntryIndex=0), open_session(1), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)], via="no pause")
    lost.message(resume_page(False), "sending", [], via="not the last")
    return [resumed, lost]


def lost_connection_and_repeat():
    builder = sender_builder("sender-offer-repeated-after-a-lost-session", "A session lost before the decision: the offer is sent again after the backoff")
    connect_and_offer(builder)
    builder.step("sessionClosed", "connecting", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), cancel_timer("sessionStable"), start_timer("timedWindow", 900000), start_timer("reconnect", 800), trace("reconnectScheduled", attempt=1, delayMilliseconds=800)], sessionIdentifier=CONTROL, reason="peerClosed", jitterPermille=0)
    builder.step("timerFired", "connecting", [open_session(0)], timerName="reconnect")
    builder.step("sessionOpened", "offering", [cancel_timer("timedWindow"), start_timer("sessionStable", 60000), trace("reconnectSucceeded"), send(OFFER), trace("offerSent")], sessionIdentifier=CONTROL, streamIndex=0, via="without a decision")
    return [builder]


def data_stream_cases():
    builder = sending_with_chunks_started("sender-data-stream-lost-and-reopened", "A lost data stream never fails the transfer: it reopens with its own backoff, and a refused session ends growth")
    builder.step("sessionClosed", "sending", [trace("sessionClosed", streamIndex=1, reason="peerClosed"), cancel_timer("streamProgress1"), start_timer("streamReconnect1", 1000)], sessionIdentifier=DATA_ONE, reason="peerClosed", jitterPermille=200)
    builder.step("timerFired", "sending", [open_session(1)], timerName="streamReconnect1")
    builder.step("connectFailed", "sending", [trace("sessionClosed", streamIndex=1, reason="unreachable"), start_timer("streamReconnect1", 2000)], streamIndex=1, reason="unreachable", jitterPermille=200, via="any other")
    builder.step("timerFired", "sending", [open_session(1)], timerName="streamReconnect1")
    builder.step("connectFailed", "sending", [trace("sessionClosed", streamIndex=1, reason="refused")], streamIndex=1, reason="refused", jitterPermille=200, via="refused")
    return [builder]


def error_cases():
    failed = sending_with_chunks_started("sender-error-from-the-receiver-fails-the-transfer", "An error with the transfer's identifier ends the transfer as failed with its code")
    failed.message(error_message("limitExceeded"), "failed", [failed.commit(record("transferEnded", outcome="failed", errorCode="limitExceeded")), close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"), trace("transferFailed", errorCode="limitExceeded"), ended("failed", "limitExceeded")], via="otherwise")
    unknown = sending_with_chunks_started("sender-cancel-answered-with-transferNotFound", "An error transferNotFound while cancelling ends the transfer as cancelled")
    unknown.step("userCommand", "cancelling", [unknown.commit(record("cancelRequested", reason="userRequested")), send(cancel()), close_session(DATA_ONE), cancel_timer("streamProgress1"), start_timer("timedWindow", 900000)], command="cancel", reason="userRequested")
    unknown.message(error_message("transferNotFound"), "cancelled", [unknown.commit(record("transferEnded", outcome="cancelled")), close_session(CONTROL, "graceful", "completed"), trace("transferCancelled"), ended("cancelled")], via="cancelled")
    malformed = sending_with_chunks_started("sender-malformed-message-fails-the-transfer", "A malformed message that names the transfer fails it with malformedMessage and the same error")
    malformed.step("malformedMessageReceived", "failed", [send(error_message("malformedMessage")), malformed.commit(record("transferEnded", outcome="failed", errorCode="malformedMessage")), close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"), trace("transferFailed", errorCode="malformedMessage"), ended("failed", "malformedMessage")], sessionIdentifier=CONTROL)
    return [failed, unknown, malformed]


def sender_flow_builders():
    return [*backoff_cases(), *refused_decisions(), *cancel_cases(), *pause_cases(), *pause_survives_reconnect(), *resume_cases(), *lost_connection_and_repeat(), *data_stream_cases(), *error_cases()]
