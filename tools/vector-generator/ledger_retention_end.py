from ledger_outputs import journal_records
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import RETENTION_TIMER, TRANSFER_END_RECORD

CONSUMED_RECORD = "retentionConsumed"
EXPECTED_ENDS = {"only": (False, "completed", None), "more": (True, "failed", "transferExpired")}


class RetentionEnd(LedgerPart):
    def __init__(self, role_name, manifest, outcomes):
        self.role_name = role_name
        self.manifest = manifest
        self.outcomes = outcomes

    def owes_only_the_end(self):
        return self.manifest.complete and all(index in self.outcomes.committed for index in range(self.manifest.next_expected))

    def required(self, step_input, state):
        if self.role_name != "receiver" or step_input["kind"] != "timerFired" or step_input["timerName"] != RETENTION_TIMER or state != "waitingForSender":
            return {}
        return {"owedExchange": "only" if self.owes_only_the_end() else "more"}

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver" or step_input["kind"] != "stopping" or RETENTION_TIMER not in running:
            return
        if not journal_records(outputs, CONSUMED_RECORD):
            raise LedgerViolation("a stop while the retention time runs journals retentionConsumed (PROTOCOL.md 7.14 stopping)")

    def observe_outputs(self, step_input, outputs, required):
        if "owedExchange" not in required:
            return
        deletes = any(output["kind"] == "deletePartFiles" for output in outputs)
        ends = [record for output in outputs if output["kind"] == "commitJournal" for record in output["records"] if record["kind"] == TRANSFER_END_RECORD]
        actual = [(deletes, record["outcome"], record.get("errorCode")) for record in ends]
        expected = EXPECTED_ENDS[required["owedExchange"]]
        if actual != [expected]:
            raise LedgerViolation(f"the end of the retention time gives (deletes part files, outcome, error code) {actual} and the journal gives {expected} (PROTOCOL.md 7.3 step 5)")
