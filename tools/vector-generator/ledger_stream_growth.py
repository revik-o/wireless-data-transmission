from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import GROWTH_TIMER, STREAM_RECONNECT_TIMER
from transition_patterns import PROGRESS_TIMER, timer_family, timer_index

STALL_MILLISECONDS = 30000
STALLS_BEFORE_RETIRING = 3
GROWTH_GAIN_PERCENT = 115
PERCENT = 100


class StreamGrowth(LedgerPart):
    def __init__(self, configuration):
        self.maximum = configuration["maximumParallelStreams"]
        self.agreed = self.maximum
        self.acknowledged_at = {}
        self.stalls = {}
        self.out_of_use = set()
        self.retired = set()
        self.open_streams = set()
        self.waiting = set()
        self.window_bytes = 0
        self.window_counts = False
        self.settle_due = False
        self.rate = None
        self.trial = None

    def free_index(self):
        taken = self.open_streams | self.waiting | self.out_of_use
        return next((index for index in range(1, self.agreed) if index not in taken), None)

    def growth_outcome(self):
        if not self.window_counts:
            return "notCounted"
        if self.settle_due:
            return "settling"
        if self.trial is not None and PERCENT * self.window_bytes < GROWTH_GAIN_PERCENT * self.rate:
            return "rejected"
        return "opens" if self.free_index() is not None else "atMaximum"

    def stall_outcome(self, stream, time):
        recent = any(time - at <= STALL_MILLISECONDS for other, at in self.acknowledged_at.items() if other != stream)
        if not recent:
            return "none"
        return "third" if self.stalls.get(stream, 0) + 1 >= STALLS_BEFORE_RETIRING else "another"

    def required(self, step_input, state):
        if step_input["kind"] != "timerFired":
            return {}
        name, time = step_input["timerName"], step_input["monotonicMilliseconds"]
        if timer_family(name) == PROGRESS_TIMER and state in ("sending", "paused"):
            return {"stall": self.stall_outcome(timer_index(name), time)}
        if name == GROWTH_TIMER and state == "sending":
            return {"growth": self.growth_outcome()}
        return {}

    def observe_input(self, step_input, state_before, sessions):
        kind, time = step_input["kind"], step_input["monotonicMilliseconds"]
        stream = sessions.get(step_input.get("sessionIdentifier"))
        if kind == "started":
            self.remember_decision(next((record["decision"] for record in step_input["records"] if record["kind"] == "decisionReceived"), None))
        if kind == "sessionOpened":
            self.open_streams.add(step_input["streamIndex"])
            self.discard_window_for(step_input["streamIndex"], self.waiting)
        if kind == "connectFailed":
            self.discard_window_for(step_input["streamIndex"], self.waiting)
        if kind == "sessionClosed":
            self.open_streams.discard(stream)
            self.discard_window_for(stream, set())
        if kind == "dataWritten":
            self.window_bytes += step_input["byteCount"]
        if kind != "controlMessageReceived":
            return
        message = step_input["message"]
        if message["type"] == "transferDecision":
            self.remember_decision(message)
        if message["type"] == "chunkAcknowledgementBatch":
            self.acknowledged_at[stream] = time
            self.stalls[stream] = 0

    def remember_decision(self, decision):
        if decision is not None and decision["decision"] == "accepted":
            self.agreed = min(self.maximum, decision["maximumParallelStreams"])

    def discard_window_for(self, stream, waiting):
        waiting.discard(stream)
        if stream:
            self.window_counts = False

    def observe_timer(self, step_input, required):
        name = step_input["timerName"]
        if timer_family(name) == PROGRESS_TIMER and required.get("stall") in ("another", "third"):
            stream = timer_index(name)
            self.stalls[stream] = self.stalls.get(stream, 0) + 1
            if required["stall"] == "third":
                self.out_of_use.add(stream)
        if name == GROWTH_TIMER and "growth" in required:
            self.apply_growth(required["growth"])

    def apply_growth(self, outcome):
        if outcome == "settling":
            self.settle_due = False
        if outcome == "rejected":
            self.out_of_use.add(self.trial)
            self.retired.add(self.trial)
            self.trial = None
        if outcome in ("opens", "atMaximum"):
            self.rate, self.trial = self.window_bytes, None

    def observe_outputs(self, step_input, outputs, required):
        opened = [output["streamIndex"] for output in outputs if output["kind"] == "openSession" and output["streamIndex"] > 0]
        if required.get("growth") == "opens":
            if opened != [self.free_index()]:
                raise LedgerViolation(f"growth opens stream {opened} but the lowest free stream is {self.free_index()}")
            self.trial, self.settle_due = opened[0], True
        elif required.get("growth") and opened:
            raise LedgerViolation(f"growth outcome {required['growth']} opens streams {opened}")
        self.waiting |= set(opened)

    def end_step(self, step_input, outputs, state_after, running):
        restarted = any(output["kind"] == "startTimer" and output["timerName"] == GROWTH_TIMER for output in outputs)
        if restarted:
            self.window_bytes, self.window_counts = 0, True
            if not (step_input["kind"] == "timerFired" and step_input["timerName"] == GROWTH_TIMER):
                self.rate, self.trial, self.settle_due = None, None, True
        if GROWTH_TIMER in running:
            quiet = not self.waiting and not any(timer_family(name) == STREAM_RECONNECT_TIMER for name in running)
            self.window_counts = self.window_counts and state_after == "sending" and quiet
