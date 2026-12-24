from ledger_part import LedgerPart
from ledger_vocabulary import MAXIMUM_SIZE_SUM, WAITING_STATE

RESTART_MESSAGE = "entryRestart"


class EntryRestartCheck(LedgerPart):
    def __init__(self, role_name, manifest, outcomes, work):
        self.role_name = role_name
        self.manifest = manifest
        self.outcomes = outcomes
        self.work = work

    def required(self, step_input, state):
        message = step_input.get("message", {})
        if self.role_name != "receiver" or message.get("type") != RESTART_MESSAGE or state != WAITING_STATE:
            return {}
        return {"entryRestart": self.case_of(message)}

    def case_of(self, message):
        entry_index = message["entryIndex"]
        if self.manifest.kinds.get(entry_index) == "directory":
            return "directory"
        if entry_index in self.outcomes.recorded or self.work.is_unanswered("publishEntry", entry_index):
            return "settled"
        if message["restartCount"] <= self.manifest.restarts.get(entry_index, 0):
            return "stale"
        return "limit" if self.manifest.sum_with(entry_index, message["sizeBytes"]) > MAXIMUM_SIZE_SUM else "applied"
