from ledger_outputs import acknowledged_chunks, journal_records
from ledger_vocabulary import ACKNOWLEDGEMENT, OUTCOME_RECORDED
from transition_walker import WalkViolation

CHUNK_RECORDS = ("chunksVerified", "chunksAcknowledged")
DROPPING_RECORDS = ("entryRestartApplied", "entryRestarted", "entryProgressLost")
RECEIVED_CHUNK_INPUTS = ("chunkVerified", "chunkFailed")


def record_chunks(records):
    return [(chunk["entryIndex"], chunk["chunkIndex"]) for record in records if record["kind"] in CHUNK_RECORDS for chunk in record["chunks"]]


class DurabilityLog:
    def __init__(self):
        self.commits = {}
        self.flushes = set()
        self.answered = set()
        self.settled = set()
        self.finished = set()
        self.without_commit = set()

    def check_step(self, step_input, outputs):
        if step_input["kind"] == "started":
            self.apply_stored_records(step_input["records"])
        self.note_received_chunk(step_input, outputs)
        committed = self.committed_chunks(step_input)
        for output in outputs:
            if output["kind"] == "sendControlMessage" and output["message"]["type"] == ACKNOWLEDGEMENT:
                self.check_acknowledgement(output["message"])
            if output["kind"] == "emitTrace" and output["event"] == "journalCommitted" and committed is not None and output["chunkCount"] != len(committed):
                raise WalkViolation(f"journalCommitted traces {output['chunkCount']} chunks but the commit recorded {len(committed)}")
        self.remember(outputs)

    def apply_stored_records(self, records):
        self.settled, self.finished, self.without_commit = set(), set(), set()
        for record in records:
            self.settled |= set(record_chunks([record]))
            if record["kind"] in DROPPING_RECORDS:
                self.forget_entries({record["entryIndex"]})
            if record["kind"] == OUTCOME_RECORDED:
                self.finished.add(record["entryIndex"])

    def note_received_chunk(self, step_input, outputs):
        kind = step_input["kind"]
        if kind not in RECEIVED_CHUNK_INPUTS or "entryIndex" not in step_input:
            return
        finished = self.finished | {record["entryIndex"] for record in journal_records(outputs, OUTCOME_RECORDED)}
        rejected = any(output["kind"] == "emitTrace" and output["event"] == "chunkRejected" for output in outputs)
        if step_input["entryIndex"] in finished or (kind == "chunkFailed" and not rejected):
            self.without_commit.add((step_input["entryIndex"], step_input["chunkIndex"]))

    def committed_chunks(self, step_input):
        kind = step_input["kind"]
        if kind == "filesFlushed":
            if step_input["flushIdentifier"] not in self.flushes:
                raise WalkViolation(f"filesFlushed names flush {step_input['flushIdentifier']} that was never issued")
            return None
        if kind != "journalCommitted":
            return None
        identifier = step_input["commitIdentifier"]
        if identifier not in self.commits or identifier in self.answered:
            raise WalkViolation(f"journalCommitted names commit {identifier} that was never issued or is already answered")
        self.answered.add(identifier)
        if step_input["result"] != "committed":
            return None
        chunks = record_chunks(self.commits[identifier])
        self.settled |= set(chunks)
        return chunks

    def check_acknowledgement(self, message):
        if not acknowledged_chunks(message) <= self.settled | self.without_commit:
            raise WalkViolation("an acknowledgement is sent before the commit that recorded its chunks has been committed")

    def forget_entries(self, entry_indexes):
        self.settled = {chunk for chunk in self.settled if chunk[0] not in entry_indexes}

    def remember(self, outputs):
        for output in outputs:
            if output["kind"] == "deletePartFiles":
                self.forget_entries({chunk[0] for chunk in self.settled} if output.get("allWithoutOutcome") else set(output["entryIndexes"]))
            if output["kind"] == "commitJournal":
                self.forget_entries({entry["entryIndex"] for entry in output["records"] if entry["kind"] in DROPPING_RECORDS})
            if output["kind"] == "commitJournal":
                self.commits[output["commitIdentifier"]] = output["records"]
                self.finished |= {entry["entryIndex"] for entry in output["records"] if entry["kind"] == OUTCOME_RECORDED}
            if output["kind"] == "flushFiles":
                self.flushes.add(output["flushIdentifier"])
