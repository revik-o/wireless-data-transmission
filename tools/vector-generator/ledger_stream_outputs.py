from ledger_outputs import given
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONTROL_STREAM_INDEX, GROWTH_TIMER, PAUSED_STATE, SENDING_STATE, STORAGE_RESULTS
from transition_patterns import PROGRESS_TIMER, timer_family, timer_index



class StreamOutputs(LedgerPart):
    def __init__(self, role_name, chunks, streams, reasons):
        self.role_name = role_name
        self.chunks = chunks
        self.streams = streams
        self.reasons = reasons
        self.growth_ended = False
        self.state_before = None
        self.required_values = {}
        self.named = None

    def observe_input(self, step_input, state_before, sessions):
        self.state_before = state_before
        self.required_values = {}
        self.named = None
        kind = step_input["kind"]
        if kind == "started" or (kind == "sessionOpened" and step_input["streamIndex"] == CONTROL_STREAM_INDEX):
            self.growth_ended = False
        if kind == "connectFailed" and step_input["streamIndex"] != CONTROL_STREAM_INDEX and step_input.get("reason") == "refused":
            self.growth_ended = True

    def observe_outputs(self, step_input, outputs, required):
        self.named = required.get("named")

    def lists_the_close_of_idle_streams(self, step_input):
        kind = step_input.get("message", {}).get("type", step_input["kind"])
        if kind == "userCommand":
            return step_input["command"] == "pause" and self.state_before == SENDING_STATE
        if kind == "chunkAcknowledgementBatch":
            return self.named == "some"
        return kind in ("chunkSent", "transferPause")

    def observe_timer(self, step_input, required):
        self.required_values = required
        if required.get("stall") == "third" or required.get("growth") in ("rejected", "atMaximum"):
            self.growth_ended = True

    def require(self, condition, rule):
        if not condition:
            raise LedgerViolation(f"{rule} (PROTOCOL.md 7.14 streams)")

    def check_start_of_streams(self, running):
        if self.streams.agreed >= 3 and not self.growth_ended:
            self.require(GROWTH_TIMER in running, "a start of the streams starts the growth window")

    def check_stall(self, step_input, outputs, state_after):
        stream = timer_index(step_input["timerName"])
        if self.required_values.get("stall") == "another" and state_after == SENDING_STATE and stream not in self.streams.retired:
            self.require(stream in {output["streamIndex"] for output in given(outputs, "openSession")}, f"the stalled stream {stream} is opened again")

    def check_closes(self, step_input, state_after):
        paused = state_after == PAUSED_STATE and self.lists_the_close_of_idle_streams(step_input)
        stored = any(reason in STORAGE_RESULTS for reason in self.reasons.of("receiver"))
        for stream in self.chunks.sessions:
            if stream == CONTROL_STREAM_INDEX or self.chunks.in_progress.get(stream):
                continue
            unacknowledged = self.chunks.unacknowledged.get(stream)
            if paused:
                self.require(unacknowledged and not stored, f"the idle data stream {stream} is closed during a pause")
            if state_after == SENDING_STATE and stream in self.streams.retired:
                self.require(unacknowledged, f"the retired data stream {stream} is closed once it is idle")

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "sender":
            return
        if state_after == SENDING_STATE != self.state_before:
            self.check_start_of_streams(running)
        if step_input["kind"] == "timerFired" and timer_family(step_input["timerName"]) == PROGRESS_TIMER:
            self.check_stall(step_input, outputs, state_after)
        self.check_closes(step_input, state_after)
