from reliability_builder import CONTROL, plain, record, send, start_timer, trace
from reliability_messages import SECOND_ENTRY, acknowledgement, pause, simple
from message_bases import DIGEST
from reliability_receiver_cases import verified_chunk
from reliability_receiver_flow_cases import chunk_record, ready_with_two_entries

CHUNK_LENGTH = 2048


def rejection(stream_index=0):
    return [send(simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="writeFailed")), trace("chunkRejected", entryIndex=0, chunkIndex=0, streamIndex=stream_index, reason="writeFailed")]


def pause_outputs(builder):
    return [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["storageUnavailable"])), send(pause("storageUnavailable")), trace("transferPaused", pausedBy="receiver", reason="storageUnavailable")]


def failed_flush(builder, entry_indexes, outputs, state="receiving"):
    flush = builder.flush(*entry_indexes)
    builder.step("timerFired", "receiving", [flush], timerName="acknowledgementBatch0")
    builder.step("filesFlushed", state, outputs, flushIdentifier=flush["flushIdentifier"], result="writeFailed", via="a batch")


def failed_write(builder, count):
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    builder.step("chunkFailed", "receiving", rejection(), sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="writeFailed", via=f"writeFailed, count {count}")


def storage_that_fails_every_flush():
    builder = ready_with_two_entries("receiver-storage-that-fails-every-flush-pauses-at-the-third-failed-flush", "A storage that fails every flush: the first chunk is rejected after its first and second failed flush and sent again each time, its third failed flush pauses with storageUnavailable, and the other chunk of that batch is not rejected either")
    for _ in range(2):
        verified_chunk(builder, 0)
        failed_flush(builder, [0], rejection())
    verified_chunk(builder, 0)
    verified_chunk(builder, 1, length=SECOND_ENTRY["sizeBytes"], first_in_batch=False)
    failed_flush(builder, [0, 1], pause_outputs(builder), "paused")
    return [builder]


def verified_chunk_keeps_its_write_failures():
    builder = ready_with_two_entries("receiver-a-verified-chunk-keeps-its-write-failure-count-until-its-commit", "Verification does not clear the write failure count of a chunk, only the commit of its verification does: two failed writes and then a verified chunk whose flush fails are three failures and pause with storageUnavailable")
    failed_write(builder, "1 or 2")
    failed_write(builder, "1 or 2")
    verified_chunk(builder, 0)
    failed_flush(builder, [0], pause_outputs(builder), "paused")
    return [builder]


def disposition(session, disposition_name):
    return plain("setChunkDisposition", sessionIdentifier=session, entryIndex=0, chunkIndex=0, disposition=disposition_name)


def waiting_chunk_after_flush(identifier, title):
    builder = ready_with_two_entries(identifier, title)
    verified_chunk(builder, 0)
    flush = builder.flush(0)
    builder.step("timerFired", "receiving", [flush], timerName="acknowledgementBatch0")
    builder.step("chunkStarted", "receiving", [disposition(CONTROL, "wait")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    return builder, flush


def chunk_resent_around_its_commit():
    builder, flush = waiting_chunk_after_flush("receiver-a-chunk-is-compared-only-after-its-commit", "A chunk that is verified but whose batch has not finished waits; after the commit it is compared, and a batch of compared chunks is acknowledged at once")
    commit_output = builder.commit(record("chunksVerified", chunks=[chunk_record(0)]))
    builder.step("filesFlushed", "receiving", [commit_output], flushIdentifier=flush["flushIdentifier"], result="flushed")
    acknowledged = [send(acknowledgement((0, [(0, 0)]))), trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=CHUNK_LENGTH)]
    builder.step("journalCommitted", "receiving", [trace("journalCommitted", chunkCount=1), *acknowledged, disposition(CONTROL, "compare")], commitIdentifier=commit_output["commitIdentifier"], result="committed")
    builder.step("chunkVerified", "receiving", [start_timer("acknowledgementBatch0", 250)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, chunkLength=CHUNK_LENGTH, chunkDigest=DIGEST)
    builder.step("timerFired", "receiving", acknowledged, timerName="acknowledgementBatch0")
    return [builder]


def waiting_chunk_is_written_after_a_failed_flush():
    builder, flush = waiting_chunk_after_flush("receiver-a-waiting-chunk-is-written-after-a-failed-flush", "A chunk that waits for a batch whose flush fails is rejected with the batch and then gets write: the same offset is written again by the new copy")
    builder.step("filesFlushed", "receiving", [*rejection(), disposition(CONTROL, "write")], flushIdentifier=flush["flushIdentifier"], result="writeFailed", via="a batch")
    builder.step("chunkVerified", "receiving", [trace("chunkVerified", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=CHUNK_LENGTH), start_timer("acknowledgementBatch0", 250)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, chunkLength=CHUNK_LENGTH, chunkDigest=DIGEST)
    return [builder]


def waiting_chunk_is_discarded_after_a_storage_result():
    builder, flush = waiting_chunk_after_flush("receiver-a-waiting-chunk-is-discarded-after-a-storage-result", "A chunk that waits for a batch whose flush ends with storageUnavailable gets discard, unacknowledged, after the pause outputs")
    builder.step("filesFlushed", "paused", [*pause_outputs(builder), disposition(CONTROL, "discard")], flushIdentifier=flush["flushIdentifier"], result="storageUnavailable", via="any other commit")
    return [builder]


def write_builders():
    return [*storage_that_fails_every_flush(), *verified_chunk_keeps_its_write_failures(), *chunk_resent_around_its_commit(), *waiting_chunk_is_written_after_a_failed_flush(), *waiting_chunk_is_discarded_after_a_storage_result()]
