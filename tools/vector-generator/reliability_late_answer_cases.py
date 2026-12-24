from reliability_builder import CONTROL, cancel_timer, close_session, open_session, start_timer, trace
from reliability_done_entry_cases import lose_control_alone
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, resume_page
from reliability_report_cases import list_from, resumed_sender, start_chunk, stored
from reliability_sender_cases import DATA_ONE
from reliability_sender_flow_cases import reconnect_after_accept


def resumed_again(identifier, title):
    builder = resumed_sender(identifier, title, stored([FIRST_ENTRY, SECOND_ENTRY]))
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    lose_control_alone(builder)
    return reconnect_after_accept(builder, first_session=False)


def failed_late_answer():
    builder = resumed_again("sender-data-stream-that-fails-after-the-control-session-is-lost-opens-again", "The openSession of stream 1 fails only after the control session was lost: connectFailed in resuming gives nothing, and the stream is opened again after the last page")
    builder.step("connectFailed", "resuming", [], streamIndex=1, reason="connectionReset", jitterPermille=0)
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    return [builder]


def unanswered_open():
    builder = resumed_again("sender-unanswered-data-stream-is-not-opened-twice", "The openSession of stream 1 is still unanswered after the resume: no second openSession, and the late session is used")
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), start_chunk(0, 0)], via="no pause")
    builder.step("sessionOpened", "sending", [start_timer("streamProgress1", 30000), start_chunk(1, 0, DATA_ONE)], sessionIdentifier=DATA_ONE, streamIndex=1)
    return [builder]


def late_session():
    builder = resumed_again("sender-late-data-session-is-closed-and-opened-again", "The data session of an openSession from before the control session was lost opens in resuming: it is closed, and the stream is opened again after the last page")
    builder.step("sessionOpened", "resuming", [close_session(DATA_ONE)], sessionIdentifier=DATA_ONE, streamIndex=1)
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    return [builder]


def failed_answer_before_the_reconnect():
    builder = resumed_sender("sender-data-stream-that-fails-while-reconnecting-is-not-taken-for-the-control-stream", "The openSession of stream 1 fails in connecting: no trace and no second backoff, and the stream is opened again after the last page of the next report", stored([FIRST_ENTRY, SECOND_ENTRY]))
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    builder.step("sessionClosed", "connecting", [
        trace("sessionClosed", streamIndex=0, reason="peerClosed"), cancel_timer("sessionStable"),
        start_timer("timedWindow", 900000), start_timer("reconnect", 800), trace("reconnectScheduled", attempt=1, delayMilliseconds=800)], sessionIdentifier=CONTROL, reason="peerClosed", jitterPermille=0)
    builder.step("connectFailed", "connecting", [], streamIndex=1, reason="connectionReset", jitterPermille=0)
    builder.step("timerFired", "connecting", [open_session(0)], timerName="reconnect")
    reconnect_after_accept(builder, first_session=False)
    builder.message(resume_page(True), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    return [builder]


def late_answer_builders():
    return [*failed_late_answer(), *unanswered_open(), *late_session(), *failed_answer_before_the_reconnect()]
