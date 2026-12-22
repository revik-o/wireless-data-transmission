from transition_walker import WalkViolation

CHUNK_RECORDS = ("chunksVerified", "chunksAcknowledged")
ACKNOWLEDGEMENT = "chunkAcknowledgementBatch"


def record_chunks(records):
    return [(chunk["entryIndex"], chunk["chunkIndex"]) for record in records if record["kind"] in CHUNK_RECORDS for chunk in record["chunks"]]


def acknowledged_chunks(message):
    return {(entry["entryIndex"], index) for entry in message["acknowledgements"] for first, last in entry["chunkIndexRanges"] for index in range(first, last + 1)}


class DurabilityLog:
    def __init__(self):
        self.commits = {}
        self.flushes = set()
        self.answered = set()

    def check_step(self, step_input, outputs):
        committed = self.committed_chunks(step_input)
        for output in outputs:
            if output["kind"] == "sendControlMessage" and output["message"]["type"] == ACKNOWLEDGEMENT:
                self.check_acknowledgement(output["message"], committed)
            if output["kind"] == "emitTrace" and output["event"] == "journalCommitted" and committed is not None and output["chunkCount"] != len(committed):
                raise WalkViolation(f"journalCommitted traces {output['chunkCount']} chunks but the commit recorded {len(committed)}")
        self.remember(outputs)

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
        return record_chunks(self.commits[identifier]) if step_input["result"] == "committed" else None

    def check_acknowledgement(self, message, committed):
        if committed is None or not acknowledged_chunks(message) <= set(committed):
            raise WalkViolation("an acknowledgement is sent before the commit that recorded its chunks has been committed")

    def remember(self, outputs):
        for output in outputs:
            if output["kind"] == "commitJournal":
                self.commits[output["commitIdentifier"]] = output["records"]
            if output["kind"] == "flushFiles":
                self.flushes.add(output["flushIdentifier"])
