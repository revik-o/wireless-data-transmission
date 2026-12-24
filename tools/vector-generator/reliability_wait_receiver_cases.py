import hashlib

from message_bases import DIGEST, manifest_entry
from reliability_builder import CONTROL, cancel_timer, completed_record, ended, plain, record, send, start_timer, trace
from reliability_commit_order_cases import pause_record, paused_trace, publishing_the_first_entry
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, cancel, completed_message, completion, entry_ends, manifest_batch, pause, resume_page, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, RESERVE_BYTES, accept_automatically, committed, receive_manifest, receiver_builder, retention_started, verified_chunk
from reliability_receiver_flow_cases import acknowledge_chunks, ready_with_two_entries, settle
from reliability_receiver_lifecycle_cases import FIRST_RUN_UPTIME, stored_records
from reliability_write_cases import failed_write, pause_outputs

DIRECTORY_ENTRY = manifest_entry(0, 0, "folder", "directory", 0)
SECOND_ENTRY_BYTES = 4096
AVAILABLE_BYTES = 6144 + RESERVE_BYTES
OTHER_DIGEST = hashlib.sha256(b"WDT vector other digest").hexdigest()


def lost_session(builder):
    outputs = [trace("sessionClosed", streamIndex=0, reason="peerClosed"), *retention_started()]
    return builder.step("sessionClosed", "waitingForSender", outputs, sessionIdentifier=CONTROL, reason="peerClosed")


def resume_after_a_lost_session(builder, partial_entry_indexes=()):
    outputs = [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1))]
    builder.step("sessionOpened", "waitingForSender", outputs, sessionIdentifier=CONTROL, streamIndex=0)
    committed(builder, builder.commits, "waitingForSender")
    return builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=list(partial_entry_indexes))])


def owed_work_after_a_stop():
    records = stored_records(OFFER_WITHOUT_TOTAL, (DIRECTORY_ENTRY, SECOND_ENTRY), record("chunksVerified", chunks=[{"entryIndex": 1, "chunkIndex": 0, "chunkDigest": DIGEST}]), record("entryEndRecorded", entryIndex=1, sizeBytes=4096, chunkCount=1, entryDigest=DIGEST))
    builder = receiver_builder("receiver-start-after-a-stop-does-the-work-that-it-owes", "A receiver that stopped with a directory without an outcome and a verified, ended but unpublished entry creates the directory and computes the digest after its first report, because the sender sends nothing more for either")
    builder.step("started", "waitingForSender", retention_started(), records=records, uptimeMilliseconds=FIRST_RUN_UPTIME, via="otherwise")
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 1000)
    committed(builder, 1, "waitingForSender")
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[1])])
    page = resume_page(True, partial=[{"entryIndex": 1, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}])
    builder.step("partialEntriesChecked", "receiving", [send(page), trace("transferResumed"), plain("createEntry", entryIndex=0), plain("computeEntryDigest", entryIndex=1)], lostEntryIndexes=[], via="no pause")
    directory_outcome = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="verified", savedRelativePath="folder"))
    builder.step("entryCreated", "receiving", [directory_outcome, trace("entryCompleted", entryIndex=0)], entryIndex=0, result="created", savedRelativePath="folder", via="a directory")
    committed(builder, directory_outcome["commitIdentifier"], "receiving", [start_timer("entryBatch", 250)])
    builder.step("entryDigestComputed", "receiving", [plain("publishEntry", entryIndex=1)], entryIndex=1, entryDigest=DIGEST, via="equal")
    file_outcome = builder.commit(record("entryOutcomeRecorded", entryIndex=1, outcome="verified", savedRelativePath="b.jpg"))
    builder.step("entryPublished", "receiving", [file_outcome, trace("entryCompleted", entryIndex=1)], entryIndex=1, savedRelativePath="b.jpg", via="with a path")
    committed(builder, file_outcome["commitIdentifier"], "receiving")
    final = builder.commit(completed_record(received_bytes=4096, decision="accepted"))
    builder.step("timerFired", "ending", [send(completion((0, "verified"), (1, "verified"))), final], timerName="entryBatch")
    committed(builder, final["commitIdentifier"], "completed", [send(completed_message(received_bytes=4096)), trace("transferCompleted", verifiedEntryCount=2, failedEntryCount=0), ended("completed")])
    return [builder]


def paused_by_write_failures(identifier, title):
    builder = ready_with_two_entries(identifier, title)
    failed_write(builder, "1 or 2")
    failed_write(builder, "1 or 2")
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    builder.step("chunkFailed", "paused", pause_outputs(builder), sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="writeFailed", via="count 3")
    committed(builder, builder.commits, "paused")
    return builder


def usable_storage_lifts_the_pause():
    builder = paused_by_write_failures("receiver-storage-pause-from-write-failures-lifts-at-a-usable-storage", "Three failed writes pause with storageUnavailable while the storage never went away: the next look that finds it usable lifts the pause, and the next failed write of the chunk is its first again")
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[])], available=True, via="true")
    builder.step("partialEntriesChecked", "receiving", [builder.commit(pause_record()), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")], lostEntryIndexes=[], via="no entry")
    committed(builder, builder.commits, "receiving")
    failed_write(builder, "1 or 2")
    return [builder]


def resume_check_lifts_the_pause():
    builder = paused_by_write_failures("receiver-resume-check-lifts-a-storage-pause-from-write-failures", "The storage is found usable while the check of a resume runs: the check lifts the pause of the three failed writes, and the next failed write of the chunk is its first again")
    lost_session(builder)
    resume_after_a_lost_session(builder)
    builder.step("storageStateChanged", "resuming", [], available=True, via="otherwise")
    builder.step("partialEntriesChecked", "receiving", [builder.commit(pause_record()), send(resume_page(count=2)), trace("transferResumed")], lostEntryIndexes=[], via="no pause")
    committed(builder, builder.commits, "receiving")
    failed_write(builder, "1 or 2")
    return [builder]


def two_storage_reasons():
    builder = publishing_the_first_entry("receiver-each-storage-reason-repeats-what-it-stopped", "Two storage reasons are in force: the lift of insufficientStorage commits again what it stopped while storageUnavailable remains, and the lift of storageUnavailable publishes again what it stopped")
    builder.step("entryPublished", "paused", pause_outputs(builder), entryIndex=0, errorCode="storageUnavailable", via="insufficientStorage or storageUnavailable")
    committed(builder, builder.commits, "paused")
    ends = record("entryEndRecorded", entryIndex=1, sizeBytes=4096, chunkCount=1, entryDigest=DIGEST)
    builder.message(entry_ends((1, 4096)), "paused", [builder.commit(ends), trace("entryEnded", entryIndex=1)])
    builder.step("journalCommitted", "paused", [
        builder.commit(pause_record("storageUnavailable", "insufficientStorage")), send(pause("insufficientStorage")), paused_trace("insufficientStorage"), start_timer("freeSpaceCheck", 10000)],
        commitIdentifier=builder.commits - 1, result="insufficientStorage", via="any other commit")
    committed(builder, builder.commits, "paused")
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    builder.step("freeSpaceChecked", "paused", [trace("storageChecked", availableBytes=AVAILABLE_BYTES), builder.commit(pause_record("storageUnavailable")), builder.commit(ends)], availableBytes=AVAILABLE_BYTES, bytesStillToAllocate=SECOND_ENTRY_BYTES, via="at least")
    committed(builder, builder.commits - 1, "paused")
    committed(builder, builder.commits, "paused")
    builder.step("storageStateChanged", "paused", [plain("checkPartialEntries", entryIndexes=[0])], available=True, via="true")
    builder.step("partialEntriesChecked", "receiving", [builder.commit(pause_record()), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver"), plain("publishEntry", entryIndex=0)], lostEntryIndexes=[], via="no entry")
    committed(builder, builder.commits, "receiving")
    return [builder]


def held_outcome_behind_a_failed_manifest_commit(identifier, title):
    builder = accept_automatically(receiver_builder(identifier, title))
    receive_manifest(builder, [FIRST_ENTRY], complete=False)
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    second = record("manifestEntriesReceived", entries=[SECOND_ENTRY], manifestComplete=True)
    builder.message(manifest_batch([SECOND_ENTRY]), "receiving", [builder.commit(second), trace("manifestBatchReceived", entryIndex=1, batchEntryCount=1), plain("createEntry", entryIndex=1)], via="otherwise")
    builder.step("entryCreated", "receiving", [], entryIndex=1, result="created", via="a file")
    builder.step("journalCommitted", "paused", [
        builder.commit(pause_record("insufficientStorage")), send(pause("insufficientStorage")), paused_trace("insufficientStorage"), start_timer("freeSpaceCheck", 10000)],
        commitIdentifier=builder.commits - 1, result="insufficientStorage", via="any other commit")
    pause_commit = builder.commits
    outcome = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="sourceDeleted"))
    builder.message(simple("entryUnavailable", entryIndex=0, reason="sourceDeleted"), "paused", [trace("entryUnavailable", entryIndex=0, reason="sourceDeleted"), plain("deletePartFiles", entryIndexes=[0]), outcome, trace("entryFailed", entryIndex=0, errorCode="sourceDeleted")], via="otherwise")
    committed(builder, pause_commit, "paused")
    return builder, second, outcome


def resume_check_during_a_held_commit():
    builder, second, outcome = held_outcome_behind_a_failed_manifest_commit("receiver-resume-check-is-answered-while-a-commit-waits-for-its-repeat", "The check of a resume waits for no commit: it is answered while an outcome commit is held behind a failed manifest commit, and the report lists that entry as partial")
    lost_session(builder)
    resume_after_a_lost_session(builder)
    page = resume_page(True, partial=[{"entryIndex": 0, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 0]]}])
    builder.step("partialEntriesChecked", "paused", [send(pause("insufficientStorage")), send(page), trace("transferResumed")], lostEntryIndexes=[], via="a pause of either side")
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    builder.step("freeSpaceChecked", "receiving", [trace("storageChecked", availableBytes=AVAILABLE_BYTES), builder.commit(pause_record()), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver"), builder.commit(second)], availableBytes=AVAILABLE_BYTES, bytesStillToAllocate=SECOND_ENTRY_BYTES, via="at least")
    committed(builder, builder.commits - 1, "receiving")
    committed(builder, builder.commits, "receiving")
    committed(builder, outcome["commitIdentifier"], "receiving", [start_timer("entryBatch", 250)])
    return [builder]


def transfer_end_drops_held_commits():
    builder, _, _ = held_outcome_behind_a_failed_manifest_commit("receiver-transfer-end-drops-the-held-commits", "A cancel while an outcome commit is held behind a failed manifest commit: the transferEnded commit does not wait, and the held commit is dropped and gets no answer (7.14 rule 1)")
    final = builder.commit(record("transferEnded", outcome="cancelled", reason="userRequested", decision="accepted"))
    builder.step("userCommand", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], command="cancel", reason="userRequested")
    committed(builder, final["commitIdentifier"], "cancelled", [send(cancel()), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")])
    return [builder]


def two_ends_for_one_entry():
    builder = ready_with_two_entries("receiver-two-ends-for-one-entry-record-the-first", "Of two elements of an entryEndBatch for one entry that differ in entryDigest the first counts: one end is recorded and the entry is checked against its digest (7.14, names in messages)")
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    ends = entry_ends((0, 2048), (0, 2048))
    ends["entries"][1] = {**ends["entries"][1], "entryDigest": OTHER_DIGEST}
    ended = builder.commit(record("entryEndRecorded", entryIndex=0, sizeBytes=2048, chunkCount=1, entryDigest=DIGEST))
    builder.message(ends, "receiving", [ended, trace("entryEnded", entryIndex=0), plain("computeEntryDigest", entryIndex=0)], via="otherwise")
    settle(builder, ended, "receiving")
    builder.step("entryDigestComputed", "receiving", [plain("publishEntry", entryIndex=0)], entryIndex=0, entryDigest=DIGEST, via="equal")
    outcome = builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="verified", savedRelativePath="a.jpg"))
    builder.step("entryPublished", "receiving", [outcome, trace("entryCompleted", entryIndex=0)], entryIndex=0, savedRelativePath="a.jpg", via="with a path")
    settle(builder, outcome, "receiving", [start_timer("entryBatch", 250)])
    return [builder]


def names_of_an_unlisted_entry():
    builder = accept_automatically(receiver_builder("receiver-names-of-an-unlisted-entry-give-nothing", "An entry end and an unavailability for an entry that is not listed yet give nothing, and once listed the entry has neither an end nor an outcome (7.14, names in messages)"))
    receive_manifest(builder, [FIRST_ENTRY], complete=False)
    builder.message(entry_ends((1, 4096)), "receiving", [], via="no entry of the batch counts")
    builder.message(simple("entryUnavailable", entryIndex=1, reason="sourceDeleted"), "receiving", [], via="not listed")
    listing = record("manifestEntriesReceived", entries=[SECOND_ENTRY], manifestComplete=True)
    builder.message(manifest_batch([SECOND_ENTRY]), "receiving", [builder.commit(listing), trace("manifestBatchReceived", entryIndex=1, batchEntryCount=1), plain("createEntry", entryIndex=1)], via="otherwise")
    committed(builder, builder.commits, "receiving")
    builder.step("entryCreated", "receiving", [], entryIndex=1, result="created", via="a file")
    ended = builder.commit(record("entryEndRecorded", entryIndex=1, sizeBytes=4096, chunkCount=1, entryDigest=DIGEST))
    builder.message(entry_ends((1, 4096)), "receiving", [ended, trace("entryEnded", entryIndex=1)], via="otherwise")
    settle(builder, ended, "receiving")
    return [builder]


def start_with_three_own_reasons():
    reasons = ("storageUnavailable", "userRequested", "insufficientStorage")
    builder = receiver_builder("receiver-start-with-three-own-pause-reasons-keeps-their-order", "After a start the newest own reason is the last one of the record, lifting the middle one keeps the order of the others, and when it comes again it is the last (7.14 records)")
    builder.step("started", "waitingForSender", [*retention_started(), start_timer("freeSpaceCheck", 10000)], records=stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), pause_record(*reasons)), uptimeMilliseconds=FIRST_RUN_UPTIME, via="otherwise")
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), builder.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + 1000)
    committed(builder, builder.commits, "waitingForSender")
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    builder.step("partialEntriesChecked", "paused", [send(pause("insufficientStorage")), send(resume_page(count=2)), trace("transferResumed")], lostEntryIndexes=[], via="a pause of either side")
    builder.step("userCommand", "paused", [builder.commit(pause_record("storageUnavailable", "insufficientStorage"))], command="continue")
    committed(builder, builder.commits, "paused")
    builder.step("userCommand", "paused", [builder.commit(pause_record("storageUnavailable", "insufficientStorage", "userRequested")), send(pause("userRequested")), paused_trace("userRequested")], command="pause")
    committed(builder, builder.commits, "paused")
    return [builder]


def wait_receiver_builders():
    return [
        *owed_work_after_a_stop(), *usable_storage_lifts_the_pause(), *resume_check_lifts_the_pause(), *two_storage_reasons(),
        *resume_check_during_a_held_commit(), *transfer_end_drops_held_commits(), *two_ends_for_one_entry(), *names_of_an_unlisted_entry(), *start_with_three_own_reasons()]
