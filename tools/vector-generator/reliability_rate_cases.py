from reliability_builder import CONTROL, close_session, ended, plain, record, send, start_timer, trace
from reliability_messages import error_message, pause, simple
from reliability_receiver_cases import committed
from reliability_receiver_edge_cases import fails_with
from reliability_receiver_flow_cases import ready_with_two_entries, settle
from reliability_sender_flow_cases import restarted_sender, stored_records

MESSAGES_PER_WINDOW = 60
WINDOW_MILLISECONDS = 60000
DENSE_OFFSETS = list(range(MESSAGES_PER_WINDOW))
PAST_OFFSETS = [*DENSE_OFFSETS, MESSAGES_PER_WINDOW]
BOUNDARY_OFFSETS = [*DENSE_OFFSETS, WINDOW_MILLISECONDS, WINDOW_MILLISECONDS + 1, WINDOW_MILLISECONDS + 1]


def sender_in_resuming(identifier, title):
    builder = restarted_sender(identifier, title, stored_records())
    builder.step("sessionOpened", "resuming", [plain("cancelTimer", timerName="timedWindow"), start_timer("sessionStable", 60000), send(simple("transferResumeRequest"))], sessionIdentifier=CONTROL, streamIndex=0)
    return builder


def sender_message(builder, number, after):
    if number % 2:
        builder.message(pause(), "resuming", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["userRequested"])), trace("transferPaused", pausedBy="receiver", reason="userRequested")], after=after)
    else:
        builder.message(simple("transferContinue"), "resuming", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), trace("transferContinued", pausedBy="receiver")], after=after)


def sender_failure(builder, number, after):
    message = pause() if number % 2 else simple("transferContinue")
    outputs = [send(error_message("limitExceeded")), builder.commit(record("transferEnded", outcome="failed", errorCode="limitExceeded")), close_session(CONTROL, "graceful", "completed"), trace("transferFailed", errorCode="limitExceeded"), ended("failed", "limitExceeded")]
    builder.message(message, "failed", outputs, via="past the pause message rate", after=after)


def receiver_message(builder, number, after):
    if number % 2:
        builder.message(pause(), "paused", [builder.commit(record("pauseChanged", pausedBy="sender", reasons=["userRequested"])), trace("transferPaused", pausedBy="sender", reason="userRequested")], after=after)
    else:
        builder.message(simple("transferContinue"), "receiving", [builder.commit(record("pauseChanged", pausedBy="sender", reasons=[])), trace("transferContinued", pausedBy="sender")], after=after)
    committed(builder, builder.commits, "paused" if number % 2 else "receiving", after=0)


def receiver_failure(builder, number, after):
    final, outputs = fails_with(builder, "limitExceeded")
    builder.message(pause() if number % 2 else simple("transferContinue"), "ending", outputs, via="past the pause message rate", after=after)
    settle(builder, final, "failed", [send(error_message("limitExceeded")), trace("transferFailed", errorCode="limitExceeded"), ended("failed", "limitExceeded")])


def run_messages(builder, within, past, offsets):
    first_time = builder.time + 1
    for position, offset in enumerate(offsets):
        stable = builder.timer_dues.get("sessionStable")
        if stable is not None and stable[1] <= first_time + offset:
            builder.step("timerFired", "resuming", [], timerName="sessionStable")
        after = first_time + offset - builder.time
        (past if position == len(offsets) - 1 else within)(builder, position + 1, after)
    return builder


def rate_builders():
    sender_dense = run_messages(sender_in_resuming("sender-pause-rate-past-60-in-60-seconds", "The 61st transferPause or transferContinue less than 60,000 ms after the first ends the transfer with limitExceeded and the same error"), sender_message, sender_failure, PAST_OFFSETS)
    sender_edge = run_messages(sender_in_resuming("sender-pause-rate-boundary-at-60000-ms", "A 61st message exactly 60,000 ms after the first is within the rate, so is the 62nd 60,000 ms after the second, and the 63rd, 59,999 ms after the third, ends the transfer"), sender_message, sender_failure, BOUNDARY_OFFSETS)
    receiver_dense = run_messages(ready_with_two_entries("receiver-pause-rate-past-60-in-60-seconds", "The 61st transferPause or transferContinue less than 60,000 ms after the first fails the transfer with limitExceeded and the same error"), receiver_message, receiver_failure, PAST_OFFSETS)
    receiver_edge = run_messages(ready_with_two_entries("receiver-pause-rate-boundary-at-60000-ms", "A 61st message exactly 60,000 ms after the first is within the rate, so is the 62nd 60,000 ms after the second, and the 63rd, 59,999 ms after the third, fails the transfer"), receiver_message, receiver_failure, BOUNDARY_OFFSETS)
    return [sender_dense, sender_edge, receiver_dense, receiver_edge]
