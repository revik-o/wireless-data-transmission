from ledger_part import LedgerPart, LedgerViolation

ENTRY_RECORDS = ("manifestEntriesReceived", "chunksVerified", "entryProgressLost", "entryRestartApplied", "entryRestartRequested", "entryEndRecorded", "entryOutcomeRecorded")
CHUNK_RECORD = "chunksVerified"
STORAGE_RESULTS = ("insufficientStorage", "storageUnavailable")
PAUSE_RECORD = "pauseChanged"


def about_an_entry(records):
    return any(record["kind"] in ENTRY_RECORDS for record in records)


def chunks_only(records):
    return all(record["kind"] == CHUNK_RECORD for record in records)


class CommitOrder(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.clear()

    def clear(self):
        self.commits = {}
        self.queue = []
        self.doomed = {}
        self.held = set()
        self.failed = None
        self.failure = None
        self.repeat = None
        self.highest = 0
        self.lost_journal = False
        self.to_repeat = []
        self.reasons = []

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.clear()
            for record in step_input["records"]:
                self.reasons = self.reasons_after(record)
        if step_input["kind"] == "journalCommitted" and self.role_name == "receiver":
            self.answer(step_input["commitIdentifier"], step_input["result"])

    def reasons_after(self, record):
        if record["kind"] == PAUSE_RECORD and record["pausedBy"] == "receiver":
            return record["reasons"]
        return self.reasons

    def answer(self, identifier, result):
        records = self.commits.get(identifier)
        if records is None:
            return
        if identifier < self.highest and identifier not in self.held:
            raise LedgerViolation(f"commit {identifier} is answered after commit {self.highest}: the driver writes commits in the order of issue (PROTOCOL.md 7.14 rule 1)")
        self.highest = max(self.highest, identifier)
        passed = [other for other in self.queue if other < identifier and other not in self.held]
        if passed and not self.lost_journal:
            raise LedgerViolation(f"commit {identifier} passes the open commit {passed[0]} about an entry")
        if about_an_entry(records):
            self.answer_about_an_entry(identifier, records, result)

    def answer_about_an_entry(self, identifier, records, result):
        if self.lost_journal:
            raise LedgerViolation(f"commit {identifier} about an entry is answered behind a commit about an entry that failed: it is never written")
        if identifier in self.doomed:
            if result != self.doomed.pop(identifier):
                raise LedgerViolation(f"the chunk commit {identifier} behind a failed commit about an entry ends with that storage result, not {result}")
            self.queue.remove(identifier)
            return
        if self.failed is not None and self.repeat is None:
            raise LedgerViolation(f"commit {identifier} about an entry passes a failed commit about an entry whose records have not been committed again")
        if identifier != self.queue[0]:
            raise LedgerViolation(f"commit {identifier} about an entry is answered before commit {self.queue[0]} about an entry, which is written first")
        self.queue.pop(0)
        if result == "failed" and not chunks_only(records):
            self.lost_journal = True
        if identifier == self.repeat:
            self.failed, self.repeat = None, None
        if result in STORAGE_RESULTS and not chunks_only(records):
            self.stop_behind(records, result)

    def stop_behind(self, records, result):
        self.failed, self.failure = records, result
        self.to_repeat.append((result, records))
        self.held = set(self.queue)
        self.doomed = {identifier: result for identifier in self.queue if chunks_only(self.commits[identifier])}

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "receiver":
            return
        lifted, repeated = set(), []
        for output in outputs:
            if output["kind"] != "commitJournal":
                continue
            records = output["records"]
            before = self.reasons
            for record in records:
                self.reasons = self.reasons_after(record)
            removed = {reason for reason in before if reason in STORAGE_RESULTS and reason not in self.reasons}
            lifted |= removed
            if lifted and not removed:
                repeated.append(records)
            self.issue(output["commitIdentifier"], records)
        expected = [records for reason, records in self.to_repeat if reason in lifted]
        self.to_repeat = [(reason, records) for reason, records in self.to_repeat if reason not in lifted]
        if repeated != expected:
            raise LedgerViolation(f"the lifted storage pause commits {repeated} again, and the failed commits about an entry that it stopped are {expected} (pauseChanged and retentionConsumed are not repeated)")

    def issue(self, identifier, records):
        self.commits[identifier] = records
        if not about_an_entry(records):
            return
        if self.failed is not None and records == self.failed:
            self.repeat = identifier
            self.queue.insert(0, identifier)
            return
        self.queue.append(identifier)
        if self.failed is not None and self.repeat is None:
            self.held.add(identifier)
            if chunks_only(records):
                self.doomed[identifier] = self.failure
