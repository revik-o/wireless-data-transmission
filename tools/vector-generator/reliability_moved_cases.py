from message_bases import manifest_entry
from reliability_builder import CONTROL, SECOND_DATA, cancel_timer, plain, record, send, start_timer, trace
from reliability_messages import SECOND_ENTRY, acknowledgement, pause, resume_page, simple
from reliability_receiver_cases import verified_chunk
from reliability_receiver_edge_cases import SECOND_CONTROL
from reliability_receiver_flow_cases import acknowledge_chunks, ready_with_two_entries
from reliability_sender_flow_cases import reconnect_after_accept, restarted_sender, stored_records
from reliability_sender_cases import DATA_ONE, accept_with_two_streams, chunk, connect_and_offer, sender_builder
from reliability_sender_restart_cases import CHANGED_MODIFIED, CHANGED_SIZE, restart_message, restart_outputs
from reliability_messages import listed_entry, manifest_batch

CHUNK_BYTES = 8388608
TWO_CHUNK_ENTRY = manifest_entry(0, 0, "two.bin", "file", 2 * CHUNK_BYTES)


def storage_returns_without_lost_progress():
    builder = ready_with_two_entries("receiver-lost-storage-returns-without-lost-progress", "Storage returns and no partial entry lost progress: the receiver lifts its pause and sends transferContinue on the same session")
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    builder.step("storageStateChanged", "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["storageUnavailable"])), send(pause("storageUnavailable")), trace("transferPaused", pausedBy="receiver", reason="storageUnavailable")], available=False, via="false")
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[0])], available=True, via="true")
    builder.step("partialEntriesChecked", "receiving", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")], lostEntryIndexes=[], via="no entry")
    return [builder]


def receiver_pause_survives_a_reconnect():
    builder = ready_with_two_entries("receiver-pause-survives-a-reconnect", "A receiver pause stays in force when the control session is lost and the sender reconnects: the pause is sent again before the first resumeState page and the transfer resumes paused")
    builder.step("userCommand", "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"])), send(pause()), trace("transferPaused", pausedBy="receiver", reason="userRequested")], command="pause")
    builder.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), start_timer("retention", 900000, "uptime"), start_timer("retentionPersist", 60000, "uptime")], sessionIdentifier=CONTROL, reason="peerClosed", via="in resuming, receiving")
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=5000))], sessionIdentifier=SECOND_CONTROL, streamIndex=0, after=5000)
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])], session=SECOND_CONTROL)
    builder.step("partialEntriesChecked", "paused", [send(pause(), SECOND_CONTROL), send(resume_page(count=2), SECOND_CONTROL), trace("transferResumed")], lostEntryIndexes=[], via="a pause of either side")
    builder.step("userCommand", "receiving", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue"), SECOND_CONTROL), trace("transferContinued", pausedBy="receiver")], command="continue")
    return [builder]


def two_chunk_sender(identifier, title):
    builder = sender_builder(identifier, title)
    connect_and_offer(builder)
    accept_with_two_streams(builder)
    builder.step("manifestEntriesListed", "sending", [
        builder.commit(record("manifestEntriesListed", entries=[listed_entry(TWO_CHUNK_ENTRY)], listingComplete=True)), send(manifest_batch([TWO_CHUNK_ENTRY])), trace("manifestBatchSent", entryIndex=0, batchEntryCount=1),
        plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0), plain("startChunk", sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=1)], entries=[listed_entry(TWO_CHUNK_ENTRY)], listingComplete=True)
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=CHUNK_BYTES)], sessionIdentifier=CONTROL, **chunk(0, 0), chunkLength=CHUNK_BYTES)
    builder.message(acknowledgement((0, [(0, 0)])), "sending", [trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=CHUNK_BYTES), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)]))])
    return builder


def restart_after_the_last_chunk(builder):
    builder.step("chunkReadFailed", "connecting", restart_outputs(builder, 0, 1, "sourceChanged", ["streamProgress1"]), sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=1, reason="sourceChanged", sizeBytes=CHANGED_SIZE, modifiedAtEpochMilliseconds=CHANGED_MODIFIED, via="sourceChanged")
    return builder


def source_change_after_the_last_chunk():
    builder = restart_after_the_last_chunk(two_chunk_sender("sender-source-changed-after-the-last-chunk-restarts-the-entry", "A source that changes while the last chunk is read, after the entry's other chunk was acknowledged, restarts the entry from chunk 0"))
    old = restart_after_the_last_chunk(two_chunk_sender("sender-old-entry-chunks-and-acknowledgements-on-a-superseded-session-are-ignored", "Chunks and acknowledgements of the entry that arrive on a session that a restart closed are ignored, while the restart is pending, after the new control session opens and after the new data session opens"))
    old.step("chunkSent", "connecting", [], sessionIdentifier=CONTROL, **chunk(0, 1), chunkLength=CHUNK_BYTES)
    old.message(acknowledgement((0, [(1, 1)])), "connecting", [], session=DATA_ONE)
    old.step("sessionOpened", "resuming", [cancel_timer("timedWindow"), start_timer("sessionStable", 60000), trace("reconnectSucceeded"), send(restart_message(0, 1), SECOND_CONTROL), send(simple("transferResumeRequest"), SECOND_CONTROL)], sessionIdentifier=SECOND_CONTROL, streamIndex=0)
    old.message(acknowledgement((0, [(1, 1)])), "resuming", [], session=CONTROL)
    old.message(resume_page(True, partial=[{"entryIndex": 0, "restartCount": 1, "verifiedChunkIndexRanges": []}], count=1), "sending", [trace("transferResumed"), old.commit(record("entryRestartConfirmed", entryIndex=0, restartCount=1)), plain("listManifestEntries", fromEntryIndex=0), plain("openSession", streamIndex=1), plain("startChunk", sessionIdentifier=SECOND_CONTROL, entryIndex=0, chunkIndex=0)], session=SECOND_CONTROL, via="no pause")
    old.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000)], sessionIdentifier=SECOND_DATA, streamIndex=1)
    old.message(acknowledgement((0, [(1, 1)])), "sending", [], session=DATA_ONE)
    old.step("chunkSent", "sending", [], sessionIdentifier=CONTROL, **chunk(0, 0), chunkLength=CHUNK_BYTES)
    return [builder, old]


def manifest_listed_from_the_lowest_open_entry():
    acknowledged = [record("chunksAcknowledged", chunks=[chunk(0, 0)])]
    builder = restarted_sender("sender-resume-lists-the-manifest-from-the-lowest-entry-without-an-outcome", "The receiver reports entry 0 completed: after the last resumeState page the sender lists its manifest from the lowest entry index without an outcome, which is 1, not from 0; entry 1 is at the report's manifestEntryCount, so its chunk waits for its batch", stored_records(*acknowledged))
    reconnect_after_accept(builder)
    page = resume_page(True, completed=[(0, 0)], count=1)
    builder.message(page, "sending", [trace("transferResumed"), builder.commit(record("entryOutcomeReceived", entryIndex=0, outcome="verified")), plain("listManifestEntries", fromEntryIndex=1), plain("openSession", streamIndex=1)], via="no pause")
    builder.step("manifestEntriesListed", "sending", [
        builder.commit(record("manifestEntriesListed", entries=[listed_entry(SECOND_ENTRY)], listingComplete=True)), send(manifest_batch([SECOND_ENTRY])), trace("manifestBatchSent", entryIndex=1, batchEntryCount=1),
        plain("startChunk", sessionIdentifier=CONTROL, entryIndex=1, chunkIndex=0)], entries=[listed_entry(SECOND_ENTRY)], listingComplete=True, via="otherwise")
    return [builder]


def moved_builders():
    return [*storage_returns_without_lost_progress(), *receiver_pause_survives_a_reconnect(), *source_change_after_the_last_chunk(), *manifest_listed_from_the_lowest_open_entry()]
