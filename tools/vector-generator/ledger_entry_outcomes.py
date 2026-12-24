from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import TRANSFER_END_RECORD

OUTCOME_RECORDS = {"sender": "entryOutcomeReceived", "receiver": "entryOutcomeRecorded"}
COMPLETED = "transferCompleted"
COUNT_MEMBERS = ("verifiedEntryCount", "failedEntryCount", "receivedBytes")
TRACE_MEMBERS = ("verifiedEntryCount", "failedEntryCount")


def members(item, names):
    return tuple(item.get(name) for name in names)


class EntryOutcomes(LedgerPart):
    def __init__(self, role_name, manifest):
        self.role_name = role_name
        self.manifest = manifest
        self.clear()

    def clear(self):
        self.records, self.commits, self.repeatable = {}, {}, set()
        self.completion = None
        self.counts = None

    def observe_input(self, step_input, state_before, sessions):
        self.completion = None
        kind = step_input["kind"]
        if kind == "started":
            self.clear()
            for record in step_input["records"]:
                if record["kind"] == OUTCOME_RECORDS[self.role_name]:
                    self.records[record["entryIndex"]] = record
        if kind == "journalCommitted" and step_input["result"] != "committed":
            self.repeatable |= set(self.commits.pop(step_input["commitIdentifier"], []))
        if step_input.get("message", {}).get("type") == COMPLETED:
            self.completion = step_input["message"]

    def observe_outputs(self, step_input, outputs, required):
        for output in outputs:
            if output["kind"] == "commitJournal":
                self.observe_commit(output)
            if output["kind"] == "sendControlMessage" and output["message"]["type"] == COMPLETED:
                self.require_counts("transferCompleted carries", members(output["message"], COUNT_MEMBERS), self.counts)
            if output["kind"] == "emitTrace" and output["event"] == COMPLETED:
                carried = members(self.completion, COUNT_MEMBERS) if self.completion else self.counts
                self.require_counts("the trace transferCompleted carries", members(output, TRACE_MEMBERS), carried and carried[:len(TRACE_MEMBERS)])

    def observe_commit(self, output):
        for record in output["records"]:
            if record["kind"] == OUTCOME_RECORDS[self.role_name]:
                self.observe_outcome(output["commitIdentifier"], record)
            if record["kind"] == TRANSFER_END_RECORD:
                self.observe_end(record)

    def observe_outcome(self, commit_identifier, record):
        entry_index = record["entryIndex"]
        repeated = entry_index in self.repeatable and self.records.get(entry_index) == record
        if entry_index in self.records and not repeated:
            raise LedgerViolation(f"a second outcome of entry {entry_index} is written, and an entry gets one outcome (PROTOCOL.md 7.14)")
        self.records[entry_index] = record
        self.repeatable.discard(entry_index)
        self.commits.setdefault(commit_identifier, []).append(entry_index)

    def computed_counts(self):
        verified = [index for index, record in self.records.items() if record["outcome"] == "verified"]
        return len(verified), len(self.records) - len(verified), sum(self.manifest.sizes[index] for index in verified)

    def observe_end(self, record):
        given = members(record, COUNT_MEMBERS)
        if record["outcome"] != "completed":
            self.require_counts("a transfer that did not complete records", given, (None, None, None))
            return
        expected = members(self.completion, COUNT_MEMBERS) if self.role_name == "sender" else self.computed_counts()
        self.require_counts("transferEnded records", given, expected)
        self.counts = given

    def require_counts(self, label, given, expected):
        if given != expected:
            raise LedgerViolation(f"{label} the counts {given} and they are {expected} (PROTOCOL.md 7 item 9)")
