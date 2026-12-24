from ledger_outputs import given
from ledger_part import LedgerPart
from ledger_vocabulary import STORAGE_RESULTS

DISCARD = "discard"
RESULT_INPUTS = ("chunkVerified", "chunkFailed")


def chunk_key(item, session):
    return session, item["entryIndex"], item["chunkIndex"]


class DiscardedChunks(LedgerPart):
    def __init__(self, commits, owed):
        self.commits = commits
        self.owed = owed
        self.unacknowledged = set()

    def is_unacknowledged(self, step_input):
        return chunk_key(step_input, step_input.get("sessionIdentifier")) in self.unacknowledged

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.unacknowledged = set()
        if step_input["kind"] == "sessionClosed":
            self.unacknowledged = {key for key in self.unacknowledged if key[0] != step_input["sessionIdentifier"]}

    def observe_outputs(self, step_input, outputs, required):
        paused = any(reason in self.commits.reasons for reason in STORAGE_RESULTS)
        for output in given(outputs, "setChunkDisposition"):
            key = chunk_key(output, output["sessionIdentifier"])
            self.unacknowledged.discard(key)
            if output["disposition"] == DISCARD and (paused or output["entryIndex"] in self.owed.requests):
                self.unacknowledged.add(key)

    def end_step(self, step_input, outputs, state_after, running):
        if step_input["kind"] in RESULT_INPUTS:
            self.unacknowledged.discard(chunk_key(step_input, step_input["sessionIdentifier"]))
