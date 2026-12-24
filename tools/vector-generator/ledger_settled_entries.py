from ledger_part import LedgerPart
from ledger_vocabulary import CLEARING_RECORDS


class SettledEntries(LedgerPart):
    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.kept = {}

    def is_settled(self, entry_index):
        return entry_index in self.outcomes.recorded or entry_index in self.kept

    def keep(self, entry_index, error_code):
        self.kept.setdefault(entry_index, error_code)

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.kept = {}

    def observe_outputs(self, step_input, outputs, required):
        for output in outputs:
            for record in output.get("records", []):
                if record["kind"] in CLEARING_RECORDS:
                    self.kept.pop(record["entryIndex"], None)
