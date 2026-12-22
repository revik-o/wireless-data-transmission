from json_text import compact_text
from message_bases import EPOCH_MILLISECONDS, TRANSFER_IDENTIFIER
from strict_json import parse_document

CHUNK_FIELDS = ["transferIdentifier", "entryIndex", "chunkIndex", "streamIndex", "byteCount"]
REQUIRED_FIELDS = {
    "sessionOpened": ["streamIndex"],
    "handshakeCompleted": ["streamIndex"],
    "sessionClosed": ["streamIndex", "reason"],
    "offerSent": ["transferIdentifier"],
    "offerReceived": ["transferIdentifier"],
    "decisionSent": ["transferIdentifier", "decision"],
    "decisionReceived": ["transferIdentifier", "decision"],
    "manifestBatchSent": ["transferIdentifier", "entryIndex", "batchEntryCount"],
    "manifestBatchReceived": ["transferIdentifier", "entryIndex", "batchEntryCount"],
    "chunkSent": CHUNK_FIELDS,
    "chunkVerified": CHUNK_FIELDS,
    "chunkRejected": ["transferIdentifier", "entryIndex", "chunkIndex", "streamIndex", "reason"],
    "chunkAcknowledged": CHUNK_FIELDS,
    "journalCommitted": ["transferIdentifier", "chunkCount"],
    "entryEnded": ["transferIdentifier", "entryIndex"],
    "entryCompleted": ["transferIdentifier", "entryIndex"],
    "entryFailed": ["transferIdentifier", "entryIndex", "errorCode"],
    "entryRestarted": ["transferIdentifier", "entryIndex", "reason", "restartCount"],
    "entryUnavailable": ["transferIdentifier", "entryIndex", "reason"],
    "transferPaused": ["transferIdentifier", "pausedBy", "reason"],
    "transferContinued": ["transferIdentifier", "pausedBy"],
    "reconnectScheduled": ["transferIdentifier", "attempt", "delayMilliseconds"],
    "reconnectSucceeded": ["transferIdentifier"],
    "transferResumed": ["transferIdentifier"],
    "storageChecked": ["transferIdentifier", "availableBytes"],
    "networkChanged": [],
    "transferCompleted": ["transferIdentifier", "verifiedEntryCount", "failedEntryCount"],
    "transferCancelled": ["transferIdentifier"],
    "transferFailed": ["transferIdentifier", "errorCode"],
}
EXAMPLE_VALUES = {
    "transferIdentifier": TRANSFER_IDENTIFIER, "streamIndex": 1, "entryIndex": 3, "batchEntryCount": 5, "chunkIndex": 2,
    "byteCount": 8388608, "chunkCount": 4, "availableBytes": 1000000, "verifiedEntryCount": 2, "failedEntryCount": 0,
    "restartCount": 1, "decision": "accepted", "pausedBy": "receiver", "attempt": 2, "delayMilliseconds": 1500,
}
EXAMPLE_REASONS = {
    "sessionClosed": "peerClosed", "chunkRejected": "digestMismatch", "entryRestarted": "partialDataLost",
    "entryUnavailable": "sourceDeleted", "transferPaused": "storageUnavailable",
}
EXAMPLE_ERROR_CODES = {"entryFailed": "pathRejected", "transferFailed": "transferDeclined"}
SESSION_CLOSED_REASONS = (
    "completed", "duplicateSession", "superseded", "refused", "silenceTimeout", "writeStall", "peerClosed",
    "connectionRefused", "unreachable", "connectionReset", "networkLost", "protocolViolation", "unexpected",
)
CANCEL_REASONS = ("userRequested", "superseded", "limitExceeded", "clipboardItemUnavailable", "clipboardSyncDisabled")
ENTRY_ERROR_CODES = (
    "fileTooLargeForDestination", "pathRejected", "digestMismatch", "entryDigestMismatch", "sourceChanged",
    "sourceDeleted", "sourceUnreadable", "permissionDenied", "internalError",
)
TERMINAL_EVENTS = ("transferCompleted", "transferCancelled", "transferFailed")
DECLINE_ERROR_CODES = {"declined": "transferDeclined", "busy": "busy", "insufficientStorage": "insufficientStorage"}


def trace_line(event_name, implementation="kotlin", **changes):
    line = {"monotonicMilliseconds": 1234, "epochMilliseconds": EPOCH_MILLISECONDS, "implementation": implementation, "event": event_name}
    for field in REQUIRED_FIELDS[event_name]:
        line[field] = EXAMPLE_VALUES.get(field)
    if event_name in EXAMPLE_REASONS:
        line["reason"] = EXAMPLE_REASONS[event_name]
    if event_name in EXAMPLE_ERROR_CODES:
        line["errorCode"] = EXAMPLE_ERROR_CODES[event_name]
    line.update(changes)
    return {name: value for name, value in line.items() if value is not None}


def without(line, field):
    return {name: value for name, value in line.items() if name != field}


def valid_cases():
    events = list(REQUIRED_FIELDS)
    cases = [(f"{event} line", trace_line(event, "kotlin" if position % 2 else "rust")) for position, event in enumerate(events)]
    cases += [(f"sessionClosed with reason {reason}", trace_line("sessionClosed", reason=reason)) for reason in SESSION_CLOSED_REASONS]
    cases.append(("sessionClosed with failureKind and errorCode", trace_line("sessionClosed", reason="protocolViolation", failureKind="lowOrderKey", errorCode="malformedMessage")))
    cases.append(("transferCancelled without reason", trace_line("transferCancelled")))
    cases += [(f"transferCancelled with reason {reason}", trace_line("transferCancelled", reason=reason)) for reason in CANCEL_REASONS]
    cases += [(f"transferPaused with reason {reason}", trace_line("transferPaused", reason=reason)) for reason in ("userRequested", "insufficientStorage", "storageUnavailable")]
    cases += [(f"entryRestarted with reason {reason}", trace_line("entryRestarted", reason=reason)) for reason in ("sourceChanged", "entryDigestMismatch")]
    cases += [(f"entryUnavailable with reason {reason}", trace_line("entryUnavailable", reason=reason)) for reason in ("sourceUnreadable", "sourceChanged")]
    cases += [("chunkRejected with reason writeFailed", trace_line("chunkRejected", reason="writeFailed"))]
    cases += [(f"entryFailed with errorCode {code}", trace_line("entryFailed", errorCode=code)) for code in ENTRY_ERROR_CODES]
    cases += [(f"decisionSent with decision {decision}", trace_line("decisionSent", decision=decision)) for decision in DECLINE_ERROR_CODES]
    return [(name, line, "valid") for name, line in cases]


def missing_field_cases():
    cases = [(f"{event} without {field}", without(trace_line(event), field)) for event, fields in REQUIRED_FIELDS.items() for field in fields]
    cases += [(f"line without {field}", without(trace_line("networkChanged"), field)) for field in ("monotonicMilliseconds", "epochMilliseconds", "implementation", "event")]
    return cases


def wrong_field_cases():
    return [
        ("an unknown field", trace_line("networkChanged", surprise=1)),
        ("a file name field", trace_line("entryEnded", fileName="holiday.jpg")),
        ("a path field", trace_line("entryEnded", relativePath="a/b.jpg")),
        ("manifestBatchSent with entryCount instead of batchEntryCount", {**without(trace_line("manifestBatchSent"), "batchEntryCount"), "entryCount": 5}),
        ("manifestBatchSent with both entryCount and batchEntryCount", trace_line("manifestBatchSent", entryCount=5)),
        ("sessionClosed with reason connectionLost", trace_line("sessionClosed", reason="connectionLost")),
        ("sessionClosed with exception text as reason", trace_line("sessionClosed", reason="java.io.IOException: Connection reset")),
        ("entryEnded with a reason", trace_line("entryEnded", reason="completed")),
        ("chunkSent with a valid reason of another event", trace_line("chunkSent", reason="digestMismatch")),
        ("transferCompleted with a valid reason of another event", trace_line("transferCompleted", reason="userRequested")),
        ("chunkVerified with the valid reason digestMismatch of chunkRejected", trace_line("chunkVerified", reason="digestMismatch")),
        ("sessionOpened with the valid reason peerClosed of sessionClosed", trace_line("sessionOpened", reason="peerClosed")),
        ("transferResumed with the valid reason userRequested of transferCancelled", trace_line("transferResumed", reason="userRequested")),
        ("networkChanged with a reason", trace_line("networkChanged", reason="networkLost")),
        ("transferFailed with a reason", trace_line("transferFailed", reason="completed")),
        ("transferPaused with the reason completed", trace_line("transferPaused", reason="completed")),
        ("entryUnavailable with the reason userRequested", trace_line("entryUnavailable", reason="userRequested")),
        ("entryRestarted with the reason sourceDeleted", trace_line("entryRestarted", reason="sourceDeleted")),
        ("chunkRejected with the reason completed", trace_line("chunkRejected", reason="completed")),
        ("transferCancelled with the reason completed", trace_line("transferCancelled", reason="completed")),
        ("entryFailed with errorCode untrustedPeer", trace_line("entryFailed", errorCode="untrustedPeer")),
        ("transferFailed with an unknown errorCode", trace_line("transferFailed", errorCode="noSuchCode")),
        ("failureKind on chunkSent", trace_line("chunkSent", failureKind="lowOrderKey")),
        ("errorCode on offerSent", trace_line("offerSent", errorCode="busy")),
        ("errorCode on transferCancelled", trace_line("transferCancelled", errorCode="cancelled")),
        ("implementation java", trace_line("networkChanged", implementation="java")),
        ("an unknown event", trace_line("networkChanged", event="transferSneezed")),
        ("streamIndex 4", trace_line("sessionOpened", streamIndex=4)),
        ("attempt 0", trace_line("reconnectScheduled", attempt=0)),
        ("uppercase transferIdentifier", trace_line("offerSent", transferIdentifier=TRANSFER_IDENTIFIER.upper())),
    ]


def trace_line_cases():
    return valid_cases() + [(name, line, "invalid") for name, line in missing_field_cases() + wrong_field_cases()]


def run_lines(run_text):
    segments = run_text.split("\n")
    return segments[:-1]


def classify_trace_history(library, runs, classify_line):
    outcome = None
    last_run_is_terminated = False
    for run_text in runs:
        lines = run_lines(run_text)
        if any(classify_line(library, line) != "valid" for line in lines):
            return "invalid", None
        parsed = [parse_document(line).value for line in lines]
        terminal_positions = [position for position, line in enumerate(parsed) if line["event"] in TERMINAL_EVENTS]
        if terminal_positions not in ([], [len(parsed) - 1]) or not declined_decision_is_consistent(parsed):
            return "invalid", None
        last_run_is_terminated = bool(terminal_positions)
        outcome = parsed[-1]["event"] if terminal_positions else outcome
    return ("complete", outcome) if last_run_is_terminated else ("unfinished", None)


def declined_decision_is_consistent(parsed):
    declined = [DECLINE_ERROR_CODES[line["decision"]] for line in parsed if line["event"].startswith("decision") and line["decision"] in DECLINE_ERROR_CODES]
    final = parsed[-1] if parsed and parsed[-1]["event"] in TERMINAL_EVENTS else None
    return not (declined and final and (final["event"] != "transferFailed" or final["errorCode"] != declined[0]))


def run_text(lines, cut_tail=None):
    return "".join(compact_text(line) + "\n" for line in lines) + (cut_tail or "")


def sequence_cases():
    offer = [trace_line("offerSent"), trace_line("decisionReceived")]
    declined = trace_line("decisionReceived", decision="declined")
    completed, cancelled = trace_line("transferCompleted"), trace_line("transferCancelled", reason="userRequested")
    cut_line = compact_text(trace_line("chunkSent"))[:40]
    return [
        ("a completed transfer", [run_text([*offer, trace_line("chunkSent"), completed])], "complete", "transferCompleted"),
        ("a cancelled transfer", [run_text([*offer, cancelled])], "complete", "transferCancelled"),
        ("a declined transfer", [run_text([trace_line("offerSent"), declined, trace_line("transferFailed", errorCode="transferDeclined")])], "complete", "transferFailed"),
        ("a run without a terminal event, then a run that ends the transfer", [run_text(offer), run_text([trace_line("reconnectSucceeded"), completed])], "complete", "transferCompleted"),
        ("a last run without a terminal event", [run_text(offer), run_text([trace_line("reconnectSucceeded")])], "unfinished", None),
        ("an empty last run", [run_text(offer), ""], "unfinished", None),
        ("a last run whose last line is cut", [run_text([*offer, trace_line("chunkSent")], cut_line)], "unfinished", None),
        ("a terminal event that is cut, so dropped", [run_text(offer, compact_text(completed))], "unfinished", None),
        ("a cut line inside a run", [run_text(offer, cut_line + "\n") + run_text([completed])], "invalid", None),
        ("a sender repeats its terminal event in the next run", [run_text([*offer, completed]), run_text([trace_line("reconnectSucceeded"), completed])], "complete", "transferCompleted"),
        ("a receiver whose announced cancellation was not recorded ends as expired after a restart, and the last decides", [run_text([*offer, cancelled]), run_text([trace_line("reconnectSucceeded"), trace_line("transferFailed", errorCode="transferExpired")])], "complete", "transferFailed"),
        ("two terminal events in one run", [run_text([*offer, completed, cancelled])], "invalid", None),
        ("a line after the terminal event of a run", [run_text([*offer, completed, trace_line("networkChanged")])], "invalid", None),
        ("a declined transfer that ends cancelled", [run_text([trace_line("offerSent"), declined, cancelled])], "invalid", None),
        ("a declined transfer that fails with another code", [run_text([trace_line("offerSent"), declined, trace_line("transferFailed", errorCode="busy")])], "invalid", None),
    ]


def serialized(line):
    return compact_text(line)
