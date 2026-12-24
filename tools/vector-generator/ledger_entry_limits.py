from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import OPEN_RECEIVER_STATES, RESTART_APPLIED_RECORD

MAXIMUM_UNFINISHED_ENTRIES = 1024
MAXIMUM_LISTED_ENTRIES = 200


class EntryLimits(LedgerPart):
    def __init__(self, role_name, manifest, outcomes):
        self.role_name = role_name
        self.manifest = manifest
        self.outcomes = outcomes
        self.restarted = set()

    def check_input(self, step_input):
        if step_input["kind"] == "manifestEntriesListed" and len(step_input["entries"]) > MAXIMUM_LISTED_ENTRIES:
            raise LedgerViolation(f"a listing has {len(step_input['entries'])} entries and at most {MAXIMUM_LISTED_ENTRIES} (PROTOCOL.md 7.14 rule 5)")

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.restarted = {record["entryIndex"] for record in step_input["records"] if record["kind"] == RESTART_APPLIED_RECORD}

    def observe_outputs(self, step_input, outputs, required):
        self.restarted |= {record["entryIndex"] for output in outputs for record in output.get("records", []) if record["kind"] == RESTART_APPLIED_RECORD}

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver" or state_after not in OPEN_RECEIVER_STATES:
            return
        unfinished = len((self.manifest.sizes.keys() | self.restarted) - self.outcomes.committed.keys())
        if unfinished > MAXIMUM_UNFINISHED_ENTRIES:
            raise LedgerViolation(f"the receiver goes on with {unfinished} unfinished entries and allows {MAXIMUM_UNFINISHED_ENTRIES} (PROTOCOL.md 7.14 rule 5)")
