from ledger_part import LedgerPart
from ledger_vocabulary import CLEARING_RECORDS

WRITE_FAILURES_BEFORE_PAUSE = 3
BATCH_FAILURE_RESULTS = {"filesFlushed": "writeFailed", "journalCommitted": "failed"}


class WriteFailures(LedgerPart):
    def __init__(self, role_name, batches, settled, discarded):
        self.role_name = role_name
        self.discarded = discarded
        self.batches = batches
        self.settled = settled
        self.failures = {}
        self.reasons = []

    def counted(self, chunks):
        counts = dict(self.failures)
        for chunk in chunks:
            counts[chunk] = counts.get(chunk, 0) + 1
        return counts

    def outcome(self, counts, chunks):
        return "third" if any(counts[chunk] >= WRITE_FAILURES_BEFORE_PAUSE for chunk in chunks) else "low"

    def failed_chunks(self, step_input):
        written = step_input["kind"] == "chunkFailed" and step_input["reason"] == "writeFailed" and not self.discarded.is_unacknowledged(step_input)
        if written and not self.settled.is_settled(step_input["entryIndex"]):
            return [(step_input["entryIndex"], step_input["chunkIndex"])]
        if step_input["kind"] in BATCH_FAILURE_RESULTS and step_input["result"] == BATCH_FAILURE_RESULTS[step_input["kind"]]:
            return self.batches.failure_chunks(step_input)
        return []

    def required(self, step_input, state):
        if self.role_name != "receiver" or state not in ("receiving", "paused"):
            return {}
        chunks = self.failed_chunks(step_input)
        return {"writeCount": self.outcome(self.counted(chunks), chunks)} if chunks else {}

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.failures, self.reasons = {}, []
        for chunk in self.batches.committed_now:
            self.failures.pop(chunk, None)

    def observe_outputs(self, step_input, outputs, required):
        if "writeCount" in required:
            self.failures = self.counted(self.failed_chunks(step_input))
        for output in outputs:
            if output["kind"] == "commitJournal":
                for entry in output["records"]:
                    self.observe_record(entry)

    def observe_record(self, entry):
        if entry["kind"] in CLEARING_RECORDS:
            self.failures = {chunk: count for chunk, count in self.failures.items() if chunk[0] != entry["entryIndex"]}
        if entry["kind"] == "pauseChanged" and entry["pausedBy"] == "receiver":
            if len(entry["reasons"]) < len(self.reasons):
                self.failures.clear()
            self.reasons = entry["reasons"]
