from transition_walker import WalkViolation

TERMINAL_STATES = ("completed", "cancelled", "failed")
MONOTONIC_CLOCK = "monotonic"
UPTIME_CLOCK = "uptime"
CLOCK_FIELDS = {MONOTONIC_CLOCK: "monotonicMilliseconds", UPTIME_CLOCK: "uptimeMilliseconds"}


class RunningTimers:
    def __init__(self):
        self.timers = {}
        self.last_clock = {}

    @property
    def running(self):
        return frozenset(self.timers)

    def reading(self, step_input, clock):
        return step_input.get(CLOCK_FIELDS[clock])

    def apply_input(self, step_input):
        for clock in CLOCK_FIELDS:
            reading = self.reading(step_input, clock)
            if reading is None:
                continue
            if reading < self.last_clock.get(clock, reading):
                raise WalkViolation(f"the {clock} clock goes backwards to {reading}")
            self.last_clock[clock] = reading
        fired = step_input["timerName"] if step_input["kind"] == "timerFired" else None
        if fired is not None:
            self.check_fire(step_input, fired)
        self.check_skipped(step_input, fired)
        if fired is not None:
            del self.timers[fired]

    def check_fire(self, step_input, fired):
        if fired not in self.timers:
            raise WalkViolation(f"timerFired {fired} for a timer that does not run")
        clock, due = self.timers[fired]
        reading = self.reading(step_input, clock)
        if reading < due:
            raise WalkViolation(f"timerFired {fired} arrives {due - reading} ms before it is due")

    def check_skipped(self, step_input, fired):
        for name, (clock, due) in self.timers.items():
            reading = self.reading(step_input, clock)
            if name != fired and reading is not None and reading > due:
                raise WalkViolation(f"timer {name} was due at {due} on the {clock} clock and its fire is skipped at {reading}")

    def apply_outputs(self, step_input, outputs, state):
        for output in outputs:
            if output["kind"] == "startTimer":
                clock = output["clock"]
                self.timers[output["timerName"]] = (clock, self.reading(step_input, clock) + output["delayMilliseconds"])
            if output["kind"] == "cancelTimer":
                if output["timerName"] not in self.timers:
                    raise WalkViolation(f"cancelTimer {output['timerName']} for a timer that does not run")
                del self.timers[output["timerName"]]
        if state in TERMINAL_STATES:
            self.timers.clear()
