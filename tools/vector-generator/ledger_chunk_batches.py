from ledger_part import LedgerPart, LedgerViolation
from transition_patterns import BATCH_TIMER, timer_family, timer_index

BATCH_RESULT_DISPOSITIONS = {"committed": "compare", "writeFailed": "write", "failed": "write", "insufficientStorage": "discard", "storageUnavailable": "discard"}
BATCH_RESULT_KINDS = ("filesFlushed", "journalCommitted")


class ChunkBatches(LedgerPart):
    def __init__(self):
        self.dispositions = {}
        self.open_batches = {}
        self.flushing = {}
        self.committing = {}
        self.committed = set()
        self.committed_now = []
        self.waiting = {}
        self.finished = []
        self.batch_result = None
        self.stream = None

    def required(self, step_input, state):
        failed = step_input["kind"] == "journalCommitted" and step_input["result"] != "committed"
        return {"commit": "other"} if failed and step_input["commitIdentifier"] not in self.committing else {}

    def failure_chunks(self, step_input):
        if step_input["kind"] == "filesFlushed":
            return self.flushing.get(step_input["flushIdentifier"], [])
        return self.committing.get(step_input["commitIdentifier"], [])

    def in_flight(self, chunk):
        batches = [*self.open_batches.values(), *self.flushing.values(), *self.committing.values()]
        return any(chunk in batch for batch in batches)

    def closing_streams(self, step_input, outputs):
        fired = [timer_index(step_input["timerName"])] if step_input["kind"] == "timerFired" and timer_family(step_input["timerName"]) == BATCH_TIMER else []
        return fired + [timer_index(output["timerName"]) for output in outputs if output["kind"] == "cancelTimer" and timer_family(output["timerName"]) == BATCH_TIMER]

    def forget_entry(self, entry_index):
        self.committed = {chunk for chunk in self.committed if chunk[0] != entry_index}
        for batches in (self.open_batches, self.flushing):
            for batch in batches.values():
                batch[:] = [chunk for chunk in batch if chunk[0] != entry_index]

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        for finished, identifier in self.finished:
            finished.pop(identifier, None)
        self.finished, self.batch_result, self.committed_now = [], None, []
        self.stream = sessions.get(step_input.get("sessionIdentifier"))
        if kind == "started":
            self.reset(step_input["records"])
        if kind == "chunkVerified":
            chunk = (step_input["entryIndex"], step_input["chunkIndex"])
            if self.dispositions.pop((step_input["sessionIdentifier"], *chunk), None) == "write":
                self.open_batches.setdefault(self.stream, []).append(chunk)
        if kind in BATCH_RESULT_KINDS:
            self.observe_result(step_input)

    def observe_result(self, step_input):
        flushed = step_input["kind"] == "filesFlushed"
        batches, identifier = (self.flushing, step_input["flushIdentifier"]) if flushed else (self.committing, step_input["commitIdentifier"])
        if identifier not in batches or step_input["result"] == "flushed":
            return
        self.batch_result = (list(batches[identifier]), step_input["result"])
        self.finished.append((batches, identifier))
        if step_input["result"] == "committed":
            self.committed_now = self.batch_result[0]
            self.committed |= set(self.committed_now)

    def reset(self, records):
        self.dispositions, self.open_batches, self.flushing, self.committing, self.waiting = {}, {}, {}, {}, {}
        self.committed = set()
        for entry in records:
            if entry["kind"] == "chunksVerified":
                self.committed |= {(item["entryIndex"], item["chunkIndex"]) for item in entry["chunks"]}
            if entry["kind"] in ("entryRestartApplied", "entryProgressLost"):
                self.forget_entry(entry["entryIndex"])

    def observe_outputs(self, step_input, outputs, required):
        given = sorted((output["sessionIdentifier"], output["entryIndex"], output["chunkIndex"], output["disposition"]) for output in outputs if output["kind"] == "setChunkDisposition")
        self.check_batch_dispositions(step_input, given)
        for output in outputs:
            if output["kind"] == "setChunkDisposition" and step_input["kind"] not in BATCH_RESULT_KINDS:
                self.observe_disposition(output)
        flushes = [output for output in outputs if output["kind"] == "flushFiles"]
        written = [stream for stream in self.closing_streams(step_input, outputs) if self.open_batches.get(stream)]
        if len(flushes) != len(written):
            raise LedgerViolation(f"the step closes the batches with written chunks of the streams {written} and needs one flushFiles for each, not {len(flushes)}")
        for flush, stream in zip(flushes, written):
            self.flushing[flush["flushIdentifier"]] = self.open_batches.pop(stream)
        if step_input["kind"] == "filesFlushed" and step_input["result"] == "flushed":
            self.check_recorded_chunks(step_input, [record for output in outputs if output["kind"] == "commitJournal" for record in output["records"]])
        for output in outputs:
            if output["kind"] == "commitJournal":
                self.observe_commit(step_input, output)

    def check_recorded_chunks(self, step_input, records):
        written = self.flushing.get(step_input["flushIdentifier"], [])
        recorded = [(item["entryIndex"], item["chunkIndex"]) for record in records if record["kind"] == "chunksVerified" for item in record["chunks"]]
        if sorted(recorded) != sorted(written):
            raise LedgerViolation(f"chunksVerified records the chunks {recorded} and the written chunks still in the batch are {written} (PROTOCOL.md 7.14, starting over)")

    def observe_commit(self, step_input, output):
        for entry in output["records"]:
            if entry["kind"] == "chunksVerified" and step_input["kind"] == "filesFlushed":
                self.committing[output["commitIdentifier"]] = self.flushing.pop(step_input["flushIdentifier"], [])
            if entry["kind"] in ("entryRestartApplied", "entryProgressLost"):
                self.forget_entry(entry["entryIndex"])

    def observe_disposition(self, output):
        chunk = (output["entryIndex"], output["chunkIndex"])
        disposition = output["disposition"]
        if self.in_flight(chunk) and disposition in ("write", "compare"):
            raise LedgerViolation(f"chunk {chunk} is verified in a batch that has not finished and must wait, not {disposition}")
        if disposition == "write" and chunk in self.committed:
            raise LedgerViolation(f"chunk {chunk} is committed and must be compared, not written")
        if disposition == "compare" and chunk not in self.committed:
            raise LedgerViolation(f"chunk {chunk} is not committed and must be written, not compared")
        if disposition == "wait" and self.in_flight(chunk):
            self.waiting.setdefault(chunk, []).append(output["sessionIdentifier"])
        self.dispositions[(output["sessionIdentifier"], *chunk)] = disposition

    def check_batch_dispositions(self, step_input, given):
        if self.batch_result is None:
            return
        chunks, result = self.batch_result
        outcome = BATCH_RESULT_DISPOSITIONS[result]
        expected = sorted((session, *chunk, outcome) for chunk in chunks for session in self.waiting.pop(chunk, []))
        if given != expected:
            raise LedgerViolation(f"the waiting chunks of a batch with the result {result} get {expected}, not {given}")
        for session, entry_index, chunk_index, disposition in expected:
            self.dispositions[(session, entry_index, chunk_index)] = disposition
