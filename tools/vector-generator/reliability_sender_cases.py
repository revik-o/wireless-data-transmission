from message_bases import DIGEST
from reliability_builder import CONTROL, DATA_SESSIONS, SequenceBuilder, cancel_timer, close_session, ended, open_session, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, OFFER, SECOND_ENTRY, acknowledgement, completed_message, completion, decision, entry_ends, listed_entry, manifest_batch

SENDER_CONFIGURATION = {"maximumParallelStreams": 4, "timedWindowMilliseconds": 900000}
DATA_ONE = DATA_SESSIONS[1]


def chunk(entry_index, chunk_index, digest=DIGEST):
    return {"entryIndex": entry_index, "chunkIndex": chunk_index, "chunkDigest": digest}


def sender_builder(identifier, title, **configuration):
    return SequenceBuilder(identifier, "sender", title, {**SENDER_CONFIGURATION, **configuration})


def connect_and_offer(builder, offer=OFFER):
    builder.step("started", "connecting", [builder.commit(record("offerSent", offer=offer)), start_timer("timedWindow", 900000), open_session(0)], via="without", records=[], offer=offer)
    builder.step("sessionOpened", "offering", [cancel_timer("timedWindow"), start_timer("sessionStable", 60000), send(offer), trace("offerSent")], sessionIdentifier=CONTROL, streamIndex=0)
    return builder


def accept_with_two_streams(builder):
    accepted = decision("accepted", 2)
    builder.message(accepted, "sending", [builder.commit(record("decisionReceived", decision=accepted)), trace("decisionReceived", decision="accepted"), open_session(1), plain("listManifestEntries", fromEntryIndex=0)])
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000)], sessionIdentifier=DATA_ONE, streamIndex=1)
    return builder


def list_two_entries(builder):
    entries = [FIRST_ENTRY, SECOND_ENTRY]
    builder.step("manifestEntriesListed", "sending", [
        builder.commit(record("manifestEntriesListed", entries=[listed_entry(entry) for entry in entries], listingComplete=True)),
        send(manifest_batch(entries)), trace("manifestBatchSent", entryIndex=0, batchEntryCount=2),
        plain("startChunk", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0), plain("startChunk", sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0),
    ], entries=[listed_entry(entry) for entry in entries], listingComplete=True)
    return builder


def send_and_acknowledge_both(builder):
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048)], sessionIdentifier=CONTROL, **chunk(0, 0), chunkLength=2048)
    builder.step("chunkSent", "sending", [trace("chunkSent", entryIndex=1, chunkIndex=0, streamIndex=1, byteCount=4096)], sessionIdentifier=DATA_ONE, **chunk(1, 0), chunkLength=4096)
    builder.message(acknowledgement((0, [(0, 0)])), "sending", [
        trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048), builder.commit(record("chunksAcknowledged", chunks=[chunk(0, 0)])),
        plain("computeEntryDigest", entryIndex=0)])
    builder.message(acknowledgement((1, [(0, 0)])), "sending", [
        trace("chunkAcknowledged", entryIndex=1, chunkIndex=0, streamIndex=1, byteCount=4096), builder.commit(record("chunksAcknowledged", chunks=[chunk(1, 0)])),
        start_timer("streamProgress1", 30000), plain("computeEntryDigest", entryIndex=1)], session=DATA_ONE)
    return builder


def end_both_entries(builder):
    builder.step("entryDigestComputed", "sending", [start_timer("entryBatch", 250)], entryIndex=0, entryDigest=DIGEST)
    builder.step("entryDigestComputed", "sending", [], via="fewer", entryIndex=1, entryDigest=DIGEST)
    builder.step("timerFired", "sending", [
        send(entry_ends((0, 2048), (1, 4096))), trace("entryEnded", entryIndex=0), trace("entryEnded", entryIndex=1)], timerName="entryBatch")
    return builder


def happy_path():
    builder = sender_builder("sender-happy-path", "A new transfer of two files from the offer to transferCompleted, with two streams")
    for stage in (connect_and_offer, accept_with_two_streams, list_two_entries, send_and_acknowledge_both, end_both_entries):
        stage(builder)
    builder.message(completion((0, "verified"), (1, "verified")), "sending", [
        builder.commit(record("entryOutcomeReceived", entryIndex=0, outcome="verified"), record("entryOutcomeReceived", entryIndex=1, outcome="verified")),
        trace("entryCompleted", entryIndex=0), trace("entryCompleted", entryIndex=1)])
    builder.message(completed_message(), "completed", [
        builder.commit(record("transferEnded", outcome="completed")), close_session(CONTROL, "graceful", "completed"), close_session(DATA_ONE, "graceful", "completed"),
        trace("transferCompleted", verifiedEntryCount=2, failedEntryCount=0), ended("completed")])
    return [builder]


def sender_builders():
    return happy_path()
