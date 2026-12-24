from ledger_outputs import acknowledged_chunks, given, journal_records, started_timers, traced
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import ACKNOWLEDGEMENT, CONNECTED_STATES, MISMATCH, STARTING_OVER_RECORDS, WRITE_DISPOSITION
from transition_patterns import BATCH_TIMER, timer_family, timer_index

WRITTEN_RECORD = "chunksVerified"
DIFFERS = "differsFromVerified"
COMPARE_DISPOSITION = "compare"


class Batch:
    def __init__(self, stream, session):
        self.stream = stream
        self.session = session
        self.chunks = {}

    def has_written_chunks(self):
        return any(self.chunks.values())


class BatchMembers(LedgerPart):
    def __init__(self, role_name, open_sessions, settled, discarded, reasons):
        self.role_name = role_name
        self.reasons = reasons
        self.was_paused = False
        self.open_sessions = open_sessions
        self.settled = settled
        self.discarded = discarded
        self.clear()

    def clear(self):
        self.dispositions = {}
        self.open, self.flushing, self.committing = {}, {}, {}
        self.due, self.failed, self.started = [], None, None
        self.emptied = set()

    def require(self, condition, rule):
        if not condition:
            raise LedgerViolation(f"{rule} (PROTOCOL.md 7.14 closeBatch)")

    def is_paused(self):
        return any(self.reasons.of(side) for side in ("sender", "receiver"))

    def check_batches_that_must_close(self, step_input, outputs):
        if not self.was_paused and self.is_paused() and step_input["kind"] != "started":
            self.require(not self.open, f"a first pause closes the batches of the streams {sorted(self.open)}")
        ended = {self.open_sessions.at_input.get(output["sessionIdentifier"]) for output in given(outputs, "closeSession")}
        if step_input["kind"] == "sessionClosed":
            ended.add(self.input_stream)
        lost = sorted(ended & set(self.open))
        self.require(not lost, f"the session of the streams {lost} ends and closes their batches")

    def emptied_streams(self, outputs):
        entries = {record["entryIndex"] for record in journal_records(outputs) if record["kind"] in STARTING_OVER_RECORDS}
        return self.emptied | {stream for stream, batch in self.open.items() if batch.chunks and all(chunk[0] in entries for chunk in batch.chunks)}

    def join(self, stream, session, chunk, written):
        self.emptied.discard(stream)
        if stream not in self.open:
            self.open[stream] = Batch(stream, session)
            self.started = stream
        self.open[stream].chunks[chunk] = written

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.clear()
        self.input_stream = sessions.get(step_input.get("sessionIdentifier"))
        self.due, self.failed, self.started = [], None, None
        self.was_paused = self.is_paused()
        if self.role_name != "receiver" or kind not in ("chunkVerified", "chunkFailed", "filesFlushed", "journalCommitted"):
            return
        if kind == "filesFlushed":
            self.observe_flush(step_input)
        elif kind == "journalCommitted":
            self.observe_commit_result(step_input)
        elif state_before in CONNECTED_STATES:
            self.observe_chunk_result(step_input, sessions.get(step_input["sessionIdentifier"]))

    def observe_flush(self, step_input):
        if step_input["result"] != "flushed":
            self.flushing.pop(step_input["flushIdentifier"], None)

    def observe_commit_result(self, step_input):
        batch = self.committing.pop(step_input["commitIdentifier"], None)
        if batch is not None and step_input["result"] == "committed":
            self.due.append(batch)

    def observe_chunk_result(self, step_input, stream):
        chunk = (step_input["entryIndex"], step_input["chunkIndex"])
        disposition = self.dispositions.pop((step_input["sessionIdentifier"], *chunk), None)
        kept = not self.discarded.is_unacknowledged(step_input)
        if step_input["kind"] == "chunkVerified":
            if kept and disposition is not None:
                self.join(stream, step_input["sessionIdentifier"], chunk, disposition == WRITE_DISPOSITION)
            return
        self.require(step_input["reason"] != DIFFERS or disposition == COMPARE_DISPOSITION, f"{DIFFERS} is the result of a chunk that is compared, not of one with {disposition}")
        if kept:
            self.failed = (stream, step_input["sessionIdentifier"], chunk, step_input["reason"], self.settled.is_settled(chunk[0]))

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "receiver":
            return
        self.join_the_failed_chunk(outputs)
        for output in given(outputs, "setChunkDisposition"):
            self.dispositions[(output["sessionIdentifier"], output["entryIndex"], output["chunkIndex"])] = output["disposition"]
        self.forget_started_over(journal_records(outputs))
        self.close_batches(step_input, outputs)
        self.note_commit(step_input, outputs)

    def join_the_failed_chunk(self, outputs):
        if self.failed is None:
            return
        stream, session, chunk, reason, settled = self.failed
        if not traced(outputs, "chunkRejected") and (settled or reason == MISMATCH):
            self.join(stream, session, chunk, False)

    def forget_started_over(self, records):
        entries = {record["entryIndex"] for record in records if record["kind"] in STARTING_OVER_RECORDS}
        for batch in [*self.open.values(), *self.flushing.values(), *self.committing.values()]:
            batch.chunks = {chunk: written for chunk, written in batch.chunks.items() if chunk[0] not in entries}
        emptied = {stream for stream, batch in self.open.items() if not batch.chunks}
        for stream in emptied:
            del self.open[stream]
        self.emptied |= emptied

    def close_batches(self, step_input, outputs):
        closing = [timer_index(step_input["timerName"])] if step_input["kind"] == "timerFired" and timer_family(step_input["timerName"]) == BATCH_TIMER else []
        closing += [timer_index(output["timerName"]) for output in given(outputs, "cancelTimer") if timer_family(output["timerName"]) == BATCH_TIMER]
        flushes = [output["flushIdentifier"] for output in given(outputs, "flushFiles")]
        for stream in closing:
            batch = self.open.pop(stream, None)
            if batch is None:
                continue
            if not batch.has_written_chunks():
                self.due.append(batch)
            elif flushes:
                self.flushing[flushes.pop(0)] = batch

    def note_commit(self, step_input, outputs):
        if step_input["kind"] != "filesFlushed" or step_input["result"] != "flushed":
            return
        batch = self.flushing.pop(step_input["flushIdentifier"], None)
        if batch is None:
            return
        for output in given(outputs, "commitJournal"):
            if any(record["kind"] == WRITTEN_RECORD for record in output["records"]):
                self.committing[output["commitIdentifier"]] = batch
                return
        if not batch.has_written_chunks():
            self.due.append(batch)

    def expected_acknowledgements(self):
        return sorted((batch.session, sorted(batch.chunks)) for batch in self.due if batch.session in self.open_sessions.streams and batch.chunks)

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver":
            return
        self.check_batches_that_must_close(step_input, outputs)
        given_acknowledgements = sorted((output["sessionIdentifier"], sorted(acknowledged_chunks(output["message"]))) for output in given(outputs, "sendControlMessage") if output["message"]["type"] == ACKNOWLEDGEMENT)
        expected = self.expected_acknowledgements()
        self.require(given_acknowledgements == expected, f"the acknowledgements {given_acknowledgements} name other chunks than the closed batches {expected}")
        traces = sorted((trace["entryIndex"], trace["chunkIndex"]) for trace in traced(outputs, "chunkAcknowledged"))
        self.require(traces == sorted(chunk for _, chunks in expected for chunk in chunks), f"each acknowledged chunk is traced once, not {traces}")
        timers = {timer for timer in started_timers(outputs) if timer_family(timer) == BATCH_TIMER}
        owed = set() if self.started is None else {f"{BATCH_TIMER}{self.started}"}
        self.require(timers == owed, f"the batch timers {sorted(timers)} start and the batches that were empty before a chunk joined give {sorted(owed)}")
