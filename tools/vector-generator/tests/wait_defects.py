from reliability_builder import open_session, plain, record, start_timer, trace
from reliability_wait_receiver_cases import OTHER_DIGEST


def positions_of_input(builder, kind, **members):
    return [position for position, step in enumerate(builder.steps) if step["input"]["kind"] == kind and all(step["input"].get(key) == value for key, value in members.items())]


def positions_of_message(builder, message_type):
    return [position for position, step in enumerate(builder.steps) if step["input"].get("message", {}).get("type") == message_type]


def change_outputs(builder, position, change):
    step = builder.steps[position]
    builder.steps[position] = {**step, "expectedOutputs": change(list(step["expectedOutputs"]))}


def without(*kinds):
    return lambda outputs: [output for output in outputs if output["kind"] not in kinds]


def adding(*added):
    return lambda outputs: [*outputs, *added]


def at(kind, change, occurrence=0, **members):
    return lambda builder: change_outputs(builder, positions_of_input(builder, kind, **members)[occurrence], change)


def at_message(message_type, change, occurrence=0):
    return lambda builder: change_outputs(builder, positions_of_message(builder, message_type)[occurrence], change)


def ending_at(kind, change):
    def plant(builder):
        position = positions_of_input(builder, kind)[0]
        change_outputs(builder, position, change)
        del builder.steps[position + 1:]
    return plant


def completed_without_the_rest(outputs):
    return [{**output, "records": [record("transferEnded", outcome="completed", decision="accepted")]} for output in outputs if output["kind"] == "commitJournal"]


def expired_although_complete(outputs):
    final = next(output for output in outputs if output["kind"] == "commitJournal")
    return [plain("deletePartFiles", allWithoutOutcome=True), {**final, "records": [record("transferEnded", outcome="failed", errorCode="transferExpired", decision="accepted")]}]


def answer_the_dropped_commit_while_ending(builder):
    held = next(output["commitIdentifier"] for step in builder.steps for output in step["expectedOutputs"] if output["kind"] == "commitJournal" and output["records"][0]["kind"] == "entryOutcomeRecorded")
    position = positions_of_input(builder, "journalCommitted")[-1]
    answer = builder.steps[position]
    builder.steps.insert(position, {"input": {**answer["input"], "commitIdentifier": held}, "expectedOutputs": [], "state": "ending", "via": None})


def with_records(change, occurrence_of_the_commit=0):
    def change_the_outputs(outputs):
        position = [position for position, output in enumerate(outputs) if output["kind"] == "commitJournal"][occurrence_of_the_commit]
        outputs[position] = {**outputs[position], "records": change(outputs[position]["records"])}
        return outputs
    return change_the_outputs


def with_members(**members):
    return lambda records: [{**records[0], **members}, *records[1:]]


def only_the_first_named_chunk(outputs):
    traced = [output for output in outputs if output.get("event") == "chunkAcknowledged"]
    kept = [output for output in outputs if output != traced[1]]
    return with_records(lambda records: [{**records[0], "chunks": records[0]["chunks"][:1]}])(kept)


def recording_the_second_outcome_too(outputs):
    second = record("entryOutcomeReceived", entryIndex=0, outcome="failed", errorCode="sourceDeleted")
    return with_records(lambda records: [*records, second])([*outputs, trace("entryFailed", entryIndex=0, errorCode="sourceDeleted")])


def inserting_before_the_last(added):
    return lambda outputs: [*outputs[:-1], added, outputs[-1]]


def with_pause_reason(reason):
    return lambda outputs: [{**output, "message": {**output["message"], "reason": reason}} if output.get("message", {}).get("type") == "transferPause" else output for output in outputs]


def without_the_timer(name):
    return lambda outputs: [output for output in outputs if output.get("timerName") != name]


def reconnect_at_once(outputs):
    return [open_session(0) if output.get("timerName") == "reconnect" and output["kind"] == "startTimer" else output for output in outputs if output.get("event") != "reconnectScheduled"]


def reconnect_after_the_backoff(outputs):
    return [*[output for output in outputs if output["kind"] != "openSession"], start_timer("reconnect", 1000), trace("reconnectScheduled", attempt=2, delayMilliseconds=1000)]


PLANTED_DEFECTS = [
    ("sender-storage-pause-continue-resends-the-chunks-of-stream-0", "an unacknowledged chunk of stream 0 is not sent again", at("chunkSent", without("startChunk"), occurrence=1), r"give \[\(0, \(0, 0\)\)\]"),
    ("sender-storage-pause-continue-resends-the-chunks-of-stream-0", "the chunk in progress on the data stream is not sent again", at("chunkSent", without("startChunk"), occurrence=2), r"give \[\(1, \(1, 0\)\)\]"),
    ("sender-acknowledgement-of-the-widest-range-names-only-the-unacknowledged-chunk", "the widest range is taken for no chunk", at_message("chunkAcknowledgementBatch", without("emitTrace", "commitJournal", "computeEntryDigest")), r"via a named chunk is unacknowledged: 0 table branches"),
    ("sender-names-of-chunks-that-never-waited-give-nothing", "a foreign name restarts the stall timer", at_message("chunkRejection", adding(start_timer("streamProgress1", 30000))), r"via is not unacknowledged: 0 table branches"),
    ("sender-cancel-without-an-answer-on-an-open-session-ends-cancelled", "the cancel starts no timed window", at("userCommand", without("startTimer")), r"input userCommand.cancel, via None: 0 table branches"),
    ("sender-cancel-without-an-answer-on-an-open-session-ends-cancelled", "the timed window of a cancel does nothing", at("timerFired", lambda outputs: [], timerName="timedWindow"), r"input timerFired.timedWindow, via pending cancel: 0 table branches"),
    ("sender-read-retry-timer-that-fires-without-a-session-loses-nothing", "the report does not free the held chunk", at_message("resumeState", without("startChunk")), r"give \[\(0, \(0, 0\)\)\]"),
    ("sender-one-retry-timer-frees-both-held-chunks-of-an-entry", "the timer frees one chunk only", at("timerFired", lambda outputs: outputs[:1], timerName="sourceReadRetry0"), r"give \[\(0, \(0, 0\)\), \(1, \(0, 1\)\)\]"),
    ("sender-second-restart-that-the-receiver-asks-for-waits-for-the-backoff", "the second requested restart reconnects at once", at("sourceInspected", reconnect_at_once, occurrence=1), r"expected the delays \[1000\]"),
    ("sender-second-restart-that-the-receiver-asks-for-waits-for-the-backoff", "the restart after stable seconds still waits", at("sourceInspected", reconnect_after_the_backoff, occurrence=2), r"expected a reconnect at once"),
    ("sender-listing-of-directories-waits-for-their-outcomes", "a third listing is asked for while two are open", at("manifestEntriesListed", adding(plain("listManifestEntries", fromEntryIndex=2)), occurrence=1), r"the open listings give \[\]"),
    ("sender-listing-of-directories-waits-for-their-outcomes", "the outcome of a directory closes no listing", at_message("entryCompletionBatch", without("listManifestEntries")), r"the open listings give \[2\]"),
    ("sender-asks-for-no-listing-while-paused", "a listing in paused asks for the next one", at("manifestEntriesListed", adding(plain("listManifestEntries", fromEntryIndex=1))), r"the open listings give \[\]"),
    ("sender-asks-for-no-listing-while-paused", "the continue asks for no listing", at("userCommand", without("listManifestEntries"), command="continue"), r"the open listings give \[1\]"),
    ("sender-resume-request-answered-with-transferCompleted", "the answer to the resume request is ignored", at_message("transferCompleted", lambda outputs: []), r"input transferCompleted, via None: 0 table branches"),
    ("receiver-start-after-a-stop-does-the-work-that-it-owes", "the owed directory is not created", at("partialEntriesChecked", without("createEntry")), r"createEntry of the first report after a start"),
    ("receiver-start-after-a-stop-does-the-work-that-it-owes", "the owed digest is not computed", at("partialEntriesChecked", without("computeEntryDigest")), r"computeEntryDigest of the first report after a start"),
    ("receiver-storage-pause-from-write-failures-lifts-at-a-usable-storage", "a usable storage is not checked", at("storageStateChanged", lambda outputs: []), r"input storageStateChanged, via true: 0 table branches"),
    ("receiver-storage-pause-from-write-failures-lifts-at-a-usable-storage", "the lift keeps the pause in the journal", at("partialEntriesChecked", without("commitJournal")), r"input partialEntriesChecked, via no entry: 0 table branches"),
    ("receiver-resume-check-lifts-a-storage-pause-from-write-failures", "the check of the resume keeps the pause", ending_at("partialEntriesChecked", without("commitJournal")), r"the check of a resume keeps storageUnavailable"),
    ("receiver-each-storage-reason-repeats-what-it-stopped", "the lift of one reason repeats nothing", at("freeSpaceChecked", lambda outputs: outputs[:-1]), r"the lifted storage pause commits"),
    ("receiver-each-storage-reason-repeats-what-it-stopped", "the lift of storageUnavailable publishes nothing again", at("partialEntriesChecked", without("publishEntry")), r"the publishEntry of entry 0 that storageUnavailable stopped"),
    ("receiver-resume-check-is-answered-while-a-commit-waits-for-its-repeat", "the report waits for the held commit", at("partialEntriesChecked", lambda outputs: []), r"input partialEntriesChecked, via a pause of either side: 0 table branches"),
    ("receiver-transfer-end-drops-the-held-commits", "the dropped commit is answered", answer_the_dropped_commit_while_ending, r"gets no answer"),
    ("receiver-retention-end-with-every-entry-verified-completes", "a complete transfer expires", at("timerFired", expired_although_complete, timerName="retention"), r"the journal gives \(False, 'completed', None\)"),
    ("receiver-retention-end-with-a-failed-entry-completes", "a failed entry makes the transfer expire", at("timerFired", expired_although_complete, timerName="retention"), r"the journal gives \(False, 'completed', None\)"),
    ("receiver-retention-end-without-the-last-manifest-batch-expires", "an unknown manifest completes", at("timerFired", completed_without_the_rest, timerName="retention"), r"the journal gives \(True, 'failed', 'transferExpired'\)"),
    ("receiver-retention-end-with-the-last-outcome-commit-held-expires", "a held outcome counts", at("timerFired", completed_without_the_rest, timerName="retention"), r"the journal gives \(True, 'failed', 'transferExpired'\)"),
    ("sender-two-elements-for-one-entry-count-both-chunks-and-the-first-outcome", "only the first element of an acknowledgement counts", at_message("chunkAcknowledgementBatch", only_the_first_named_chunk), r"the chunks unacknowledged on its stream that it names are \[\(0, 0\), \(0, 1\)\]"),
    ("sender-two-elements-for-one-entry-count-both-chunks-and-the-first-outcome", "both elements of a completion batch count", at_message("entryCompletionBatch", recording_the_second_outcome_too), r"entryCompletionBatch journals the outcomes"),
    ("sender-names-of-an-entry-the-receiver-was-not-told-of-give-nothing", "an outcome of an entry that was not told of is journaled", at_message("entryCompletionBatch", adding(plain("commitJournal", commitIdentifier=1, records=[record("entryOutcomeReceived", entryIndex=1, outcome="verified")]))), r"via no entry of the batch counts: 0 table branches"),
    ("sender-names-of-an-entry-the-receiver-was-not-told-of-give-nothing", "a request for an entry that was not told of is inspected", at_message("entryRestartRequest", adding(plain("inspectSource", entryIndex=1))), r"via was not told: 0 table branches"),
    ("sender-repeated-pause-reason-keeps-its-place", "a repeated reason moves to the end", at_message("transferPause", with_records(with_members(reasons=["insufficientStorage", "storageUnavailable"])), occurrence=2), r"in the order in which they were added"),
    ("receiver-two-ends-for-one-entry-record-the-first", "the second digest is recorded", at_message("entryEndBatch", with_records(with_members(entryDigest=OTHER_DIGEST))), r"entryEndBatch records"),
    ("receiver-names-of-an-unlisted-entry-give-nothing", "an end of an unlisted entry is recorded", at_message("entryEndBatch", adding(trace("entryEnded", entryIndex=1))), r"via no entry of the batch counts: 0 table branches"),
    ("receiver-names-of-an-unlisted-entry-give-nothing", "an unlisted entry fails as unavailable", at_message("entryUnavailable", adding(trace("entryUnavailable", entryIndex=1, reason="sourceDeleted"))), r"via not listed: 0 table branches"),
    ("receiver-start-with-three-own-pause-reasons-keeps-their-order", "lifting the middle reason swaps the others", at("userCommand", with_records(with_members(reasons=["insufficientStorage", "storageUnavailable"])), command="continue"), r"in the order in which they were added"),
    ("receiver-start-with-three-own-pause-reasons-keeps-their-order", "the oldest reason is sent as the newest", at("partialEntriesChecked", with_pause_reason("storageUnavailable")), r"the newest own reason is the last"),
]

REVIEW_DEFECTS = [
    ("sender-happy-path", "no entry digest after the last acknowledgement of an entry", at_message("chunkAcknowledgementBatch", without("computeEntryDigest")), r"entry 0 has every chunk and its end and no computeEntryDigest"),
    ("sender-hashes-a-chunk-that-the-receiver-verified", "no entry digest after the last hashed chunk", at("chunkHashed", without("computeEntryDigest")), r"no computeEntryDigest was asked for"),
    ("receiver-happy-path", "no entry digest after the entry end", at_message("entryEndBatch", without("computeEntryDigest")), r"entry 0 has every chunk and its end and no computeEntryDigest"),
    ("sender-data-stream-lost-and-reopened", "a lost data stream is never reopened", at("sessionClosed", without_the_timer("streamReconnect1")), r"the lost data stream 1 has no streamReconnect timer"),
    ("receiver-each-storage-reason-repeats-what-it-stopped", "the stopped work is done again at the lift of the other reason", at("freeSpaceChecked", inserting_before_the_last(plain("publishEntry", entryIndex=0))), r"is done again while storageUnavailable is in force"),
    ("receiver-chunk-waits-for-an-unlisted-entry", "the chunk of an entry that was unlisted keeps waiting", at("entryCreated", without("setChunkDisposition")), r"entryCreated leaves the chunks of \['data-1'\] waiting"),
]
