from ledger_outputs import given
from ledger_part import LedgerPart, LedgerViolation

PUBLICATION = "publishEntry"


class Publishing(LedgerPart):
    def __init__(self, role_name, work, storage):
        self.role_name = role_name
        self.work = work
        self.storage = storage

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver":
            return
        for output in given(outputs, "createEntry"):
            if self.work.is_unanswered(PUBLICATION, output["entryIndex"]):
                raise LedgerViolation(f"createEntry of entry {output['entryIndex']} is written while its publishEntry is unanswered (PROTOCOL.md 7.14, publishing)")
        if step_input["kind"] == "chunkStarted" and self.work.is_unanswered(PUBLICATION, step_input["entryIndex"]):
            self.check_chunk(outputs)

    def check_chunk(self, outputs):
        expected = "discard" if self.storage.is_in_force() else "compare"
        chosen = [output["disposition"] for output in given(outputs, "setChunkDisposition")]
        if chosen != [expected]:
            raise LedgerViolation(f"a chunk of an entry whose publishEntry is unanswered gets {chosen} and not {expected} (PROTOCOL.md 7.14, publishing)")
