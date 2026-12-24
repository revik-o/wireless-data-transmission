from ledger_part import LedgerPart, LedgerViolation

STORAGE_REASONS = ("insufficientStorage", "storageUnavailable")
UNAVAILABLE_REASON = "storageUnavailable"
RESUMING_STATE = "resuming"
STOPPABLE_WORK = {"entryPublished": ("publishEntry", "errorCode"), "entryCreated": ("createEntry", "result")}
FIRST_ISSUE_INPUT = "entryDigestComputed"
PROGRESS_RECORDS = ("entryProgressLost", "entryRestartApplied", "entryOutcomeRecorded")


class StorageRepeats(LedgerPart):
    def __init__(self, role_name, commits):
        self.role_name = role_name
        self.commits = commits
        self.clear()

    def clear(self):
        self.stopped = {}
        self.storage_reasons = set()
        self.usable = False
        self.lift_due = None

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.clear()
            self.storage_reasons = set(self.commits.reasons) & set(STORAGE_REASONS)
        if kind in STOPPABLE_WORK:
            work, member = STOPPABLE_WORK[kind]
            if step_input.get(member) in STORAGE_REASONS:
                self.stopped[step_input["entryIndex"]] = (work, step_input[member])
        if kind == "storageStateChanged":
            self.usable = step_input["available"]
        self.lift_due = None
        if kind == "partialEntriesChecked" and state_before == RESUMING_STATE and UNAVAILABLE_REASON in self.storage_reasons:
            self.lift_due = self.usable

    def require(self, condition, wait):
        if not condition:
            raise LedgerViolation(f"a wait stays open: {wait} (PROTOCOL.md 7.14 rule 6)")

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "receiver":
            return
        for output in outputs:
            for record in output.get("records", []):
                if record["kind"] in PROGRESS_RECORDS:
                    self.stopped.pop(record["entryIndex"], None)
        lifted = self.storage_reasons - set(self.commits.reasons)
        self.storage_reasons = set(self.commits.reasons) & set(STORAGE_REASONS)
        self.check_lift_of_the_resume(lifted)
        self.check_repeated_work(step_input, outputs, lifted)

    def check_lift_of_the_resume(self, lifted):
        if self.lift_due is None:
            return
        given = UNAVAILABLE_REASON in lifted
        self.require(given == self.lift_due, f"the check of a resume {'lifts' if given else 'keeps'} storageUnavailable and the latest look found the storage {'usable' if self.lift_due else 'not usable'}")

    def check_repeated_work(self, step_input, outputs, lifted):
        given = {(output["kind"], output.get("entryIndex")) for output in outputs}
        for entry_index, (work, reason) in sorted(self.stopped.items()):
            done_again = (work, entry_index) in given
            if reason in lifted:
                self.require(done_again, f"the {work} of entry {entry_index} that {reason} stopped is not done again when that reason lifts")
                del self.stopped[entry_index]
            elif done_again and step_input["kind"] != FIRST_ISSUE_INPUT:
                raise LedgerViolation(f"the {work} of entry {entry_index} that {reason} stopped is done again while {reason} is in force (PROTOCOL.md 7.14 removePause)")
