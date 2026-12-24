from tests.field_state import CONTROL_STREAM_INDEX, FieldCheck, chunks_of_ranges, is_named, messages_of, outputs_of, records_of, traces_of

BATCH_TIMER = "acknowledgementBatch"
BATCH_FULL_BYTES = 16777216
BATCH_FULL_CHUNKS = 32
DIGEST_FAILURE = "digestMismatch"
MISMATCHES_BEFORE_FAILURE = 3
MAXIMUM_OUTSTANDING_HASHES = 4


def chunk_of(step_input):
    return step_input["entryIndex"], step_input["chunkIndex"]


def chunk_records(chunks, digests):
    return [{"entryIndex": entry, "chunkIndex": chunk, "chunkDigest": digests[(entry, chunk)]} for entry, chunk in chunks]


def acknowledged_traces(outputs):
    return [(trace["entryIndex"], trace["chunkIndex"], trace["streamIndex"], trace["byteCount"]) for trace in traces_of(outputs, "chunkAcknowledged")]


class SenderChunkChecks(FieldCheck):
    def start(self, step_input):
        self.digests, self.unacknowledged, self.in_progress = {}, {}, {}
        records = [record for record in step_input.get("records", []) if record["kind"] == "chunksAcknowledged"]
        self.digests = {chunk_of(chunk): chunk["chunkDigest"] for record in records for chunk in record["chunks"]}
        self.acknowledged = {chunk_of(chunk) for record in records for chunk in record["chunks"]}
        self.reported, self.expected = set(), None
        self.journaled = set(self.acknowledged)
        self.outstanding, self.unanswered, self.overtaken = set(), set(), set()
        self.reported_done, self.listed_done, self.unavailable = set(), set(), set()

    def is_done(self, entry_index):
        return entry_index in self.state.outcomes or entry_index in self.reported_done or entry_index in self.unavailable

    def before_outputs(self, step_input, outputs):
        kind, session = step_input["kind"], step_input.get("sessionIdentifier")
        self.expected = None
        if kind == "chunkSent":
            chunk = chunk_of(step_input)
            self.report.require("chunkSent chunkLength of the input", self.state.chunk_bytes(*chunk), step_input["chunkLength"])
            self.unacknowledged.setdefault(session, {})[chunk] = step_input["chunkLength"]
            self.digests[chunk] = step_input["chunkDigest"]
            self.in_progress.pop(session, None)
        if kind == "chunkReadFailed":
            self.in_progress.pop(session, None)
        if kind == "chunkHashed":
            asked = chunk_of(step_input) in self.outstanding - self.overtaken and not self.is_done(step_input["entryIndex"])
            self.outstanding.discard(chunk_of(step_input))
            self.unanswered.discard(chunk_of(step_input))
            self.overtaken.discard(chunk_of(step_input))
            if "chunkDigest" in step_input:
                if asked:
                    self.digests[chunk_of(step_input)] = step_input["chunkDigest"]
                    self.acknowledged.add(chunk_of(step_input))
                self.expected = [chunk_of(step_input)] if asked else [], []
        if kind == "controlMessageReceived":
            self.receive(step_input["message"], session)
        if kind == "sessionClosed":
            self.forget_session(session)

    def receive(self, message, session):
        if message["type"] == "chunkAcknowledgementBatch":
            open_chunks = self.unacknowledged.get(session, {})
            fresh = sorted(chunk for chunk in open_chunks if is_named(chunk, message["acknowledgements"]) and chunk not in self.acknowledged)
            traces = [(*chunk, self.state.streams[session], open_chunks.pop(chunk)) for chunk in fresh]
            self.acknowledged.update(fresh)
            self.expected = fresh, traces
        if message["type"] == "chunkRejection":
            self.unacknowledged.get(session, {}).pop((message["entryIndex"], message["chunkIndex"]), None)
        if message["type"] == "resumeState":
            self.listed_done |= {index for name in ("completedEntryIndexRanges", "failedEntryIndexRanges") for first, last in message[name] for index in range(first, last + 1)}
            current = [partial for partial in message["partialEntries"] if partial["restartCount"] == self.state.restarts.get(partial["entryIndex"], 0) and partial["entryIndex"] not in self.listed_done | set(self.state.outcomes)]
            self.reported |= {(partial["entryIndex"], chunk) for partial in current for first, last in partial["verifiedChunkIndexRanges"] for chunk in range(first, last + 1)}
            if message["resumeStateComplete"]:
                self.outstanding |= {chunk for chunk in self.unanswered & self.reported if chunk not in self.journaled}
                self.acknowledged, self.reported = self.reported, set()
                self.reported_done, self.listed_done, self.unavailable = self.listed_done, set(), set()

    def forget_session(self, session):
        if self.state.streams.get(session) == CONTROL_STREAM_INDEX:
            self.outstanding.clear()
            self.reported, self.listed_done = set(), set()
        self.unacknowledged.pop(session, None)
        self.in_progress.pop(session, None)

    def output(self, step_input, output):
        if output["kind"] == "closeSession":
            self.forget_session(output["sessionIdentifier"])
        for record in output.get("records", []):
            if record["kind"] == "chunksAcknowledged":
                self.journaled |= {chunk_of(chunk) for chunk in record["chunks"]}
            if record["kind"] == "entryUnavailableSent":
                self.unavailable.add(record["entryIndex"])
            if record["kind"] == "entryRestarted":
                self.journaled = {chunk for chunk in self.journaled if chunk[0] != record["entryIndex"]}
                self.overtaken |= {chunk for chunk in self.unanswered if chunk[0] == record["entryIndex"]}
                self.acknowledged = {chunk for chunk in self.acknowledged if chunk[0] != record["entryIndex"]}
                for chunks in self.unacknowledged.values():
                    for chunk in [chunk for chunk in chunks if chunk[0] == record["entryIndex"]]:
                        del chunks[chunk]
        if output["kind"] == "hashChunk":
            chunk = chunk_of(output)
            self.report.require(f"hashChunk of {chunk} that is unanswered or journaled", False, chunk in self.unanswered or chunk in self.journaled)
            self.outstanding.add(chunk)
            self.unanswered.add(chunk)
            self.report.require("outstanding hashChunk at most 4", True, len(self.outstanding) <= MAXIMUM_OUTSTANDING_HASHES)
        if output["kind"] == "startChunk":
            chunk, session = chunk_of(output), output["sessionIdentifier"]
            self.report.require("startChunk on a closed session", False, session in self.state.closed)
            self.report.require("startChunk on a busy stream", False, session in self.in_progress)
            self.report.require(f"startChunk of {chunk} already in progress or acknowledged", False, chunk in self.in_progress.values() or chunk in self.acknowledged)
            self.in_progress[session] = chunk

    def after(self, step_input, outputs):
        if self.expected is None:
            return
        chunks, traces = self.expected
        recorded = [chunk for record in records_of(outputs, "chunksAcknowledged") for chunk in record["chunks"]]
        self.report.require("chunksAcknowledged chunks", chunk_records(chunks, self.digests), recorded)
        if step_input["kind"] == "controlMessageReceived":
            self.report.require("chunkAcknowledged traces", traces, acknowledged_traces(outputs))


class FieldBatch(dict):
    session = None


class ReceiverChunkChecks(FieldCheck):
    def start(self, step_input):
        self.open_batches, self.flushing, self.committing = {}, {}, {}
        self.dispositions, self.waiting = {}, []
        self.publishing, self.mismatches = set(), {}
        self.verified = {}
        for record in step_input.get("records", []):
            self.apply_stored_record(record)
        self.expected_disposition = None

    def apply_stored_record(self, record):
        if record["kind"] == "chunksVerified":
            self.verified.update({chunk_of(chunk): chunk["chunkDigest"] for chunk in record["chunks"]})
        if record["kind"] in ("entryRestartApplied", "entryProgressLost"):
            self.verified = {chunk: digest for chunk, digest in self.verified.items() if chunk[0] != record["entryIndex"]}

    def disposition_of(self, chunk):
        entry = chunk[0]
        if self.state.storage_paused() or entry in self.state.restart_requests or entry in self.state.outcomes:
            return "discard"
        if entry in self.publishing:
            return "compare"
        if entry not in self.state.sizes or entry not in self.state.created:
            return "wait"
        if any(batch[chunk][1] is not None for _, batch in [*self.flushing.values(), *self.committing.values()] if chunk in batch):
            return "wait"
        return "compare" if chunk in self.verified else "write"

    def before_outputs(self, step_input, outputs):
        kind, session = step_input["kind"], step_input.get("sessionIdentifier")
        self.expected_disposition = None
        if kind == "entryPublished":
            self.publishing.discard(step_input["entryIndex"])
        refused = any(output["sessionIdentifier"] == session and output["reason"] == "protocolViolation" for output in outputs_of(outputs, "closeSession"))
        if kind == "chunkStarted" and not refused:
            self.expected_disposition = (session, chunk_of(step_input), self.disposition_of(chunk_of(step_input)))
            self.report.require("setChunkDisposition outputs", 1, len(outputs_of(outputs, "setChunkDisposition")))
        if kind == "chunkVerified":
            self.verified_input(step_input, outputs)
        if kind == "chunkFailed":
            self.failed_input(step_input, outputs)
        if kind == "sessionClosed":
            self.dispositions = {key: value for key, value in self.dispositions.items() if key[0] != session}
            self.waiting = [key for key in self.waiting if key[0] != session]

    def verified_input(self, step_input, outputs):
        chunk, session = chunk_of(step_input), step_input["sessionIdentifier"]
        disposition, unacknowledged = self.dispositions.pop((session, chunk))
        self.mismatches.pop(chunk, None)
        self.report.require("chunkVerified chunkLength of the input", self.state.chunk_bytes(*chunk), step_input["chunkLength"])
        self.report.require("chunkVerified trace", disposition == "write", bool(traces_of(outputs, "chunkVerified")))
        if not unacknowledged:
            self.join(session, chunk, step_input["chunkLength"], step_input["chunkDigest"] if disposition == "write" else None, outputs)

    def failed_input(self, step_input, outputs):
        chunk, session = chunk_of(step_input), step_input["sessionIdentifier"]
        _, unacknowledged = self.dispositions.pop((session, chunk), (None, False))
        if unacknowledged:
            return
        if step_input["reason"] == DIGEST_FAILURE:
            self.mismatches[chunk] = self.mismatches.get(chunk, 0) + 1
        if chunk[0] in self.state.outcomes or step_input["reason"] == DIGEST_FAILURE and self.mismatches[chunk] >= MISMATCHES_BEFORE_FAILURE:
            self.join(session, chunk, self.state.chunk_bytes(*chunk), None, outputs)

    def join(self, session, chunk, length, digest, outputs):
        stream_index = self.state.streams[session]
        batch = self.open_batches.setdefault(stream_index, FieldBatch())
        batch.session = batch.session if batch else session
        timer = f"{BATCH_TIMER}{stream_index}"
        self.report.require(f"start of {timer}", not batch, any(output.get("timerName") == timer and output["kind"] == "startTimer" for output in outputs))
        batch[chunk] = length, digest
        full = sum(size for size, _ in batch.values()) >= BATCH_FULL_BYTES or len(batch) >= BATCH_FULL_CHUNKS
        closed = any(output.get("timerName") == timer and output["kind"] == "cancelTimer" for output in outputs)
        if full or closed:
            self.report.require(f"close of the batch of stream {stream_index}", True, closed)

    def output(self, step_input, output):
        if output["kind"] == "setChunkDisposition":
            self.check_disposition(step_input, output)
        if output["kind"] == "publishEntry":
            self.publishing.add(output["entryIndex"])
        for record in output.get("records", []):
            if record["kind"] in ("entryRestartApplied", "entryProgressLost"):
                self.apply_stored_record(record)
                self.mismatches = {chunk: count for chunk, count in self.mismatches.items() if chunk[0] != record["entryIndex"]}
                for _, batch in [*self.flushing.values(), *self.committing.values(), *((None, batch) for batch in self.open_batches.values())]:
                    for chunk in [chunk for chunk in batch if chunk[0] == record["entryIndex"]]:
                        del batch[chunk]

    def check_disposition(self, step_input, output):
        chunk, session = chunk_of(output), output["sessionIdentifier"]
        if self.expected_disposition is None:
            self.report.require("late disposition of a chunk that waits", True, (session, chunk) in self.waiting)
            expected = self.late_disposition(step_input, chunk)
        else:
            self.report.require("setChunkDisposition chunk", self.expected_disposition[:2], (session, chunk))
            expected = self.expected_disposition[2]
        self.report.require(f"disposition of {chunk}", expected, output["disposition"])
        self.waiting = [key for key in self.waiting if key != (session, chunk)]
        if output["disposition"] == "wait":
            self.waiting.append((session, chunk))
        kept_back = self.state.storage_paused() or chunk[0] in self.state.restart_requests
        self.dispositions[(session, chunk)] = output["disposition"], output["disposition"] == "discard" and kept_back

    def late_disposition(self, step_input, chunk):
        if step_input["kind"] == "entryCreated":
            return self.disposition_of(chunk) if step_input["result"] == "created" else "discard"
        if step_input["kind"] == "journalCommitted":
            return {"committed": "compare", "failed": "write"}.get(step_input["result"], "discard")
        return "write" if step_input.get("result") == "writeFailed" else "discard"

    def after(self, step_input, outputs):
        closing = [int(step_input["timerName"][len(BATCH_TIMER):])] if step_input["kind"] == "timerFired" and step_input["timerName"].startswith(BATCH_TIMER) else []
        closing += [int(output["timerName"][len(BATCH_TIMER):]) for output in outputs_of(outputs, "cancelTimer") if output["timerName"].startswith(BATCH_TIMER)]
        flushes = outputs_of(outputs, "flushFiles")
        for stream_index in closing:
            batch = self.open_batches.pop(stream_index, FieldBatch())
            written = sorted(chunk for chunk, (_, digest) in batch.items() if digest is not None)
            if not written:
                self.check_acknowledgement(stream_index, batch, outputs)
                continue
            self.report.require("flushFiles present", True, bool(flushes))
            flush = flushes.pop(0)
            self.report.require("flushFiles entryIndexes", sorted({entry for entry, _ in written}), flush["entryIndexes"])
            self.flushing[flush["flushIdentifier"]] = stream_index, batch
        self.report.require("flushFiles without a closing batch", [], flushes)
        self.finish_flush(step_input, outputs)
        self.finish_commit(step_input, outputs)

    def finish_flush(self, step_input, outputs):
        recorded = [chunk for record in records_of(outputs, "chunksVerified") for chunk in record["chunks"]]
        if step_input["kind"] != "filesFlushed" or step_input["result"] != "flushed" or step_input["flushIdentifier"] not in self.flushing:
            if step_input["kind"] == "filesFlushed":
                self.check_rejections(step_input, self.flushing.pop(step_input["flushIdentifier"], None), outputs)
            self.report.require("chunksVerified chunks without a flushed batch", [], recorded)
            return
        stream_index, batch = self.flushing.pop(step_input["flushIdentifier"])
        written = sorted(chunk for chunk, (_, digest) in batch.items() if digest is not None)
        self.report.require("chunksVerified chunks", chunk_records(written, {chunk: batch[chunk][1] for chunk in written}), recorded)
        for output in outputs_of(outputs, "commitJournal"):
            self.committing[output["commitIdentifier"]] = stream_index, batch

    def check_rejections(self, step_input, flushed, outputs):
        rejected = sorted((output["message"]["entryIndex"], output["message"]["chunkIndex"], output["message"]["reason"]) for output in messages_of(outputs, "chunkRejection"))
        if flushed is None or step_input["result"] != "writeFailed":
            self.report.require("chunkRejection without a failed flush", [], rejected)
            return
        stream_index, batch = flushed
        written = [(*chunk, "writeFailed") for chunk, (_, digest) in sorted(batch.items()) if digest is not None]
        paused = bool(records_of(outputs, "pauseChanged"))
        self.report.require("chunkRejection chunks of the failed flush", written if self.is_open(batch) and not paused else [], rejected)
        for output in messages_of(outputs, "chunkRejection"):
            self.report.require("chunkRejection sessionIdentifier", batch.session, output["sessionIdentifier"])
        traces = [(trace["entryIndex"], trace["chunkIndex"], trace["reason"], trace["streamIndex"]) for trace in traces_of(outputs, "chunkRejected")]
        self.report.require("chunkRejected traces of the failed flush", [(*chunk, stream_index) for chunk in rejected], sorted(traces))

    def finish_commit(self, step_input, outputs):
        if step_input["kind"] != "journalCommitted" or step_input["commitIdentifier"] not in self.committing:
            return
        stream_index, batch = self.committing.pop(step_input["commitIdentifier"])
        if step_input["result"] != "committed":
            return
        self.verified.update({chunk: digest for chunk, (_, digest) in batch.items() if digest is not None})
        self.check_acknowledgement(stream_index, batch, outputs)

    def is_open(self, batch):
        return batch.session in self.state.streams and batch.session not in self.state.closed

    def check_acknowledgement(self, stream_index, batch, outputs):
        sent = [(output["sessionIdentifier"], chunks_of_ranges(output["message"]["acknowledgements"])) for output in messages_of(outputs, "chunkAcknowledgementBatch")]
        chunks = sorted(batch)
        self.report.require("acknowledgement of the batch", [(batch.session, chunks)] if self.is_open(batch) and chunks else [], sent)
        traces = [(*chunk, stream_index, batch[chunk][0]) for chunk in chunks] if self.is_open(batch) else []
        self.report.require("chunkAcknowledged traces", traces, acknowledged_traces(outputs))
