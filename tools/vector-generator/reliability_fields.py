COMMON_INPUT_FIELDS = {"kind", "monotonicMilliseconds"}
RECEIVER_INPUT_FIELDS = {"uptimeMilliseconds"}
INPUT_FIELDS = {
    "started": ({"records"}, {"offer", "sessionIdentifier"}),
    "stopping": (set(), set()),
    "userCommand": ({"command"}, {"reason"}),
    "decisionMade": ({"decision", "trustSender"}, set()),
    "timerFired": ({"timerName"}, set()),
    "sessionOpened": ({"sessionIdentifier", "streamIndex"}, set()),
    "sessionClosed": ({"sessionIdentifier", "reason"}, {"failureKind", "errorCode", "jitterPermille"}),
    "connectFailed": ({"streamIndex", "reason", "jitterPermille"}, {"failureKind", "errorCode"}),
    "controlMessageReceived": ({"sessionIdentifier", "message"}, set()),
    "malformedMessageReceived": ({"sessionIdentifier"}, set()),
    "journalCommitted": ({"commitIdentifier", "result"}, set()),
    "networkChanged": (set(), set()),
    "peerSeen": (set(), set()),
    "manifestEntriesListed": ({"entries", "listingComplete"}, set()),
    "dataWritten": ({"sessionIdentifier", "byteCount"}, set()),
    "chunkSent": ({"sessionIdentifier", "entryIndex", "chunkIndex", "chunkLength", "chunkDigest"}, set()),
    "chunkReadFailed": ({"sessionIdentifier", "entryIndex", "chunkIndex", "reason"}, {"sizeBytes", "modifiedAtEpochMilliseconds"}),
    "chunkHashed": ({"entryIndex", "chunkIndex"}, {"chunkDigest", "reason", "sizeBytes", "modifiedAtEpochMilliseconds"}),
    "sourceInspected": ({"entryIndex"}, {"sizeBytes", "modifiedAtEpochMilliseconds", "reason"}),
    "entryDigestComputed": ({"entryIndex", "entryDigest"}, set()),
    "chunkStarted": ({"sessionIdentifier", "entryIndex", "chunkIndex"}, set()),
    "chunkVerified": ({"sessionIdentifier", "entryIndex", "chunkIndex", "chunkLength", "chunkDigest"}, set()),
    "chunkFailed": ({"sessionIdentifier", "entryIndex", "chunkIndex", "reason"}, set()),
    "entryCreated": ({"entryIndex", "result"}, {"savedRelativePath"}),
    "filesFlushed": ({"flushIdentifier", "result"}, set()),
    "entryPublished": ({"entryIndex"}, {"savedRelativePath", "errorCode"}),
    "freeSpaceChecked": ({"availableBytes"}, {"bytesStillToAllocate"}),
    "partialEntriesChecked": ({"lostEntryIndexes"}, set()),
    "storageStateChanged": ({"available"}, set()),
}
OUTPUT_FIELDS = {
    "openSession": {"streamIndex"},
    "closeSession": {"sessionIdentifier", "mode", "reason"},
    "sendControlMessage": {"sessionIdentifier", "message"},
    "startTimer": {"timerName", "clock", "delayMilliseconds"},
    "cancelTimer": {"timerName"},
    "listManifestEntries": {"fromEntryIndex"},
    "startChunk": {"sessionIdentifier", "entryIndex", "chunkIndex"},
    "hashChunk": {"entryIndex", "chunkIndex"},
    "inspectSource": {"entryIndex"},
    "computeEntryDigest": {"entryIndex"},
    "requestDecision": set(),
    "checkFreeSpace": set(),
    "setChunkDisposition": {"sessionIdentifier", "entryIndex", "chunkIndex", "disposition"},
    "createEntry": {"entryIndex"},
    "flushFiles": {"flushIdentifier", "entryIndexes"},
    "publishEntry": {"entryIndex"},
    "deletePartFiles": set(),
    "checkPartialEntries": {"entryIndexes"},
    "commitJournal": {"commitIdentifier", "records"},
    "emitTrace": {"event"},
    "transferEnded": {"outcome"},
}
OPTIONAL_OUTPUT_FIELDS = {
    "deletePartFiles": {"entryIndexes", "allWithoutOutcome"},
    "transferEnded": {"errorCode", "reason"},
    "emitTrace": {"transferIdentifier", "streamIndex", "entryIndex", "batchEntryCount", "chunkIndex", "byteCount", "chunkCount", "availableBytes", "verifiedEntryCount", "failedEntryCount", "restartCount", "decision", "pausedBy", "reason", "failureKind", "errorCode", "attempt", "delayMilliseconds"},
}


def difference_problems(label, missing, extra):
    problems = []
    if missing:
        problems.append(f"{label} lacks {sorted(missing)}")
    if extra:
        problems.append(f"{label} has {sorted(extra)}")
    return problems


def input_field_problems(role_name, step_input):
    kind = step_input.get("kind")
    if kind not in INPUT_FIELDS:
        return [f"unknown input kind {kind}"]
    required, optional = INPUT_FIELDS[kind]
    common = COMMON_INPUT_FIELDS | (RECEIVER_INPUT_FIELDS if role_name == "receiver" else set())
    present = set(step_input)
    missing = (required | common) - present
    extra = present - required - optional - common
    return difference_problems(f"input {kind}", missing, extra)


def output_field_problems(output):
    kind = output.get("kind")
    if kind not in OUTPUT_FIELDS:
        return [f"unknown output kind {kind}"]
    required = OUTPUT_FIELDS[kind] | {"kind"}
    optional = OPTIONAL_OUTPUT_FIELDS.get(kind, set())
    present = set(output)
    missing = required - present
    extra = present - required - optional
    return difference_problems(f"output {kind}", missing, extra)
