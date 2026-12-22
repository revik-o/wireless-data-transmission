from ledger_part import LedgerPart

SESSION_INPUT_KINDS = ("controlMessageReceived", "malformedMessageReceived", "chunkSent", "dataWritten", "chunkReadFailed", "chunkStarted", "chunkVerified", "chunkFailed", "sessionClosed")


class ClosedSessions(LedgerPart):
    def __init__(self):
        self.closed = set()

    def is_stale(self, step_input):
        return step_input["kind"] in SESSION_INPUT_KINDS and step_input.get("sessionIdentifier") in self.closed

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "sessionOpened":
            self.closed.discard(step_input["sessionIdentifier"])
        if step_input["kind"] == "sessionClosed":
            self.closed.add(step_input["sessionIdentifier"])

    def observe_outputs(self, step_input, outputs, required):
        self.closed |= {output["sessionIdentifier"] for output in outputs if output["kind"] == "closeSession"}
