from reliability_builder import ended, record, send, trace
from reliability_messages import cancel

OMITTED_OUTPUTS = [
    ("sender-network-change-and-commands-before-a-decision", "networkChanged", 0, "emitTrace networkChanged", r"a networkChanged input is traced"),
    ("sender-growth-keeps-both-new-streams", "controlMessageReceived", 0, "startTimer growthWindow", r"a start of the streams starts the growth window"),
    ("sender-happy-path", "started", 0, "commitJournal offerSent", r"a start without records journals offerSent"),
    ("receiver-lost-storage-returns-without-lost-progress", "storageStateChanged", 1, "checkPartialEntries", r"the storage is back without a checkPartialEntries"),
    ("receiver-retention-does-not-run-with-a-session-or-asleep", "stopping", 0, "commitJournal retentionConsumed", r"a stop while the retention time runs journals retentionConsumed"),
    ("receiver-start-with-an-offer-and-no-decision-asks-again", "started", 0, "requestDecision", r"a start with an offer and no decision asks the user"),
    ("receiver-durability-order", "journalCommitted", 0, "emitTrace journalCommitted", r"the trace journalCommitted comes first"),
    ("sender-source-changed-before-a-chunk-restarts-the-entry", "chunkReadFailed", 0, "emitTrace entryRestarted", r"has one trace entryRestarted"),
    ("sender-pause-survives-a-reconnect", "sessionClosed", 0, "emitTrace reconnectScheduled", r"the reconnect timer and the trace reconnectScheduled go together"),
    ("sender-pause-survives-a-reconnect", "sessionOpened", 2, "emitTrace reconnectSucceeded", r"reconnectSucceeded is traced for every control session but the first"),
    ("receiver-chunk-before-the-decision-closes-its-session", "journalCommitted", 1, "startTimer retentionPersist", r"the retention timer starts with retentionPersist"),
    ("sender-happy-path", "manifestEntriesListed", 0, "emitTrace manifestBatchSent", r"each manifestBatch is traced"),
    ("sender-happy-path", "timerFired", 0, "emitTrace entryEnded", r"each entry end that is sent .* is traced"),
    ("sender-happy-path", "controlMessageReceived", 2, "startTimer streamProgress1", r"an acknowledgement restarts the progress timer"),
    ("sender-listing-of-directories-waits-for-their-outcomes", "manifestEntriesListed", 0, "send manifestBatch", r"are sent in manifestBatch messages"),
    ("sender-asks-for-no-listing-while-paused", "manifestEntriesListed", 2, "commitJournal manifestEntriesListed", r"an accepted listing is journaled"),
    ("sender-happy-path", "controlMessageReceived", 4, "closeSession", r"gets no closeSession \(graceful, completed\)"),
    ("sender-stalled-data-stream-is-closed-and-reopened", "timerFired", 2, "openSession", r"the stalled stream 1 is opened again"),
    ("receiver-start-with-three-own-pause-reasons-keeps-their-order", "userCommand", 0, "commitJournal pauseChanged", r"lack pauseChanged for userCommand continue"),
    ("receiver-write-failures-pause-and-clear", "partialEntriesChecked", 0, "emitTrace transferContinued", r"lack the trace transferContinued of the receiver"),
    ("receiver-restart-whose-commit-failed-is-reported-with-the-count-before", "partialEntriesChecked", 0, "send transferPause", r"the transferPause that repeats insufficientStorage"),
    ("sender-pause-survives-a-reconnect", "sessionOpened", 2, "send transferPause", r"the transferPause that repeats userRequested"),
    ("sender-pauses-by-each-side-lifted-in-either-order", "userCommand", 1, "send transferContinue", r"the pause outputs lack transferContinue"),
    ("receiver-write-failures-pause-and-clear", "chunkFailed", 2, "send transferPause", r"lack transferPause with storageUnavailable"),
    ("receiver-disk-full-pause-checks-and-continue", "chunkFailed", 0, "startTimer freeSpaceCheck", r"a full storage without the free space check"),
    ("receiver-durability-order", "journalCommitted", 1, "emitTrace decisionSent", r"the decision lacks the trace decisionSent"),
    ("receiver-decision-declined-by-user", "journalCommitted", 1, "emitTrace transferFailed", r"the decision lacks the trace transferFailed and transferEnded"),
    ("receiver-durability-order", "journalCommitted", 1, "send transferDecision", r"the decision lacks transferDecision"),
    ("receiver-manifest-size-sum-past-the-limit", "journalCommitted", 2, "send error", r"the end of the transfer lacks the message error"),
    ("receiver-cancel-by-user-with-a-session", "journalCommitted", 3, "send transferCancel", r"the end of the transfer lacks the message transferCancel"),
    ("receiver-happy-path", "journalCommitted", 8, "send transferCompleted", r"the end of the transfer lacks the message transferCompleted"),
    ("receiver-happy-path", "journalCommitted", 8, "emitTrace transferCompleted", r"the end of the transfer lacks the trace transferCompleted"),
    ("sender-malformed-message-fails-the-transfer", "malformedMessageReceived", 0, "send error", r"the end of the transfer lacks the transfer error"),
    ("receiver-happy-path", "journalCommitted", 8, "transferEnded", r"the end of the transfer lacks transferEnded"),
    ("receiver-cancel-by-user-with-a-session", "userCommand", 0, "deletePartFiles", r"deletes the part files without an outcome"),
    ("receiver-digest-failures-fail-the-entry", "chunkFailed", 2, "deletePartFiles", r"the part files of the failed or restarted entries"),
    ("receiver-lost-storage-returns-with-lost-progress", "partialEntriesChecked", 0, "deletePartFiles", r"the lost entries \[0\] are deleted by one deletePartFiles"),
    ("receiver-lost-progress-commit-and-creation-both-stopped-by-full-storage", "partialEntriesChecked", 0, "deletePartFiles", r"the lost entries \[0\] are deleted by one deletePartFiles"),
    ("receiver-lost-progress-commit-and-creation-both-stopped-by-full-storage", "partialEntriesChecked", 0, "emitTrace entryRestarted", r"recorded as restarted \[0\] has one trace entryRestarted"),
    ("sender-source-changed-before-a-chunk-restarts-the-entry", "sessionOpened", 2, "send entryRestart", r"the resume sends entryRestart for the entries"),
    ("sender-happy-path", "entryDigestComputed", 0, "startTimer entryBatch", r"is pending without the entryBatch timer"),
    ("sender-unreadable-source-retries-three-times", "chunkReadFailed", 0, "startTimer sourceReadRetry0", r"could not be read and has no retry timer"),
    ("receiver-durability-order", "journalCommitted", 3, "send chunkAcknowledgementBatch", r"name other chunks than the closed batches"),
    ("receiver-durability-order", "journalCommitted", 3, "emitTrace chunkAcknowledged", r"each acknowledged chunk is traced once"),
    ("receiver-third-digest-failure-starts-the-batch-timer", "chunkFailed", 2, "startTimer acknowledgementBatch0", r"the batches that were empty before a chunk joined"),
    ("receiver-lost-storage-returns-with-lost-progress", "partialEntriesChecked", 0, "closeSession", r"the retention time runs in waitingForSender while a control session is open"),
    ("receiver-entry-digest-mismatch-restart-then-failure", "chunkStarted", 1, "createEntry", r"no createEntry is written for it"),
    ("receiver-third-digest-failure-starts-the-batch-timer", "chunkFailed", 0, "send chunkRejection", r"the third digestMismatch of entry 0"),
]


def step_positions(builder, kind_of_input):
    return [position for position, step in enumerate(builder.steps) if step["input"]["kind"] == kind_of_input]


def output_label(output):
    if output["kind"] == "emitTrace":
        return f"emitTrace {output['event']}"
    if output["kind"] == "sendControlMessage":
        return f"send {output['message']['type']}"
    if output["kind"] == "commitJournal":
        return f"commitJournal {output['records'][0]['kind']}"
    if "timerName" in output:
        return f"{output['kind']} {output['timerName']}"
    return output["kind"]


def omit(builder, kind_of_input, occurrence, label):
    position = step_positions(builder, kind_of_input)[occurrence]
    outputs = builder.steps[position]["expectedOutputs"]
    index = next(place for place, output in enumerate(outputs) if output_label(output) == label)
    replace_step(builder, position, expectedOutputs=[*outputs[:index], *outputs[index + 1:]])


def replace_outputs(builder, kind_of_input, occurrence, outputs):
    replace_step(builder, step_positions(builder, kind_of_input)[occurrence], expectedOutputs=outputs)


def replace_input_member(builder, kind_of_input, occurrence, **members):
    position = step_positions(builder, kind_of_input)[occurrence]
    replace_step(builder, position, input={**builder.steps[position]["input"], **members})


def replace_step(builder, position, **changes):
    builder.steps[position] = {**builder.steps[position], **changes, "via": None}
    del builder.steps[position + 1:]


def fail_at_the_first_mismatch(builder):
    positions = step_positions(builder, "entryDigestComputed")
    failure = builder.steps[positions[-1]]["expectedOutputs"]
    replace_outputs(builder, "entryDigestComputed", 0, failure)


def omit_all(kind_of_input, occurrence, *labels):
    def plant(builder):
        position = step_positions(builder, kind_of_input)[occurrence]
        outputs = builder.steps[position]["expectedOutputs"]
        replace_step(builder, position, expectedOutputs=[output for output in outputs if output_label(output) not in labels])
    return plant


def change(kind_of_input, occurrence, change_output):
    def plant(builder):
        position = step_positions(builder, kind_of_input)[occurrence]
        replace_step(builder, position, expectedOutputs=[change_output(output) for output in builder.steps[position]["expectedOutputs"]])
    return plant


def append_output(kind_of_input, occurrence, added):
    def plant(builder):
        position = step_positions(builder, kind_of_input)[occurrence]
        replace_step(builder, position, expectedOutputs=[*builder.steps[position]["expectedOutputs"], added])
    return plant


def with_end_beside_the_decision(output):
    if output["kind"] != "commitJournal" or output["records"][0]["kind"] != "decisionSent":
        return output
    return {**output, "records": [*output["records"], {"kind": "transferEnded", "outcome": "failed", "errorCode": "busy"}]}


def with_trace_member(event, **members):
    return lambda output: {**output, **members} if output.get("event") == event else output


def with_record_member(kind, **members):
    def changed(output):
        if output["kind"] != "commitJournal":
            return output
        return {**output, "records": [{**record, **members} if record["kind"] == kind else record for record in output["records"]]}
    return changed


def in_turn(first, second):
    return lambda output: second(first(output))


def split_the_commit_of_the_report(builder):
    position = step_positions(builder, "controlMessageReceived")[0]
    outputs = builder.steps[position]["expectedOutputs"]
    commit = next(output for output in outputs if output["kind"] == "commitJournal")
    kinds = sorted({record["kind"] for record in commit["records"]}, reverse=True)
    groups = [[record for record in commit["records"] if record["kind"] == kind] for kind in kinds]
    halves = [{**commit, "commitIdentifier": commit["commitIdentifier"] + number, "records": records} for number, records in enumerate(groups)]
    place = outputs.index(commit)
    replace_step(builder, position, expectedOutputs=[*outputs[:place], *halves, *outputs[place + 1:]])


def end_at_the_second_cancel(builder):
    ends = [send(cancel()), trace("transferCancelled", reason="userRequested"), ended("cancelled", reason="userRequested")]
    replace_step(builder, step_positions(builder, "userCommand")[1], state="cancelled", expectedOutputs=ends)


def commit_the_end_again(builder):
    again = builder.commit(record("transferEnded", outcome="cancelled", reason="userRequested", decision="accepted"))
    append_output("timerFired", 0, again)(builder)


CHANGED_STEPS = [
    ("receiver-entry-digest-mismatch-restart-then-failure", "the first mismatch fails the entry", fail_at_the_first_mismatch, r"input entryDigestComputed.*0 table branches fit"),
    ("receiver-manifest-commit-that-fails-for-storage-stops-the-commits-behind-it", "a manifest commit that fails for storage gives nothing", lambda builder: replace_outputs(builder, "journalCommitted", 3, []), r"input journalCommitted.*0 table branches fit"),
    ("receiver-failed-chunks-of-entries-with-an-outcome-are-acknowledged", "a chunk that is written differs from the verified one", lambda builder: replace_input_member(builder, "chunkFailed", 0, reason="differsFromVerified"), r"differsFromVerified is the result of a chunk that is compared"),
    ("sender-pause-rate-boundary-at-60000-ms", "the continue of the receiver changes nothing", omit_all("controlMessageReceived", 1, "commitJournal pauseChanged", "emitTrace transferContinued"), r"lack pauseChanged of the receiver without reasons"),
    ("sender-pause-survives-a-reconnect", "the idle data stream stays open in the pause", omit_all("userCommand", 0, "closeSession", "cancelTimer streamProgress1"), r"the idle data stream 1 is closed during a pause"),
    ("sender-growth-rejects-the-stream-below-115-percent", "the retired stream stays open", omit_all("controlMessageReceived", 1, "closeSession", "cancelTimer streamProgress2"), r"the retired data stream 2 is closed once it is idle"),
    ("receiver-durability-order", "an accepted decision ends the transfer", change("started", 0, with_end_beside_the_decision), r"the transferEnded record that stands with a decision other than accepted"),
    ("receiver-durability-order", "a commit without the end announces the end", append_output("journalCommitted", 0, {"kind": "transferEnded", "outcome": "completed"}), r"announces the end of the transfer and does not hold the transferEnded record"),
    ("receiver-lost-progress-commit-and-creation-both-stopped-by-full-storage", "the trace of the lost entry names another reason", change("partialEntriesChecked", 0, with_trace_member("entryRestarted", reason="sourceChanged")), r"each lost entry has one trace entryRestarted"),
    ("receiver-disk-full-pause-checks-and-continue", "the pause trace names another reason", change("chunkFailed", 0, with_trace_member("transferPaused", reason="storageUnavailable")), r"lack the trace transferPaused of the receiver for insufficientStorage"),
    ("sender-pause-rate-boundary-at-60000-ms", "the pause of the receiver is recorded with another reason", change("controlMessageReceived", 0, in_turn(with_record_member("pauseChanged", reasons=["storageUnavailable"]), with_trace_member("transferPaused", reason="storageUnavailable"))), r"lack pauseChanged of the receiver with"),
    ("sender-pending-restarts-are-confirmed-by-completed-and-failed-ranges", "the outcomes of the report have a commit of their own", split_the_commit_of_the_report, r"writes 2 commits"),
    ("receiver-cancel-after-a-storage-pause-ignores-a-second-cancel-and-the-old-check", "the second cancel ends the transfer before its commit is answered", end_at_the_second_cancel, r"state ending ignores the input userCommand.cancel"),
    ("receiver-cancel-after-a-storage-pause-ignores-a-second-cancel-and-the-old-check", "the old free space check commits transferEnded again", commit_the_end_again, r"state ending ignores the input timerFired.freeSpaceCheck"),
]
