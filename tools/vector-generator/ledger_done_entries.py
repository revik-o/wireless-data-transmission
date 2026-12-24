from ledger_part import LedgerPart, LedgerViolation

CONTROL_STREAM_INDEX = 0
DONE_RANGES = ("completedEntryIndexRanges", "failedEntryIndexRanges")
COMPLETION_STATES = ("sending", "paused", "cancelling")
OUTCOME_RECORD = "entryOutcomeReceived"
UNAVAILABLE = "entryUnavailable"


def range_indexes(page):
    return {index for name in DONE_RANGES for first, last in page[name] for index in range(first, last + 1)}


class DoneEntries(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.clear()

    def clear(self):
        self.journaled, self.reported, self.unavailable = set(), set(), set()
        self.pending = set()
        self.control_sessions = set()
        self.expected_records = None

    def outcomes(self):
        return self.journaled | self.reported

    def is_done(self, entry_index):
        return entry_index in self.outcomes() or entry_index in self.unavailable

    def state_of(self, entry_index):
        return "done" if self.is_done(entry_index) else "open"

    def required(self, step_input, state):
        if self.role_name != "sender" or step_input["kind"] != "chunkReadFailed" or state not in ("sending", "paused"):
            return {}
        return {"entry": self.state_of(step_input["entryIndex"])}

    def observe_input(self, step_input, state_before, sessions):
        if self.role_name != "sender":
            return
        kind, session = step_input["kind"], step_input.get("sessionIdentifier")
        self.expected_records = None
        if kind == "started":
            self.clear()
            self.journaled = {record["entryIndex"] for record in step_input["records"] if record["kind"] == OUTCOME_RECORD}
        if kind == "sessionOpened" and step_input["streamIndex"] == CONTROL_STREAM_INDEX:
            self.pending = set()
            self.control_sessions.add(session)
        if kind == "sessionClosed" and session in self.control_sessions:
            self.pending = set()
        if kind == "controlMessageReceived":
            self.receive(step_input["message"], state_before)

    def receive(self, message, state_before):
        if message["type"] == "resumeState" and state_before == "resuming":
            self.pending |= range_indexes(message)
            if message["resumeStateComplete"]:
                self.reported, self.unavailable, self.pending = self.pending, set(), set()
        if message["type"] == "entryCompletionBatch" and state_before in COMPLETION_STATES:
            self.expected_records = [entry["entryIndex"] for entry in message["entries"] if entry["entryIndex"] not in self.outcomes()]

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "sender":
            return
        records = [record for output in outputs if output["kind"] == "commitJournal" for record in output["records"]]
        recorded = [record["entryIndex"] for record in records if record["kind"] == OUTCOME_RECORD]
        if self.expected_records is not None and recorded != self.expected_records:
            raise LedgerViolation(f"entryCompletionBatch journals the outcomes of the entries {recorded} and the entries without an outcome are {self.expected_records}")
        self.journaled |= set(recorded)
        self.unavailable |= {record["entryIndex"] for record in records if record["kind"] == "entryUnavailableSent"}
        self.unavailable |= {output["message"]["entryIndex"] for output in outputs if output["kind"] == "sendControlMessage" and output["message"]["type"] == UNAVAILABLE}
        for output in outputs:
            if output["kind"] in ("startChunk", "hashChunk") and self.is_done(output["entryIndex"]):
                raise LedgerViolation(f"{output['kind']} names entry {output['entryIndex']}, which is done")
