from ledger_part import LedgerPart, LedgerViolation

ENTRY_RECORDS = ("manifestEntriesReceived", "chunksVerified", "entryProgressLost", "entryRestartApplied", "entryRestartRequested", "entryEndRecorded", "entryOutcomeRecorded")
CHUNK_RECORD = "chunksVerified"
STORAGE_RESULTS = ("insufficientStorage", "storageUnavailable")
PAUSE_RECORD = "pauseChanged"
END_RECORD = "transferEnded"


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
        self.unanswered = []
        self.doomed = {}
        self.held = set()
        self.dropped = set()
        self.failed = None
        self.failure = None
        self.repeat = None
        self.to_repeat = []
        self.reasons = []

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.clear()
            for record in step_input["records"]:
                self.reasons = self.reasons_after(record)
        if step_input["kind"] == "journalCommitted":
            self.answer(step_input["commitIdentifier"], step_input["result"])

    def reasons_after(self, record):
        if record["kind"] == PAUSE_RECORD and record["pausedBy"] == "receiver":
            return record["reasons"]
        return self.reasons

    def answer(self, identifier, result):
        records = self.commits.get(identifier)
        if records is None:
            return
        if identifier in self.dropped:
            raise LedgerViolation(f"commit {identifier} about an entry is dropped, because the journal failed or transferEnded was issued, and gets no answer (PROTOCOL.md 7.14 rule 1)")
        if identifier in self.held:
            raise LedgerViolation(f"commit {identifier} about an entry is held back until the failed commits about an entry have been committed again (PROTOCOL.md 7.14 rule 1)")
        next_identifier = next((other for other in self.unanswered if other not in self.held), None)
        if identifier != next_identifier:
            raise LedgerViolation(f"commit {identifier} is answered and the next answer in the order of issue is that of commit {next_identifier} (PROTOCOL.md 7.14 rule 1)")
        self.unanswered.remove(identifier)
        if self.role_name == "receiver" and about_an_entry(records):
            self.answer_about_an_entry(identifier, records, result)

    def answer_about_an_entry(self, identifier, records, result):
        if identifier in self.doomed:
            if result != self.doomed.pop(identifier):
                raise LedgerViolation(f"the chunk commit {identifier} behind a failed commit about an entry ends with that storage result, not {result}")
            return
        if identifier == self.repeat:
            self.failed, self.repeat = None, None
        if chunks_only(records):
            return
        if result == "failed":
            self.drop({other for other in self.unanswered if about_an_entry(self.commits[other])})
        if result in STORAGE_RESULTS:
            self.stop_behind(records, result)

    def stop_behind(self, records, result):
        self.failed, self.failure = records, result
        self.to_repeat.append((result, records))
        behind = [identifier for identifier in self.unanswered if about_an_entry(self.commits[identifier])]
        self.doomed = {identifier: result for identifier in behind if chunks_only(self.commits[identifier])}
        self.held = {identifier for identifier in behind if identifier not in self.doomed}

    def drop(self, identifiers):
        self.dropped |= identifiers
        self.held -= identifiers
        self.unanswered = [identifier for identifier in self.unanswered if identifier not in identifiers]

    def observe_outputs(self, step_input, outputs, required):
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
        if self.role_name == "receiver":
            self.check_repeated(lifted, repeated)

    def check_repeated(self, lifted, repeated):
        expected = [records for reason, records in self.to_repeat if reason in lifted]
        self.to_repeat = [(reason, records) for reason, records in self.to_repeat if reason not in lifted]
        if repeated != expected:
            raise LedgerViolation(f"the lifted storage pause commits {repeated} again, and the failed commits about an entry that it stopped are {expected} (pauseChanged and retentionConsumed are not repeated)")

    def issue(self, identifier, records):
        self.commits[identifier] = records
        if any(record["kind"] == END_RECORD for record in records):
            self.drop(set(self.held))
        if self.role_name == "receiver" and self.failed is not None and records == self.failed:
            self.repeat_failed(identifier)
            return
        self.unanswered.append(identifier)
        if self.role_name != "receiver" or not about_an_entry(records) or self.failed is None or self.repeat is not None:
            return
        if chunks_only(records):
            self.doomed[identifier] = self.failure
        else:
            self.held.add(identifier)

    def repeat_failed(self, identifier):
        self.repeat = identifier
        waiting = [other for other in self.unanswered if other in self.held]
        self.unanswered = [other for other in self.unanswered if other not in self.held]
        self.unanswered += [identifier, *waiting]
        self.held = set()
