from message_bases import manifest_entry
from reliability_builder import CONTROL, DATA_SESSIONS, cancel_timer, close_session, open_session, plain, record, send, start_timer, trace
from reliability_messages import acknowledgement, decision, listed_entry, manifest_batch
from reliability_sender_cases import chunk, connect_and_offer, sender_builder

CHUNK_BYTES = 8388608
WINDOW_MILLISECONDS = 4000
PROGRESS_MILLISECONDS = 30000
BIG_ENTRY = manifest_entry(0, 0, "big.bin", "file", 100 * CHUNK_BYTES)
FIRST_RATE = 8000000
GAIN_BOUNDARY = FIRST_RATE * 115 // 100
SECOND_BOUNDARY = GAIN_BOUNDARY * 115 // 100


def sender_with_big_entry(identifier, title, agreed):
    builder = sender_builder(identifier, title)
    connect_and_offer(builder)
    accepted = decision("accepted", agreed)
    growing = [start_timer("growthWindow", WINDOW_MILLISECONDS)] if agreed >= 3 else []
    builder.message(accepted, "sending", [builder.commit(record("decisionReceived", decision=accepted)), trace("decisionReceived", decision="accepted"), open_session(1), *growing, plain("listManifestEntries", fromEntryIndex=0)])
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", PROGRESS_MILLISECONDS)], sessionIdentifier=DATA_SESSIONS[1], streamIndex=1)
    builder.step("manifestEntriesListed", "sending", [
        builder.commit(record("manifestEntriesListed", entries=[listed_entry(BIG_ENTRY)], listingComplete=True)), send(manifest_batch([BIG_ENTRY])), trace("manifestBatchSent", entryIndex=0, batchEntryCount=1),
        plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0), plain("startChunk", sessionIdentifier=DATA_SESSIONS[1], entryIndex=0, chunkIndex=1)], entries=[listed_entry(BIG_ENTRY)], listingComplete=True)
    return builder


def fire_stalled_progress_timers(builder):
    growth_due = builder.timer_dues["growthWindow"][1]
    while True:
        due = sorted((due, name) for name, (_, due) in builder.timer_dues.items() if name.startswith("streamProgress") and due < growth_due)
        if not due:
            return
        builder.step("timerFired", "sending", [start_timer(due[0][1], PROGRESS_MILLISECONDS)], timerName=due[0][1])


def window(builder, outputs, written=None, via=None, state="sending"):
    fire_stalled_progress_timers(builder)
    if written is not None:
        builder.step("dataWritten", "sending", [], after=1000, sessionIdentifier=CONTROL, byteCount=written)
    builder.step("timerFired", state, outputs, via=via, timerName="growthWindow")


def restart_window():
    return [start_timer("growthWindow", WINDOW_MILLISECONDS)]


def open_trial(builder, stream, chunk_index):
    builder.step("sessionOpened", "sending", [start_timer(f"streamProgress{stream}", PROGRESS_MILLISECONDS), plain("startChunk", sessionIdentifier=DATA_SESSIONS[stream], entryIndex=0, chunkIndex=chunk_index)], sessionIdentifier=DATA_SESSIONS[stream], streamIndex=stream)


def settle_stream(builder):
    window(builder, restart_window(), via="no longer counts")
    window(builder, restart_window(), written=1000, via="ends the settling")


def growth_opens(builder, stream, written):
    window(builder, [open_session(stream), *restart_window()], written=written, via="a stream index below")


def kept_streams():
    builder = sender_with_big_entry("sender-growth-keeps-both-new-streams", "Growth with four streams: windows discarded by an opened stream and settling windows give no measurement, a rate of exactly 115 percent keeps the stream, and growth ends at the agreed maximum", 4)
    window(builder, restart_window(), via="no longer counts")
    window(builder, restart_window(), written=1000, via="ends the settling")
    growth_opens(builder, 2, FIRST_RATE)
    open_trial(builder, 2, 2)
    settle_stream(builder)
    growth_opens(builder, 3, GAIN_BOUNDARY)
    open_trial(builder, 3, 3)
    settle_stream(builder)
    window(builder, [], written=SECOND_BOUNDARY, via="no stream index is free")
    return [builder]


def rejected_stream():
    builder = sender_with_big_entry("sender-growth-rejects-the-stream-below-115-percent", "A new stream whose rate is one byte per window below 115 percent is rejected: it gets no new chunk and closes gracefully after its last acknowledgement, and growth ends", 3)
    window(builder, restart_window(), via="no longer counts")
    window(builder, restart_window(), written=1000, via="ends the settling")
    growth_opens(builder, 2, FIRST_RATE)
    open_trial(builder, 2, 2)
    settle_stream(builder)
    window(builder, [], written=GAIN_BOUNDARY - 1, via="rejected")
    trial = DATA_SESSIONS[2]
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=2, streamIndex=2, byteCount=CHUNK_BYTES)], sessionIdentifier=trial, **chunk(0, 2), chunkLength=CHUNK_BYTES)
    builder.message(acknowledgement((0, [(2, 2)])), "sending", [
        trace("chunkAcknowledged", entryIndex=0, chunkIndex=2, streamIndex=2, byteCount=CHUNK_BYTES), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 2)])),
        start_timer("streamProgress2", PROGRESS_MILLISECONDS), close_session(trial, "graceful", "completed"), cancel_timer("streamProgress2")], session=trial)
    builder.step("sessionClosed", "sending", [], sessionIdentifier=trial, reason="peerClosed", jitterPermille=0)
    return [builder]


def refused_stream():
    builder = sender_with_big_entry("sender-growth-ends-when-a-session-is-refused", "A transferData session that the receiver refuses ends growth until the next reconnect: the growth window timer is cancelled and the stream stays closed", 4)
    window(builder, restart_window(), via="no longer counts")
    window(builder, restart_window(), written=1000, via="ends the settling")
    growth_opens(builder, 2, FIRST_RATE)
    builder.step("connectFailed", "sending", [trace("sessionClosed", streamIndex=2, reason="refused"), cancel_timer("growthWindow")], streamIndex=2, reason="refused", jitterPermille=0, via="refused")
    return [builder]


def lost_stream_discards_the_window():
    builder = sender_with_big_entry("sender-growth-window-discarded-by-a-lost-stream", "A data stream lost inside a window discards it, and the windows while its reconnect timer runs give no measurement", 4)
    window(builder, restart_window(), via="no longer counts")
    builder.step("sessionClosed", "sending", [trace("sessionClosed", streamIndex=1, reason="peerClosed"), cancel_timer("streamProgress1"), start_timer("streamReconnect1", 1000)], sessionIdentifier=DATA_SESSIONS[1], reason="peerClosed", jitterPermille=200)
    builder.step("timerFired", "sending", [open_session(1)], timerName="streamReconnect1")
    window(builder, restart_window(), written=FIRST_RATE, via="no longer counts")
    return [builder]


def fire_background_timers_before(builder, target):
    while True:
        due = [(timer_due, name) for name, (_, timer_due) in builder.timer_dues.items() if name in ("growthWindow", "sessionStable") and timer_due <= target]
        if not due:
            return
        name = min(due)[1]
        builder.step("timerFired", "sending", restart_window() if name == "growthWindow" else [], via="no longer counts" if name == "growthWindow" else None, timerName=name)


def progressing(builder, kind, outputs, after, **fields):
    target = builder.time + after
    fire_background_timers_before(builder, target)
    if kind == "controlMessageReceived":
        return builder.message(fields.pop("message"), "sending", outputs, after=max(1, target - builder.time), **fields)
    return builder.step(kind, "sending", outputs, after=max(1, target - builder.time), **fields)


def stall_round(builder, control_chunk, next_chunk):
    progressing(builder, "chunkSent", [trace("chunkSent", entryIndex=0, chunkIndex=control_chunk, streamIndex=0, byteCount=CHUNK_BYTES), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=next_chunk)], 9000, sessionIdentifier=CONTROL, **chunk(0, control_chunk), chunkLength=CHUNK_BYTES)
    progressing(builder, "controlMessageReceived", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=control_chunk, streamIndex=0, byteCount=CHUNK_BYTES), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, control_chunk)]))], 1000, message=acknowledgement((0, [(control_chunk, control_chunk)])))


def stall(builder, outputs):
    fire_background_timers_before(builder, builder.timer_dues["streamProgress1"][1])
    builder.step("timerFired", "sending", outputs, timerName="streamProgress1")


def reopen_stream(builder, resend_chunk):
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", PROGRESS_MILLISECONDS), plain("startChunk", sessionIdentifier=DATA_SESSIONS[1], entryIndex=0, chunkIndex=resend_chunk)], sessionIdentifier=DATA_SESSIONS[1], streamIndex=1)


def third_stall():
    builder = sender_with_big_entry("sender-third-stall-in-a-row-retires-the-stream", "A data stream that stalls three times in a row without an acknowledgement is closed and reopened twice, and the third time it stays closed; its chunk moves to the control stream", 2)
    stall_round(builder, 0, 2)
    stall(builder, [close_session(DATA_SESSIONS[1]), open_session(1)])
    reopen_stream(builder, 1)
    stall_round(builder, 2, 3)
    stall(builder, [close_session(DATA_SESSIONS[1]), open_session(1)])
    reopen_stream(builder, 1)
    stall_round(builder, 3, 4)
    stall(builder, [close_session(DATA_SESSIONS[1])])
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=4, streamIndex=0, byteCount=CHUNK_BYTES), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=1)], sessionIdentifier=CONTROL, **chunk(0, 4), chunkLength=CHUNK_BYTES)
    return [builder]


def acknowledgement_resets_the_stalls():
    builder = sender_with_big_entry("sender-an-acknowledgement-resets-the-stalls-in-a-row", "An acknowledgement on the stream sets its stalls in a row back to 0, so the next stall is the first again and the stream is reopened, not retired", 2)
    stall_round(builder, 0, 2)
    stall(builder, [close_session(DATA_SESSIONS[1]), open_session(1)])
    reopen_stream(builder, 1)
    stall_round(builder, 2, 3)
    stall(builder, [close_session(DATA_SESSIONS[1]), open_session(1)])
    reopen_stream(builder, 1)
    data = DATA_SESSIONS[1]
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=1, streamIndex=1, byteCount=CHUNK_BYTES), plain("startChunk", sessionIdentifier=data, entryIndex=0, chunkIndex=4)], after=1000, sessionIdentifier=data, **chunk(0, 1), chunkLength=CHUNK_BYTES)
    builder.message(acknowledgement((0, [(1, 1)])), "sending", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=1, streamIndex=1, byteCount=CHUNK_BYTES), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 1)])), start_timer("streamProgress1", PROGRESS_MILLISECONDS)], session=data, after=1000)
    stall_round(builder, 3, 5)
    stall(builder, [close_session(data), open_session(1)])
    return [builder]


def third_stall_with_growth():
    builder = sender_with_big_entry("sender-third-stall-with-growth-running-cancels-the-growth-window", "While growth is running, the third stall in a row retires the stream and also cancels the growth window timer; the stream that growth opened never connected, so every window before gave no measurement", 4)
    window(builder, restart_window(), via="no longer counts")
    window(builder, restart_window(), written=1000, via="ends the settling")
    growth_opens(builder, 2, FIRST_RATE)
    stall_round(builder, 0, 2)
    stall(builder, [close_session(DATA_SESSIONS[1]), open_session(1)])
    reopen_stream(builder, 1)
    stall_round(builder, 2, 3)
    stall(builder, [close_session(DATA_SESSIONS[1]), open_session(1)])
    reopen_stream(builder, 1)
    stall_round(builder, 3, 4)
    stall(builder, [close_session(DATA_SESSIONS[1]), cancel_timer("growthWindow")])
    return [builder]


def growth_builders():
    return [*kept_streams(), *rejected_stream(), *refused_stream(), *lost_stream_discards_the_window(), *third_stall(), *third_stall_with_growth(), *acknowledgement_resets_the_stalls()]
