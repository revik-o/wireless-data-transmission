from ledger_outputs import given, journal_records
from ledger_part import LedgerPart


class RepeatedRecords(LedgerPart):
    def __init__(self):
        self.issued = {}
        self.waiting_for_a_repeat = []
        self.first_issued = []

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.issued, self.waiting_for_a_repeat = {}, []
        if kind == "journalCommitted":
            records = self.issued.pop(step_input["commitIdentifier"], [])
            if step_input["result"] != "committed":
                self.waiting_for_a_repeat += records

    def observe_outputs(self, step_input, outputs, required):
        self.first_issued = []
        for record in journal_records(outputs):
            if record in self.waiting_for_a_repeat:
                self.waiting_for_a_repeat.remove(record)
            else:
                self.first_issued.append(record)
        for output in given(outputs, "commitJournal"):
            self.issued[output["commitIdentifier"]] = output["records"]
