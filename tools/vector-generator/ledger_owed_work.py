from chunk_geometry import chunk_count
from ledger_part import LedgerPart, LedgerViolation

END_RECORD = "entryEndRecorded"
REQUEST_RECORD = "entryRestartRequested"
APPLIED_RECORD = "entryRestartApplied"
OUTCOME_RECORD = "entryOutcomeRecorded"
RESUMING_STATE = "resuming"


class OwedWork(LedgerPart):
    def __init__(self, role_name, manifest, batches, outcomes):
        self.role_name = role_name
        self.manifest = manifest
        self.batches = batches
        self.outcomes = outcomes
        self.clear()

    def clear(self):
        self.ends, self.requests = set(), {}
        self.restarted = False
        self.expected = None

    def observe_records(self, records):
        for record in records:
            if record["kind"] == END_RECORD:
                self.ends.add(record["entryIndex"])
            if record["kind"] == REQUEST_RECORD:
                self.requests[record["entryIndex"]] = record["restartCount"]
            if record["kind"] == OUTCOME_RECORD:
                self.requests.pop(record["entryIndex"], None)
            if record["kind"] == APPLIED_RECORD:
                self.ends.discard(record["entryIndex"])
                if record["restartCount"] > self.requests.get(record["entryIndex"], record["restartCount"]):
                    del self.requests[record["entryIndex"]]

    def observe_input(self, step_input, state_before, sessions):
        if self.role_name != "receiver":
            return
        self.expected = None
        if step_input["kind"] == "started":
            self.clear()
            self.restarted = bool(step_input["records"])
            self.observe_records(step_input["records"])
        if step_input["kind"] == "partialEntriesChecked" and state_before == RESUMING_STATE:
            self.expected = True

    def without_outcome(self, entry_kind):
        return [index for index in sorted(self.manifest.kinds) if self.manifest.kinds[index] == entry_kind and index not in self.outcomes.recorded]

    def is_ready_for_its_digest(self, entry_index):
        chunks = range(chunk_count(self.manifest.sizes[entry_index]))
        return entry_index in self.ends and entry_index not in self.requests and all((entry_index, chunk_index) in self.batches.committed for chunk_index in chunks)

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "receiver":
            return
        self.observe_records([record for output in outputs if output["kind"] == "commitJournal" for record in output["records"]])
        if self.expected is None:
            return
        self.check_requests(outputs)
        self.check_owed(outputs)

    def check_requests(self, outputs):
        repeated = [output["message"]["entryIndex"] for output in outputs if output["kind"] == "sendControlMessage" and output["message"]["type"] == "entryRestartRequest"]
        if repeated != sorted(self.requests):
            raise LedgerViolation(f"the report repeats the restart requests of {repeated} and the pending ones are {sorted(self.requests)} (PROTOCOL.md 7.13 step 4)")

    def check_owed(self, outputs):
        directories = self.without_outcome("directory") if self.restarted else []
        digests = [index for index in self.without_outcome("file") if self.is_ready_for_its_digest(index)] if self.restarted else []
        self.restarted = False
        for kind, expected in (("createEntry", directories), ("computeEntryDigest", digests)):
            asked = [output["entryIndex"] for output in outputs if output["kind"] == kind]
            if asked != expected:
                raise LedgerViolation(f"{kind} of the first report after a start names the entries {asked} and the stopped process owes {expected} (PROTOCOL.md 7.14 rule 6)")
