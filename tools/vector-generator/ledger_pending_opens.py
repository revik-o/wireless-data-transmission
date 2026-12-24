from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONTROL_STREAM_INDEX, SENDING_STATE

DATA_STREAM_INDEX = 1
MINIMUM_STREAMS_FOR_A_DATA_STREAM = 2
ANSWER_KINDS = ("sessionOpened", "connectFailed")
SEEN_STATES = ("connecting", "waitingForDevice")


class PendingOpens(LedgerPart):
    def __init__(self, role_name, streams):
        self.role_name = role_name
        self.streams = streams
        self.clear()

    def clear(self):
        self.waiting = set()
        self.open_sessions = {}
        self.state_before = None
        self.free_at_start = False

    def required(self, step_input, state):
        kind = step_input["kind"]
        seen = kind in ("peerSeen", "networkChanged") or (kind == "userCommand" and step_input["command"] == "retry")
        if self.role_name != "sender" or not seen or state not in SEEN_STATES:
            return {}
        return {"connectAttempt": "runs" if CONTROL_STREAM_INDEX in self.waiting else "none"}

    def observe_input(self, step_input, state_before, sessions):
        if self.role_name != "sender":
            return
        kind = step_input["kind"]
        self.state_before = state_before
        if kind == "started":
            self.clear()
            self.state_before = state_before
        if kind in ANSWER_KINDS:
            stream = step_input["streamIndex"]
            if stream not in self.waiting:
                raise LedgerViolation(f"{kind} answers no openSession of stream {stream}: the driver answers each openSession once and nothing else")
            self.waiting.discard(stream)
        self.free_at_start = DATA_STREAM_INDEX not in self.waiting
        if kind == "sessionOpened":
            self.open_sessions[step_input["sessionIdentifier"]] = step_input["streamIndex"]
        if kind == "sessionClosed":
            self.open_sessions.pop(step_input["sessionIdentifier"], None)

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "sender":
            return
        for output in outputs:
            if output["kind"] == "closeSession":
                self.open_sessions.pop(output["sessionIdentifier"], None)
            if output["kind"] == "openSession":
                stream = output["streamIndex"]
                if stream in self.waiting:
                    raise LedgerViolation(f"openSession of stream {stream} while an openSession of that stream is unanswered")
                self.waiting.add(stream)

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "sender" or self.state_before == SENDING_STATE or state_after != SENDING_STATE:
            return
        opened = any(output["kind"] == "openSession" and output["streamIndex"] == DATA_STREAM_INDEX for output in outputs)
        taken = DATA_STREAM_INDEX in self.open_sessions.values() or DATA_STREAM_INDEX in self.streams.out_of_use
        expected = self.streams.agreed >= MINIMUM_STREAMS_FOR_A_DATA_STREAM and self.free_at_start and not taken
        if opened != expected:
            raise LedgerViolation(f"startStreams {'opens' if opened else 'does not open'} stream 1; it is opened when it is neither open, waiting nor out of use")
