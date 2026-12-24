from ledger_part import LedgerPart, LedgerViolation

CONTROL_STREAM_INDEX = 0
STORAGE_REASONS = ("insufficientStorage", "storageUnavailable")
CHUNK_STATES = ("sending", "paused")
ACKNOWLEDGEMENT_STATES = ("sending", "paused", "cancelling")
PAUSE_STATES = ("resuming", "sending", "paused")
UNREADABLE = "sourceUnreadable"
READ_RESULT_KINDS = ("chunkReadFailed", "chunkHashed")
RETRY_TIMER = "sourceReadRetry"
ACKNOWLEDGEMENT = "chunkAcknowledgementBatch"
REJECTION = "chunkRejection"


def is_named(chunk, ranges_by_entry):
    return any(first <= chunk[1] <= last for first, last in ranges_by_entry.get(chunk[0], ()))


def acknowledged_ranges(message):
    ranges = {}
    for element in message["acknowledgements"]:
        ranges.setdefault(element["entryIndex"], []).extend(element["chunkIndexRanges"])
    return ranges


class SenderChunks(LedgerPart):
    def __init__(self, role_name, manifest, done, report, streams, pause_reasons):
        self.role_name = role_name
        self.manifest = manifest
        self.done = done
        self.report = report
        self.streams = streams
        self.pause_reasons = pause_reasons
        self.clear()

    def clear(self):
        self.sessions = {}
        self.in_progress, self.unacknowledged = {}, {}
        self.queue, self.started = set(), set()
        self.held = {}
        self.resend_when_sent = set()

    def stream_of(self, session):
        return next((stream for stream, held_session in self.sessions.items() if held_session == session), None)

    def unacknowledged_on(self, session):
        return self.unacknowledged.get(self.stream_of(session), {})

    def named_by(self, message, session):
        ranges = acknowledged_ranges(message)
        return sorted(chunk for chunk in self.unacknowledged_on(session) if is_named(chunk, ranges))

    def observe_input(self, step_input, state_before, sessions):
        if self.role_name != "sender":
            return
        kind = step_input["kind"]
        handler = {"started": self.observe_start, "sessionOpened": self.observe_session, "sessionClosed": self.observe_session_loss, "chunkSent": self.observe_sent, "chunkReadFailed": self.observe_read_failure, "controlMessageReceived": self.observe_message, "timerFired": self.observe_retry_timer}.get(kind)
        if handler is not None:
            handler(step_input, state_before)

    def observe_start(self, step_input, state_before):
        self.clear()
        for record in step_input["records"]:
            self.observe_record(record)

    def observe_session(self, step_input, state_before):
        stream = step_input["streamIndex"]
        self.sessions[stream] = step_input["sessionIdentifier"]
        self.streams.retired.discard(stream)

    def observe_session_loss(self, step_input, state_before):
        stream = self.stream_of(step_input["sessionIdentifier"])
        if stream is not None:
            self.close(stream)

    def close(self, stream):
        del self.sessions[stream]
        streams = [stream] if stream != CONTROL_STREAM_INDEX else [*self.in_progress, *self.unacknowledged]
        for other in streams:
            if other in self.in_progress:
                self.queue.add(self.in_progress.pop(other))
            self.queue |= set(self.unacknowledged.pop(other, {}))
            self.resend_when_sent.discard(other)

    def finish_in_progress(self, step_input):
        stream = self.stream_of(step_input["sessionIdentifier"])
        chunk = self.in_progress.pop(stream, None)
        if chunk != (step_input["entryIndex"], step_input["chunkIndex"]):
            raise LedgerViolation(f"{step_input['kind']} names chunk {step_input['entryIndex']}/{step_input['chunkIndex']} and stream {stream} has {chunk} in progress")
        resend = stream in self.resend_when_sent
        self.resend_when_sent.discard(stream)
        return stream, chunk, resend

    def observe_sent(self, step_input, state_before):
        if state_before not in CHUNK_STATES:
            return
        stream, chunk, resend = self.finish_in_progress(step_input)
        if resend:
            self.queue.add(chunk)
        else:
            self.unacknowledged.setdefault(stream, {})[chunk] = step_input["chunkLength"]

    def observe_read_failure(self, step_input, state_before):
        if state_before in CHUNK_STATES:
            self.finish_in_progress(step_input)

    def observe_message(self, step_input, state_before):
        message, session = step_input["message"], step_input["sessionIdentifier"]
        kind = message["type"]
        if kind == ACKNOWLEDGEMENT and state_before in ACKNOWLEDGEMENT_STATES:
            for chunk in self.named_by(message, session):
                del self.unacknowledged[self.stream_of(session)][chunk]
        if kind == REJECTION and state_before in CHUNK_STATES:
            chunk = (message["entryIndex"], message["chunkIndex"])
            if self.unacknowledged_on(session).pop(chunk, None) is not None:
                self.queue.add(chunk)
        if kind == "transferContinue" and state_before in PAUSE_STATES:
            self.observe_continue()
        if kind == "resumeState" and state_before == "resuming" and message["resumeStateComplete"]:
            self.observe_report()

    def observe_continue(self):
        if not set(self.pause_reasons.of("receiver")) & set(STORAGE_REASONS):
            return
        for stream, chunks in list(self.unacknowledged.items()):
            self.queue |= set(chunks)
            del self.unacknowledged[stream]
        self.resend_when_sent |= set(self.in_progress)

    def observe_report(self):
        self.queue, self.held, self.unacknowledged = set(), {}, {}
        self.started = set(self.report.verified)

    def observe_retry_timer(self, step_input, state_before):
        name = step_input["timerName"]
        if name.startswith(RETRY_TIMER) and state_before in CHUNK_STATES:
            self.queue |= self.held.pop(int(name[len(RETRY_TIMER):]), set())

    def observe_record(self, record):
        if record["kind"] == "entryRestarted":
            self.forget(record["entryIndex"])
            self.started = {chunk for chunk in self.started if chunk[0] != record["entryIndex"]}

    def forget(self, entry_index):
        self.queue = {chunk for chunk in self.queue if chunk[0] != entry_index}
        self.held.pop(entry_index, None)
        for chunks in self.unacknowledged.values():
            for chunk in [chunk for chunk in chunks if chunk[0] == entry_index]:
                del chunks[chunk]
        for stream, chunk in list(self.in_progress.items()):
            if chunk[0] == entry_index and self.manifest.restarts.get(entry_index):
                del self.in_progress[stream]
                self.resend_when_sent.discard(stream)

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "sender":
            return
        self.hold_unreadable_chunk(step_input, outputs)
        for output in outputs:
            if output["kind"] == "commitJournal":
                for record in output["records"]:
                    self.observe_record(record)
            if output["kind"] == "closeSession" and self.stream_of(output["sessionIdentifier"]) is not None:
                self.close(self.stream_of(output["sessionIdentifier"]))
            if output["kind"] == "sendControlMessage" and output["message"]["type"] == "entryUnavailable":
                self.forget(output["message"]["entryIndex"])
        if step_input["kind"] == "controlMessageReceived" and step_input["message"]["type"] == "entryCompletionBatch":
            for element in step_input["message"]["entries"]:
                if self.done.is_done(element["entryIndex"]):
                    self.forget(element["entryIndex"])

    def hold_unreadable_chunk(self, step_input, outputs):
        retried = any(output["kind"] == "startTimer" and output["timerName"].startswith(RETRY_TIMER) for output in outputs)
        if step_input["kind"] not in READ_RESULT_KINDS or step_input.get("reason") != UNREADABLE or not retried:
            return
        chunk = (step_input["entryIndex"], step_input["chunkIndex"])
        self.held.setdefault(chunk[0], set()).add(chunk)
        self.queue.discard(chunk)

    def start_chunk(self, stream, chunk):
        self.in_progress[stream] = chunk
        self.queue.discard(chunk)
        self.started.add(chunk)
