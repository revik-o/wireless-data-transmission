from ledger_part import LedgerPart

PAUSE_MESSAGES = ("transferPause", "transferContinue")
PAUSE_RATE_STATES = {"sender": ("resuming", "sending", "paused"), "receiver": ("resuming", "receiving", "paused")}
PAUSE_RATE_LIMIT = 60
PAUSE_RATE_WINDOW_MILLISECONDS = 60000


class PauseRate(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.times = []

    def counts(self, step_input, state):
        return step_input["kind"] == "controlMessageReceived" and step_input["message"]["type"] in PAUSE_MESSAGES and state in PAUSE_RATE_STATES[self.role_name]

    def required(self, step_input, state):
        if not self.counts(step_input, state):
            return {}
        recent = self.times[-PAUSE_RATE_LIMIT:]
        past = len(recent) == PAUSE_RATE_LIMIT and step_input["monotonicMilliseconds"] - recent[0] < PAUSE_RATE_WINDOW_MILLISECONDS
        return {"pauseRate": "past" if past else "within"}

    def observe_input(self, step_input, state_before, sessions):
        if self.counts(step_input, state_before):
            self.times.append(step_input["monotonicMilliseconds"])
