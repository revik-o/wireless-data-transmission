from ledger_part import LedgerPart
from ledger_vocabulary import OPEN_RECEIVER_STATES, STORAGE_RESULTS, UNAVAILABLE_REASON

COMMIT_INPUTS = {"filesFlushed": "flushed", "journalCommitted": "committed"}


class StorageResults(LedgerPart):
    def __init__(self, role_name, commits, writes):
        self.role_name = role_name
        self.commits = commits
        self.writes = writes

    def is_in_force(self):
        return any(reason in self.commits.reasons for reason in STORAGE_RESULTS)

    def is_paused_by(self, reason):
        return reason in STORAGE_RESULTS and reason in self.commits.reasons

    def is_third_write_failure_in_a_pause(self, step_input):
        third = self.writes.required(step_input, "receiving").get("writeCount") == "third"
        return third and self.is_paused_by(UNAVAILABLE_REASON)

    def commit_pause_of(self, step_input, state):
        if state not in OPEN_RECEIVER_STATES:
            return "new"
        if self.is_third_write_failure_in_a_pause(step_input):
            return "inForceWrite"
        return "inForce" if self.is_paused_by(step_input["result"]) else "new"

    def required(self, step_input, state):
        kind = step_input["kind"]
        if self.role_name != "receiver" or kind not in COMMIT_INPUTS or step_input["result"] == COMMIT_INPUTS[kind]:
            return {}
        return {"commitPause": self.commit_pause_of(step_input, state)}
