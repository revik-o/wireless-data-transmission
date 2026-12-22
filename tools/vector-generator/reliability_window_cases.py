from message_bases import DIGEST, manifest_entry
from reliability_builder import CONTROL, DATA_SESSIONS, cancel_timer, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, acknowledgement, decision, listed_entry, manifest_batch, pause, resume_page, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, accept_automatically, receive_manifest, receiver_builder
from reliability_receiver_lifecycle_cases import FIRST_RUN_UPTIME, stored_records
from reliability_sender_cases import chunk, connect_and_offer, sender_builder
from reliability_sender_flow_cases import restarted_sender, stored_records as sender_stored_records

CHUNK_BYTES = 8388608
DATA_ONE = DATA_SESSIONS[1]
MAXIMUM_BATCH_CHUNKS = 32
WINDOW_FULL_CHUNKS = 4
WINDOW_SHORT_CHUNKS = 64


def one_stream_sender(identifier, title, entries):
    builder = sender_builder(identifier, title)
    connect_and_offer(builder)
    accepted = decision("accepted", 1)
    builder.message(accepted, "sending", [builder.commit(record("decisionReceived", decision=accepted)), trace("decisionReceived", decision="accepted"), plain("listManifestEntries", fromEntryIndex=0)])
    builder.step("manifestEntriesListed", "sending", [
        builder.commit(record("manifestEntriesListed", entries=[listed_entry(entry) for entry in entries], listingComplete=True)), send(manifest_batch(entries)),
        trace("manifestBatchSent", entryIndex=0, batchEntryCount=len(entries)), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=entries[0]["entryIndex"], chunkIndex=0)],
        entries=[listed_entry(entry) for entry in entries], listingComplete=True)
    return builder


def sender_window_cases():
    full = one_stream_sender("sender-window-full-chunks", "A stream holds at most 32 MiB unacknowledged: four chunks of 8 MiB start, the fifth waits for an acknowledgement", [manifest_entry(0, 0, "big.bin", "file", 5 * CHUNK_BYTES)])
    for index in range(WINDOW_FULL_CHUNKS):
        follow = [plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=index + 1)] if index + 1 < WINDOW_FULL_CHUNKS else []
        full.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=index, streamIndex=0, byteCount=CHUNK_BYTES), *follow], sessionIdentifier=CONTROL, **chunk(0, index), chunkLength=CHUNK_BYTES)
    full.message(acknowledgement((0, [(0, 0)])), "sending", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=CHUNK_BYTES), full.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)])), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=4)])
    entries = [manifest_entry(index, min(index, 1), f"f{index}.bin", "file", 1) for index in range(WINDOW_SHORT_CHUNKS + 1)]
    short = one_stream_sender("sender-window-short-chunks", "A stream holds at most 64 unacknowledged chunks: 64 one-byte files start, the 65th waits for an acknowledgement", entries)
    for index in range(WINDOW_SHORT_CHUNKS):
        follow = [plain("startChunk", sessionIdentifier=CONTROL, entryIndex=index + 1, chunkIndex=0)] if index + 1 < WINDOW_SHORT_CHUNKS else []
        short.step("chunkSent", "sending", [trace("chunkSent", entryIndex=index, chunkIndex=0, streamIndex=0, byteCount=1), *follow], sessionIdentifier=CONTROL, **chunk(index, 0), chunkLength=1)
    short.message(acknowledgement((0, [(0, 0)])), "sending", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=1), short.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)])), plain("computeEntryDigest", entryIndex=0), plain("startChunk", sessionIdentifier=CONTROL, entryIndex=WINDOW_SHORT_CHUNKS, chunkIndex=0)])
    return [full, short]


def chunk_steps(builder, entry_index, chunk_index, length, session=CONTROL, stream_index=0, start_batch_timer=False, closes_batch=False, flush_entries=()):
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=session, entryIndex=entry_index, chunkIndex=chunk_index, disposition="write")], sessionIdentifier=session, entryIndex=entry_index, chunkIndex=chunk_index)
    outputs = [trace("chunkVerified", entryIndex=entry_index, chunkIndex=chunk_index, streamIndex=stream_index, byteCount=length)]
    outputs += [start_timer(f"acknowledgementBatch{stream_index}", 250)] if start_batch_timer else []
    outputs += [cancel_timer(f"acknowledgementBatch{stream_index}"), builder.flush(*flush_entries)] if closes_batch else []
    builder.step("chunkVerified", "receiving", outputs, sessionIdentifier=session, entryIndex=entry_index, chunkIndex=chunk_index, chunkLength=length, chunkDigest=DIGEST)


def finish_batch(builder, chunks, session=CONTROL, stream_index=0, length_of=lambda chunk_pair: 1):
    commit_output = builder.commit(record("chunksVerified", chunks=[chunk(entry, index) for entry, index in chunks]))
    builder.step("filesFlushed", "receiving", [commit_output], flushIdentifier=builder.flushes, result="flushed")
    by_entry = {}
    for entry, index in chunks:
        by_entry.setdefault(entry, []).append(index)
    ack = acknowledgement(*[(entry, [(min(indexes), max(indexes))]) for entry, indexes in sorted(by_entry.items())])
    traces = [trace("chunkAcknowledged", entryIndex=entry, chunkIndex=index, streamIndex=stream_index, byteCount=length_of((entry, index))) for entry, index in chunks]
    builder.step("journalCommitted", "receiving", [trace("journalCommitted", chunkCount=len(chunks)), send(ack, session), *traces], commitIdentifier=commit_output["commitIdentifier"], result="committed")


def batch_closing_cases():
    by_bytes = receiver_builder("receiver-batch-closes-at-16-mib", "A batch of 16 MiB of chunk data closes at once, without waiting for the 250 ms timer")
    accept_automatically(by_bytes)
    receive_manifest(by_bytes, [manifest_entry(0, 0, "big.bin", "file", 2 * CHUNK_BYTES)])
    chunk_steps(by_bytes, 0, 0, CHUNK_BYTES, start_batch_timer=True)
    chunk_steps(by_bytes, 0, 1, CHUNK_BYTES, closes_batch=True, flush_entries=(0,))
    finish_batch(by_bytes, [(0, 0), (0, 1)], length_of=lambda pair: CHUNK_BYTES)
    entries = [manifest_entry(index, min(index, 1), f"f{index}.bin", "file", 100) for index in range(MAXIMUM_BATCH_CHUNKS)]
    by_count = receiver_builder("receiver-batch-closes-at-32-chunks", "A batch of 32 chunks closes at once, even when it is far below 16 MiB")
    accept_automatically(by_count)
    receive_manifest(by_count, entries)
    for index in range(MAXIMUM_BATCH_CHUNKS):
        last = index == MAXIMUM_BATCH_CHUNKS - 1
        chunk_steps(by_count, index, 0, 100, start_batch_timer=index == 0, closes_batch=last, flush_entries=tuple(range(MAXIMUM_BATCH_CHUNKS)) if last else ())
    finish_batch(by_count, [(index, 0) for index in range(MAXIMUM_BATCH_CHUNKS)], length_of=lambda pair: 100)
    ended_stream = receiver_builder("receiver-batch-closes-when-its-stream-ends", "A stream that ends closes its batch: the chunks are flushed and journaled, but no acknowledgement is sent on the closed session")
    accept_automatically(ended_stream)
    receive_manifest(ended_stream)
    ended_stream.step("sessionOpened", "receiving", [], sessionIdentifier=DATA_ONE, streamIndex=1, via="otherwise")
    chunk_steps(ended_stream, 1, 0, 4096, session=DATA_ONE, stream_index=1, start_batch_timer=True)
    ended_stream.step("sessionClosed", "receiving", [trace("sessionClosed", streamIndex=1, reason="peerClosed"), cancel_timer("acknowledgementBatch1"), ended_stream.flush(1)], sessionIdentifier=DATA_ONE, reason="peerClosed")
    commit_output = ended_stream.commit(record("chunksVerified", chunks=[chunk(1, 0)]))
    ended_stream.step("filesFlushed", "receiving", [commit_output], flushIdentifier=ended_stream.flushes, result="flushed")
    ended_stream.step("journalCommitted", "receiving", [trace("journalCommitted", chunkCount=1)], commitIdentifier=commit_output["commitIdentifier"], result="committed")
    return [by_bytes, by_count, ended_stream]


def storage_failures_in_a_batch():
    cases = []
    for point in ("flush", "commit"):
        builder = receiver_builder(f"receiver-disk-full-during-a-{point}", f"A full disk during the {'flush' if point == 'flush' else 'journal commit'} of a batch pauses the transfer; the chunks stay unacknowledged")
        accept_automatically(builder)
        receive_manifest(builder)
        chunk_steps(builder, 0, 0, 2048, start_batch_timer=True)
        builder.step("timerFired", "receiving", [builder.flush(0)], timerName="acknowledgementBatch0")
        reason = "insufficientStorage" if point == "flush" else "storageUnavailable"
        pause_outputs = lambda: [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[reason])), send(pause(reason)), trace("transferPaused", pausedBy="receiver", reason=reason)] + ([start_timer("freeSpaceCheck", 10000)] if point == "flush" else [])
        if point == "flush":
            builder.step("filesFlushed", "paused", pause_outputs(), flushIdentifier=builder.flushes, result=reason, via="a batch")
        else:
            commit_output = builder.commit(record("chunksVerified", chunks=[chunk(0, 0)]))
            builder.step("filesFlushed", "receiving", [commit_output], flushIdentifier=builder.flushes, result="flushed")
            builder.step("journalCommitted", "paused", pause_outputs(), commitIdentifier=commit_output["commitIdentifier"], result=reason, via="any other commit")
        cases.append(builder)
    return cases


def pause_survives_restart():
    sender_records = sender_stored_records(record("pauseChanged", pausedBy="sender", reasons=["userRequested"]))
    sender = restarted_sender("sender-pause-survives-a-restart", "A pause in the journal is sent again after the resume request of the restarted sender", sender_records)
    sender.step("sessionOpened", "resuming", [cancel_timer("timedWindow"), start_timer("sessionStable", 60000), send(simple("transferResumeRequest")), send(pause())], sessionIdentifier=CONTROL, streamIndex=0)
    sender.message(resume_page(True), "paused", [trace("transferResumed"), plain("listManifestEntries", fromEntryIndex=0)], via="a pause is in force")
    records = stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), record("pauseChanged", pausedBy="receiver", reasons=["userRequested"]))
    receiver = receiver_builder("receiver-pause-survives-a-restart", "A receiver pause in the journal is sent again before the first resumeState page, and the transfer stays paused")
    receiver.step("started", "waitingForSender", [start_timer("retention", 900000, "uptime"), start_timer("retentionPersist", 60000, "uptime")], records=records, uptimeMilliseconds=FIRST_RUN_UPTIME, via="otherwise")
    receiver.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), receiver.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 1000)
    receiver.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    receiver.step("partialEntriesChecked", "paused", [send(pause()), send(resume_page(count=2)), trace("transferResumed")], lostEntryIndexes=[], via="a pause of either side")
    return [sender, receiver]


def window_builders():
    return [*sender_window_cases(), *batch_closing_cases(), *storage_failures_in_a_batch(), *pause_survives_restart()]
