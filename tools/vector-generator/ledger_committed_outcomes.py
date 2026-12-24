from ledger_part import LedgerPart, LedgerViolation
from resume_reference import merged_ranges

OUTCOME_RECORD = "entryOutcomeRecorded"
OUTCOME_ARRAYS = (("completedEntryIndexRanges", "verified"), ("failedEntryIndexRanges", "failed"))
UNAVAILABLE = "entryUnavailable"


class CommittedOutcomes(LedgerPart):
    def __init__(self, role_name, batches, restarts):
        self.role_name = role_name
        self.batches = batches
        self.restarts = restarts
        self.clear()

    def clear(self):
        self.recorded, self.committed, self.open = set(), {}, {}
        self.pages = []

    def required(self, step_input, state):
        message = step_input.get("message", {})
        if self.role_name != "receiver" or message.get("type") != UNAVAILABLE or state not in ("receiving", "paused"):
            return {}
        return {"outcome": "has" if message["entryIndex"] in self.recorded else "none"}

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.clear()
            self.committed = {record["entryIndex"]: record["outcome"] for record in step_input["records"] if record["kind"] == OUTCOME_RECORD}
            self.recorded = set(self.committed)
        if kind == "journalCommitted":
            outcomes = self.open.pop(step_input["commitIdentifier"], {})
            if step_input["result"] == "committed":
                self.committed.update(outcomes)

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "receiver":
            return
        for output in outputs:
            if output["kind"] == "commitJournal":
                outcomes = {record["entryIndex"]: record["outcome"] for record in output["records"] if record["kind"] == OUTCOME_RECORD}
                self.open[output["commitIdentifier"]] = outcomes
                self.recorded |= set(outcomes)
            if output["kind"] == "sendControlMessage" and output["message"]["type"] == "resumeState":
                self.pages.append(output["message"])
                if output["message"]["resumeStateComplete"]:
                    self.check_report()

    def check_report(self):
        count = self.pages[-1]["manifestEntryCount"]
        for name, outcome in OUTCOME_ARRAYS:
            listed = [index for page in self.pages for first, last in page[name] for index in range(first, last + 1)]
            expected = sorted(index for index, committed in self.committed.items() if committed == outcome and index < count)
            if listed != expected:
                raise LedgerViolation(f"resumeState {name} name the entries {listed} and the committed outcomes are {expected} (PROTOCOL.md 7.3 step 9)")
        partials = {partial["entryIndex"]: partial["verifiedChunkIndexRanges"] for page in self.pages for partial in page["partialEntries"]}
        restarted = {index for index, restart_count in self.restarts.committed.items() if restart_count}
        verified = {entry_index for entry_index, _ in self.batches.committed}
        expected = sorted((verified | restarted) - set(self.committed))
        if sorted(partials) != expected:
            raise LedgerViolation(f"resumeState partialEntries name the entries {sorted(partials)} and the journal gives {expected} (PROTOCOL.md 7.3 step 9)")
        for entry_index, ranges in partials.items():
            chunks = merged_ranges(chunk_index for index, chunk_index in self.batches.committed if index == entry_index)
            if ranges != chunks:
                raise LedgerViolation(f"resumeState reports the chunk ranges {ranges} of entry {entry_index} and the committed chunks are {chunks}")
        self.pages = []
