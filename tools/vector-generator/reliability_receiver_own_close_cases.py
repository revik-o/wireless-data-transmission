from reliability_builder import CONTROL, cancel_timer, close_session, ended, plain, record, trace
from reliability_messages import simple
from reliability_receiver_cases import committed, retention_started
from reliability_receiver_lifecycle_cases import FIRST_RUN_UPTIME, persist_retention, restarted_receiver, stored_records

RETENTION_MILLISECONDS = 900000
CONSUMED_BEFORE_THE_SESSION = 1000
REMAINING_MILLISECONDS = RETENTION_MILLISECONDS - CONSUMED_BEFORE_THE_SESSION
PERSISTS_BEFORE_EXPIRY = 14


def resumed_control_session(identifier, title):
    builder = restarted_receiver(identifier, title, stored_records())
    consumed = builder.commit(record("retentionConsumed", retentionMilliseconds=CONSUMED_BEFORE_THE_SESSION))
    builder.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), consumed], sessionIdentifier=CONTROL, streamIndex=0, uptimeMilliseconds=FIRST_RUN_UPTIME + CONSUMED_BEFORE_THE_SESSION)
    committed(builder, builder.commits, "waitingForSender")
    return builder


def early_chunk_then_expiry(builder):
    outputs = [close_session(CONTROL, "abort", "protocolViolation"), *retention_started(REMAINING_MILLISECONDS)]
    builder.step("chunkStarted", "waitingForSender", outputs, sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    builder.step("sessionClosed", "waitingForSender", [], sessionIdentifier=CONTROL, reason="protocolViolation")
    return expiry(builder)


def expiry(builder):
    persist_retention(builder, PERSISTS_BEFORE_EXPIRY, CONSUMED_BEFORE_THE_SESSION, answered=True)
    final = builder.commit(record("transferEnded", outcome="failed", errorCode="transferExpired", decision="accepted"))
    builder.step("timerFired", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], timerName="retention")
    committed(builder, final["commitIdentifier"], "failed", [trace("transferFailed", errorCode="transferExpired"), ended("failed", "transferExpired")])
    return builder


def before_the_resume_request():
    builder = resumed_control_session("receiver-chunk-before-the-resume-request-starts-the-retention-time", "A chunk on the control session before the transferResumeRequest closes that session, the retention time starts at once, and the transfer expires when the sender stays away")
    return early_chunk_then_expiry(builder)


def before_the_last_resume_page():
    builder = resumed_control_session("receiver-chunk-before-the-last-resume-page-starts-the-retention-time", "A chunk on the control session before the last resumeState page closes that session, the retention time starts at once, and the transfer expires when the sender stays away")
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    return early_chunk_then_expiry(builder)


def refused_record_while_resuming():
    builder = resumed_control_session("receiver-refused-record-while-resuming-starts-the-retention-time", "The driver ends the control session at a refused record while resuming: the machine gets sessionClosed, the retention time starts, and the transfer expires when the sender stays away")
    builder.message(simple("transferResumeRequest"), "resuming", [plain("checkPartialEntries", entryIndexes=[])])
    outputs = [trace("sessionClosed", streamIndex=0, reason="protocolViolation"), *retention_started(REMAINING_MILLISECONDS)]
    builder.step("sessionClosed", "waitingForSender", outputs, sessionIdentifier=CONTROL, reason="protocolViolation", via="in resuming, receiving or paused")
    return expiry(builder)


def receiver_own_close_builders():
    return [before_the_resume_request(), before_the_last_resume_page(), refused_record_while_resuming()]
