from ledger_done_entries import range_indexes
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import RESTART_APPLIED_RECORD


class CommittedRestarts(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.committed, self.open = {}, {}

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.open = {}
            self.committed = {record["entryIndex"]: record["restartCount"] for record in step_input["records"] if record["kind"] == RESTART_APPLIED_RECORD}
        if kind == "journalCommitted":
            restarts = self.open.pop(step_input["commitIdentifier"], {})
            if step_input["result"] == "committed":
                self.committed.update(restarts)

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "receiver":
            return
        for output in outputs:
            if output["kind"] == "commitJournal":
                self.open[output["commitIdentifier"]] = {record["entryIndex"]: record["restartCount"] for record in output["records"] if record["kind"] == RESTART_APPLIED_RECORD}
            if output["kind"] == "sendControlMessage" and output["message"]["type"] == "resumeState":
                self.check_page(output["message"])

    def check_page(self, message):
        listed = {partial["entryIndex"]: partial["restartCount"] for partial in message["partialEntries"]}
        done = range_indexes(message)
        for index, count in listed.items():
            if count != self.committed.get(index, 0):
                raise LedgerViolation(f"resumeState reports restartCount {count} of entry {index} and the committed count is {self.committed.get(index, 0)} (PROTOCOL.md 7.3 step 9)")
        missing = [index for index, count in self.committed.items() if count and index not in listed and index not in done]
        if missing and message["resumeStateComplete"]:
            raise LedgerViolation(f"resumeState leaves out the restarted entries {missing}")
