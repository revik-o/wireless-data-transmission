from message_bases import DIGEST
from reliability_builder import completed_record, ended, plain, record, send, start_timer, trace
from reliability_commit_order_cases import publishing_the_first_entry, verified_outcome
from reliability_messages import completion, entry_ends, simple
from reliability_receiver_cases import accept_automatically, committed, receive_manifest, receiver_builder, verified_chunk
from reliability_receiver_flow_cases import acknowledge_chunks, publish_entry, ready_with_two_entries, settle
from reliability_receiver_lifecycle_cases import persist_retention
from reliability_wait_receiver_cases import lost_session
from reliability_write_cases import pause_outputs

PERSISTS_BEFORE_EXPIRY = 15


def both_published(builder):
    verified_chunk(builder, 0)
    verified_chunk(builder, 1, first_in_batch=False, length=4096)
    acknowledge_chunks(builder, {0: 2048, 1: 4096})
    for entry_index, length in ((0, 2048), (1, 4096)):
        outcome = publish_entry(builder, entry_index, length)
        settle(builder, outcome, "receiving", [] if entry_index else [start_timer("entryBatch", 250)])
    return builder


def run_the_retention_time(builder):
    lost_session(builder)
    if "entryBatch" in builder.timer_dues:
        builder.step("timerFired", "waitingForSender", [], timerName="entryBatch")
    persist_retention(builder, PERSISTS_BEFORE_EXPIRY, answered=True)


def completes(builder, verified, failed, received_bytes):
    run_the_retention_time(builder)
    final = builder.commit(completed_record(verified, failed, received_bytes, decision="accepted"))
    builder.step("timerFired", "ending", [final], timerName="retention", via="every entry")
    committed(builder, final["commitIdentifier"], "completed", [trace("transferCompleted", verifiedEntryCount=verified, failedEntryCount=failed), ended("completed")])
    return [builder]


def expires(builder):
    run_the_retention_time(builder)
    final = builder.commit(record("transferEnded", outcome="failed", errorCode="transferExpired", decision="accepted"))
    builder.step("timerFired", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], timerName="retention", via="incomplete")
    committed(builder, final["commitIdentifier"], "failed", [trace("transferFailed", errorCode="transferExpired"), ended("failed", "transferExpired")])
    return [builder]


def all_verified():
    builder = ready_with_two_entries("receiver-retention-end-with-every-entry-verified-completes", "The sender stays away with only the end of the exchange missing: the end of the retention time completes the transfer without a message, also with completions pending (7.3 step 5)")
    return completes(both_published(builder), 2, 0, 6144)


def one_failed():
    builder = ready_with_two_entries("receiver-retention-end-with-a-failed-entry-completes", "A committed failed outcome counts: the end of the retention time completes the transfer with one failed entry")
    verified_chunk(builder, 0)
    acknowledge_chunks(builder, {0: 2048})
    outcome = publish_entry(builder, 0, 2048)
    settle(builder, outcome, "receiving", [start_timer("entryBatch", 250)])
    failure = builder.commit(record("entryOutcomeRecorded", entryIndex=1, outcome="failed", errorCode="sourceDeleted"))
    builder.message(simple("entryUnavailable", entryIndex=1, reason="sourceDeleted"), "receiving", [trace("entryUnavailable", entryIndex=1, reason="sourceDeleted"), plain("deletePartFiles", entryIndexes=[1]), failure, trace("entryFailed", entryIndex=1, errorCode="sourceDeleted")], via="otherwise")
    settle(builder, failure, "receiving")
    return completes(builder, 1, 1, 2048)


def manifest_incomplete():
    builder = accept_automatically(receiver_builder("receiver-retention-end-without-the-last-manifest-batch-expires", "Every known entry is saved but the last manifest batch has not arrived: the receiver cannot know what is missing, so the transfer expires"))
    receive_manifest(builder, complete=False)
    return expires(both_published(builder))


def last_outcome_held():
    builder = publishing_the_first_entry("receiver-retention-end-with-the-last-outcome-commit-held-expires", "The commit of the last outcome is held back behind a failed commit: only a committed outcome counts, so the transfer expires")
    outcome = verified_outcome(builder)
    builder.step("entryPublished", "receiving", [outcome, trace("entryCompleted", entryIndex=0)], entryIndex=0, savedRelativePath="a.jpg", via="with a path")
    settle(builder, outcome, "receiving", [start_timer("entryBatch", 250)])
    builder.step("timerFired", "receiving", [send(completion((0, "verified")))], timerName="entryBatch")
    verified_chunk(builder, 1, length=4096)
    acknowledge_chunks(builder, {1: 4096})
    ends = builder.commit(record("entryEndRecorded", entryIndex=1, sizeBytes=4096, chunkCount=1, entryDigest=DIGEST))
    builder.message(entry_ends((1, 4096)), "receiving", [ends, trace("entryEnded", entryIndex=1), plain("computeEntryDigest", entryIndex=1)])
    builder.step("journalCommitted", "paused", pause_outputs(builder), commitIdentifier=ends["commitIdentifier"], result="storageUnavailable", via="any other commit")
    committed(builder, builder.commits, "paused")
    builder.step("entryDigestComputed", "paused", [plain("publishEntry", entryIndex=1)], entryIndex=1, entryDigest=DIGEST, via="equal")
    builder.step("entryPublished", "paused", [builder.commit(record("entryOutcomeRecorded", entryIndex=1, outcome="verified", savedRelativePath="b.jpg")), trace("entryCompleted", entryIndex=1)], entryIndex=1, savedRelativePath="b.jpg", via="with a path")
    return expires(builder)


def retention_end_builders():
    return [*all_verified(), *one_failed(), *manifest_incomplete(), *last_outcome_held()]
