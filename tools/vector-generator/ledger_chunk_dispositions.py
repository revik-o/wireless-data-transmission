from ledger_outputs import given
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONNECTED_STATES, STARTING_OVER_RECORDS, WRITE_DISPOSITION

CREATED_RESULT = "created"
WAIT_DISPOSITION = "wait"
FIRST_DISPOSITION_INPUTS = ("chunkStarted", "entryCreated")


class ChunkDispositions(LedgerPart):
    def __init__(self, role_name, manifest, settled, work, storage):
        self.role_name = role_name
        self.manifest = manifest
        self.settled = settled
        self.work = work
        self.storage = storage
        self.created = set()
        self.state_before = None

    def observe_input(self, step_input, state_before, sessions):
        self.state_before = state_before
        if step_input["kind"] == "started":
            self.created = set()
            self.forget_started_over(step_input["records"])
        if step_input["kind"] == "entryCreated" and step_input["result"] == CREATED_RESULT and not self.work.is_overtaken(step_input):
            self.created.add(step_input["entryIndex"])

    def forget_started_over(self, records):
        self.created -= {record["entryIndex"] for record in records if record["kind"] in STARTING_OVER_RECORDS}

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "receiver":
            return
        for output in given(outputs, "createEntry"):
            if output["entryIndex"] in self.settled.outcomes.recorded:
                raise LedgerViolation(f"createEntry of entry {output['entryIndex']} is written and the entry has its outcome (PROTOCOL.md 7.14, one outcome)")
        for output in given(outputs, "setChunkDisposition"):
            if output["disposition"] == WRITE_DISPOSITION:
                self.check_write(step_input, output["entryIndex"])
        for output in outputs:
            self.forget_started_over(output.get("records", []))

    def check_write(self, step_input, entry_index):
        if entry_index not in self.created:
            raise LedgerViolation(f"a chunk of entry {entry_index} gets write and its file is not created since the entry last started over (PROTOCOL.md 7.14 chunkStarted)")
        if step_input["kind"] in FIRST_DISPOSITION_INPUTS and self.storage.is_in_force():
            raise LedgerViolation(f"a chunk of entry {entry_index} gets write while a storage pause is in force (PROTOCOL.md 7.14 chunkStarted)")

    def needs_its_file(self, entry_index):
        listed = self.manifest.kinds.get(entry_index) == "file"
        return listed and entry_index not in self.created and not self.work.is_unanswered("createEntry", entry_index)

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver" or step_input["kind"] != "chunkStarted" or self.state_before not in CONNECTED_STATES:
            return
        entry_index = step_input["entryIndex"]
        waits = any(output["disposition"] == WAIT_DISPOSITION for output in given(outputs, "setChunkDisposition"))
        asked = any(output["entryIndex"] == entry_index for output in given(outputs, "createEntry"))
        if waits and not asked and self.needs_its_file(entry_index):
            raise LedgerViolation(f"a wait stays open: a chunk waits for entry {entry_index} and no createEntry is written for it (PROTOCOL.md 7.14 chunkStarted)")
