from reliability_builder import plain, record, send, start_timer, trace
from reliability_entry_receiver_cases import disposition, unavailable_trace
from reliability_entry_sender_cases import compute_digest, inspect_source
from reliability_messages import simple
from reliability_report_cases import hash_chunk
from tests.wait_defects import adding, at, at_message, change_outputs, positions_of_input, positions_of_message


def restate(builder, position, state, outputs):
    builder.steps[position] = {**builder.steps[position], "state": state, "expectedOutputs": outputs}


def at_message_restated(message_type, state, outputs, occurrence=0):
    return lambda builder: restate(builder, positions_of_message(builder, message_type)[occurrence], state, list(outputs))


def commit_of(records, identifier):
    return {"kind": "commitJournal", "commitIdentifier": identifier, "records": records}


def commit_identifier_after(builder, position):
    return 1 + max((output["commitIdentifier"] for step in builder.steps[:position] for output in step["expectedOutputs"] if output["kind"] == "commitJournal"), default=0)


def adding_commit(kind_of_input, records, occurrence=0, first=False):
    def plant(builder):
        position = positions_of_input(builder, kind_of_input)[occurrence]
        added = commit_of(records, commit_identifier_after(builder, position))
        change_outputs(builder, position, lambda outputs: [added, *outputs] if first else [*outputs, added])
        del builder.steps[position + 1:]
    return plant


def changing_records(change):
    return lambda outputs: [{**output, "records": change(output["records"])} if output["kind"] == "commitJournal" else output for output in outputs]


def with_member(position_of, member, value):
    def plant(builder):
        step = builder.steps[position_of(builder)]
        step["input"]["message"] = {**step["input"]["message"], member: value}
    return plant


def first_message(message_type):
    return lambda builder: positions_of_message(builder, message_type)[0]


def verified_record(entry_index):
    return record("chunksVerified", chunks=[{"entryIndex": entry_index, "chunkIndex": 0, "chunkDigest": "0" * 64}])


def removing_outputs(kind_of_input, *kinds, occurrence=0):
    return at(kind_of_input, lambda outputs: [output for output in outputs if output["kind"] not in kinds], occurrence)


def reordered_lift(outputs):
    creation = next(output for output in outputs if output["kind"] == "createEntry")
    others = [output for output in outputs if output is not creation]
    return [*others[:-1], creation, others[-1]]


def inserted_after_the_first(*added):
    return lambda outputs: [outputs[0], *added, *outputs[1:]]


def rejection_of(entry_index):
    return [send(simple("chunkRejection", entryIndex=entry_index, chunkIndex=0, reason="digestMismatch"))]


def asking_for_a_restart(outputs):
    request = simple("entryRestartRequest", entryIndex=1, reason="entryDigestMismatch", restartCount=0)
    return [commit_of([record("entryRestartRequested", entryIndex=1, restartCount=0, reason="entryDigestMismatch")], outputs[1]["commitIdentifier"]), send(request)]


SENDER_DEFECTS = [
    ("sender-restart-request-for-a-told-directory-is-malformed", "the directory is inspected like a file", at_message_restated("entryRestartRequest", "sending", [inspect_source(0)]), r"input entryRestartRequest.*0 table branches fit"),
    ("sender-repeated-restart-request-waits-for-the-inspection", "the repeated request inspects again", at_message("entryRestartRequest", adding(inspect_source(1)), 1), r"input entryRestartRequest.*0 table branches fit"),
    ("sender-repeated-restart-request-waits-for-the-inspection", "a request with another count than the entry's own is inspected", with_member(first_message("entryRestartRequest"), "restartCount", 1), r"input entryRestartRequest.*0 table branches fit"),
    ("sender-repeated-restart-request-waits-for-the-inspection", "the restart has the reason of the replaced request", with_member(lambda builder: positions_of_message(builder, "entryRestartRequest")[1], "reason", "sourceChanged"), r"the kept request has sourceChanged"),
    ("sender-restart-request-for-a-done-entry-gives-nothing", "an entry with an outcome is inspected", at_message("entryRestartRequest", adding(inspect_source(0))), r"input entryRestartRequest.*0 table branches fit"),
    ("sender-restart-request-for-a-done-entry-gives-nothing", "an unavailable entry is inspected", at_message("entryRestartRequest", adding(inspect_source(1)), 1), r"input entryRestartRequest.*0 table branches fit"),
    ("sender-overtaken-digest-of-an-incomplete-entry-gives-nothing", "the old digest ends the entry", at("entryDigestComputed", adding(start_timer("entryBatch", 250))), r"input entryDigestComputed.*0 table branches fit"),
    ("sender-overtaken-digest-of-an-incomplete-entry-gives-nothing", "a digest is asked for before the chunks of the new content are acknowledged", at("entryDigestComputed", adding(compute_digest(1))), r"computeEntryDigest of entry 1 is not due"),
    ("sender-overtaken-digest-is-asked-again-when-the-entry-is-complete", "the overtaken answer asks for nothing", removing_outputs("entryDigestComputed", "computeEntryDigest"), r"a wait stays open: entry 1 has every chunk"),
    ("sender-overtaken-digest-is-asked-again-when-the-entry-is-complete", "a second digest is asked for while the old one is unanswered", at_message("chunkAcknowledgementBatch", adding(compute_digest(1)), 2), r"computeEntryDigest of entry 1 is written while an earlier one is unanswered"),
    ("sender-overtaken-inspection-without-a-new-request-gives-nothing", "the old inspection asks again without a request", at("sourceInspected", adding(inspect_source(0))), r"input sourceInspected.*0 table branches fit"),
    ("sender-overtaken-inspection-is-asked-again-for-a-new-request", "the old inspection asks for nothing", removing_outputs("sourceInspected", "inspectSource"), r"a wait stays open: entry 0 has a kept restart request and no inspectSource"),
    ("sender-overtaken-inspection-is-asked-again-for-a-new-request", "the new request inspects while the old inspection is unanswered", at_message("entryRestartRequest", adding(inspect_source(0)), 1), r"input entryRestartRequest.*0 table branches fit"),
    ("sender-hash-from-before-a-restart-is-asked-again", "the old digest is recorded", adding_commit("chunkHashed", [record("chunksAcknowledged", chunks=[{"entryIndex": 1, "chunkIndex": 0, "chunkDigest": "0" * 64}])]), r"input chunkHashed.*0 table branches fit"),
    ("sender-hash-from-before-a-restart-is-asked-again", "the report asks for the hash that is unanswered", at_message("resumeState", inserted_after_the_first(hash_chunk(1, 0)), 2), r"hashChunk of entry 1 is written while an earlier one is unanswered"),
    ("sender-report-outcomes-are-journaled-once", "an outcome of the report is not journaled", at_message("resumeState", changing_records(lambda records: records[:1])), r"entryOutcomeReceived is .* and the report gives"),
    ("sender-report-outcomes-are-journaled-once", "a failed outcome of a report has an error code", at_message("resumeState", changing_records(lambda records: [records[0], {**records[1], "errorCode": "sourceDeleted"}])), r"entryOutcomeReceived is .* and the report gives"),
    ("sender-report-outcomes-are-journaled-once", "the next report journals an outcome again", at_message("resumeState", inserted_after_the_first(commit_of([record("entryOutcomeReceived", entryIndex=0, outcome="verified")], 2)), 1), r"entryOutcomeReceived is \[\(0, 'verified', None\)\] and the report gives \[\]"),
    ("sender-report-that-leaves-out-a-directory-asks-for-no-digest", "a digest of the directory is asked for", at_message("resumeState", lambda outputs: [outputs[0], compute_digest(0), *outputs[1:]]), r"computeEntryDigest"),
]

RECEIVER_DEFECTS = [
    ("receiver-entry-end-of-a-listed-directory-is-malformed", "the end of the file of the batch is recorded", at_message_restated("entryEndBatch", "receiving", []), r"input entryEndBatch.*0 table branches fit"),
    ("receiver-unavailable-directory-is-malformed", "the directory with an outcome gives nothing", at_message_restated("entryUnavailable", "receiving", []), r"input entryUnavailable.*0 table branches fit"),
    ("receiver-entry-end-of-a-directory-with-its-outcome-is-malformed", "the directory with an outcome gives nothing", at_message_restated("entryEndBatch", "receiving", []), r"input entryEndBatch.*0 table branches fit"),
    ("receiver-unavailable-directory-without-an-outcome-is-malformed", "the directory is kept like a file with file work", at_message_restated("entryUnavailable", "receiving", [unavailable_trace(0)]), r"input entryUnavailable.*0 table branches fit"),
    ("receiver-restart-of-a-directory-without-an-outcome-is-malformed", "the directory without an outcome gives nothing", at_message_restated("entryRestart", "waitingForSender", []), r"input entryRestart.*0 table branches fit"),
    ("receiver-cancel-with-a-batch-commit-open-ignores-its-answer", "the ignored answer of the batch commit is traced", at("journalCommitted", adding(trace("journalCommitted", chunkCount=1)), 3), r"state ending ignores the input journalCommitted"),
    ("receiver-chunks-discarded-unacknowledged-give-nothing-at-their-result", "the discarded chunk that is verified after the lift starts a batch", at("chunkVerified", adding(start_timer("acknowledgementBatch1", 250))), r"the batch timers .*acknowledgementBatch1.* start"),
    ("receiver-chunks-discarded-unacknowledged-give-nothing-at-their-result", "the discarded chunk that fails in the pause joins a batch", at("chunkFailed", adding(start_timer("acknowledgementBatch0", 250))), r"input chunkFailed.*0 table branches fit"),
    ("receiver-chunks-discarded-unacknowledged-give-nothing-at-their-result", "the acknowledgement names the discarded chunk", at("timerFired", lambda outputs: [send({**outputs[0]["message"], "acknowledgements": [{"entryIndex": 0, "chunkIndexRanges": [[0, 1]]}]}), *outputs[1:]], 2), r"name other chunks than the closed batches"),
    ("receiver-restart-of-a-listed-directory-is-malformed", "the directory with an outcome gives nothing", at_message_restated("entryRestart", "waitingForSender", []), r"input entryRestart.*0 table branches fit"),
    ("receiver-unavailable-while-the-entry-is-created-is-kept", "the entry fails before the answer", at_message("entryUnavailable", adding(plain("deletePartFiles", entryIndexes=[0]))), r"input entryUnavailable.*0 table branches fit"),
    ("receiver-unavailable-while-the-entry-is-created-is-kept", "the answer fails the entry with another code", at("entryCreated", changing_records(lambda records: [{**records[0], "errorCode": "internalError"}])), r"the kept failure is sourceDeleted"),
    ("receiver-unavailable-while-the-entry-is-created-is-kept", "the entry gets two outcomes", at("entryCreated", changing_records(lambda records: [records[0], records[0]])), r"a second outcome of entry 0"),
    ("receiver-unavailable-while-the-digest-is-computed-is-kept", "a different digest asks for a restart", at("entryDigestComputed", asking_for_a_restart, 1), r"input entryDigestComputed.*0 table branches fit"),
    ("receiver-unavailable-after-a-pause-stopped-the-creation", "the lift creates the failed entry", at("freeSpaceChecked", adding(plain("createEntry", entryIndex=0))), r"createEntry of entry 0 is written and the entry has its outcome"),
    ("receiver-unavailable-after-a-pause-stopped-the-creation", "the lift creates an entry that nothing stopped", at("freeSpaceChecked", adding(plain("createEntry", entryIndex=1))), r"the lift does the createEntry of entry 1 again, which no storage reason stopped"),
    ("receiver-creation-answer-from-before-a-restart-gives-nothing", "the late answer creates the entry again with no chunk waiting", at("entryCreated", adding(plain("createEntry", entryIndex=0)), 1), r"createEntry of entry 0 is written again and no chunk waits"),
    ("receiver-creation-is-asked-again-for-a-waiting-chunk-after-a-restart", "a second createEntry while the first is unanswered", at("chunkStarted", adding(plain("createEntry", entryIndex=0))), r"createEntry of entry 0 is written while an earlier one is unanswered"),
    ("receiver-creation-is-asked-again-for-a-waiting-chunk-after-a-restart", "the late answer asks for nothing", at("entryCreated", lambda outputs: [], 1), r"entryCreated leaves the chunks of \['control-2'\] waiting"),
    ("receiver-flush-of-a-lost-session-after-a-restart-records-nothing", "the chunk of the old content is recorded as verified", adding_commit("filesFlushed", [verified_record(0)]), r"records the chunks \[\(0, 0\)\] and the written chunks still in the batch are \[\]"),
    ("receiver-flush-of-a-lost-session-after-a-restart-records-nothing", "the chunk sent again is written before the file exists", at("chunkStarted", lambda outputs: [disposition(0, "write", "control-2"), outputs[1]], 1), r"gets write and its file is not created"),
    ("receiver-restart-of-a-finishing-entry-gives-nothing", "the entry with an open outcome commit is restarted", at_message("entryRestart", adding(plain("deletePartFiles", entryIndexes=[1])), 1), r"input entryRestart.*0 table branches fit"),
    ("receiver-restart-of-a-finishing-entry-gives-nothing", "the publishing entry is restarted", at_message("entryRestart", adding(plain("deletePartFiles", entryIndexes=[2])), 2), r"input entryRestart.*0 table branches fit"),
    ("receiver-check-does-not-lose-a-publishing-entry", "the publishing entry loses its progress", adding_commit("partialEntriesChecked", [record("entryProgressLost", entryIndex=0)], first=True), r"the lost entries without an outcome are \[\]"),
    ("receiver-failed-chunks-of-entries-with-an-outcome-are-acknowledged", "the chunk of a failed entry is rejected", at("chunkFailed", adding(*rejection_of(0))), r"input chunkFailed.*0 table branches fit"),
    ("receiver-failed-chunks-of-entries-with-an-outcome-are-acknowledged", "the acknowledgement names a chunk of an entry without an outcome", at("timerFired", lambda outputs: [send({**outputs[0]["message"], "acknowledgements": [*outputs[0]["message"]["acknowledgements"], {"entryIndex": 5, "chunkIndexRanges": [[0, 0]]}]}), *outputs[1:]], 2), r"an acknowledgement is sent before the commit"),
    ("receiver-third-mismatch-while-publishing-is-kept", "the publishing entry fails at once", at("chunkFailed", lambda outputs: [plain("deletePartFiles", entryIndexes=[0]), commit_of([record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="digestMismatch")], 90), trace("entryFailed", entryIndex=0, errorCode="digestMismatch"), *outputs], 2), r"fails while its file work is unanswered"),
    ("receiver-after-a-start-chunks-of-a-publishing-entry-create-nothing", "a chunk of the publishing entry asks for createEntry", at("chunkStarted", adding(plain("createEntry", entryIndex=0))), r"createEntry of entry 0 is written while its publishEntry is unanswered"),
    ("receiver-after-a-start-chunks-of-a-publishing-entry-create-nothing", "a chunk of the publishing entry is discarded", at("chunkStarted", lambda outputs: [disposition(0, "discard", "control-2")]), r"publishEntry is unanswered gets \['discard'\] and not compare"),
    ("receiver-after-a-start-chunks-of-a-publishing-entry-create-nothing", "a chunk while the outcome commit is open asks for createEntry", at("chunkStarted", adding(plain("createEntry", entryIndex=0)), 1), r"createEntry of entry 0 is written and the entry has its outcome"),
    ("receiver-lost-progress-commit-and-creation-both-stopped-by-full-storage", "the lift creates before it commits", at("freeSpaceChecked", reordered_lift), r"input freeSpaceChecked.*0 table branches fit"),
    ("receiver-chunk-that-waits-for-its-batch-across-a-storage-pause-is-discarded", "the chunk is written during the pause", at("entryCreated", lambda outputs: [{**outputs[0], "disposition": "write"}], 1), r"gets write while a storage pause is in force"),
]

PLANTED_ENTRY_DEFECTS = [*SENDER_DEFECTS, *RECEIVER_DEFECTS]
