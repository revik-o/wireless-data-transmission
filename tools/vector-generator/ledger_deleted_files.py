from ledger_outputs import given, journal_records, traced
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import DECISION_RECORD, ENDING_STATE, OUTCOME_RECORDED, RESTART_APPLIED_RECORD, TRANSFER_END_RECORD

LOST_REASON = "partialDataLost"


class DeletedFiles(LedgerPart):
    def __init__(self, role_name, manifest, outcomes, repeats):
        self.role_name = role_name
        self.repeats = repeats
        self.manifest = manifest
        self.outcomes = outcomes
        self.state_before = None

    def observe_input(self, step_input, state_before, sessions):
        self.state_before = state_before

    def require(self, condition, rule):
        if not condition:
            raise LedgerViolation(f"{rule} (PROTOCOL.md 7.14)")

    def check_lost_entries(self, outputs, deletions, lost):
        self.require(deletions == ([lost] if lost else []), f"the lost entries {lost} are deleted by one deletePartFiles, not by {deletions}")
        traces = [(trace["entryIndex"], trace["restartCount"]) for trace in traced(outputs, "entryRestarted") if trace["reason"] == LOST_REASON]
        expected = [(entry_index, self.manifest.restarts.get(entry_index, 0)) for entry_index in lost]
        self.require(traces == expected, f"each lost entry has one trace entryRestarted {expected}, not {traces}")

    def ends_without_completing(self, outputs):
        records = journal_records(outputs)
        decided = any(record["kind"] == DECISION_RECORD for record in records)
        return not decided and self.state_before != ENDING_STATE and any(record["kind"] == TRANSFER_END_RECORD and record["outcome"] != "completed" for record in records)

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver":
            return
        deletions = [output["entryIndexes"] for output in given(outputs, "deletePartFiles") if "entryIndexes" in output]
        deleted = {entry_index for entry_indexes in deletions for entry_index in entry_indexes}
        records = self.repeats.first_issued
        owed = [record["entryIndex"] for record in records if record["kind"] == OUTCOME_RECORDED and record["outcome"] == "failed" and self.manifest.kinds.get(record["entryIndex"]) == "file"]
        owed += [record["entryIndex"] for record in records if record["kind"] == RESTART_APPLIED_RECORD]
        self.require(set(owed) <= deleted, f"the part files of the failed or restarted entries {owed} are deleted, not those of {sorted(deleted)}")
        if step_input["kind"] == "partialEntriesChecked" and self.outcomes.lost is not None:
            self.check_lost_entries(outputs, deletions, self.outcomes.lost)
        if self.ends_without_completing(outputs):
            self.require(any(output.get("allWithoutOutcome") for output in given(outputs, "deletePartFiles")), "a transfer that does not complete deletes the part files without an outcome")
