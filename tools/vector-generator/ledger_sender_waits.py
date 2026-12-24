from ledger_outputs import sent
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import COMPLETION_TIMER, CONTROL_STREAM_INDEX, RETRY_TIMER, SENDING_STATES, STREAM_RECONNECT_TIMER, UNREADABLE


class SenderWaits(LedgerPart):
    def __init__(self, role_name, chunks, opens, streams, done, report):
        self.role_name = role_name
        self.done = done
        self.report = report
        self.unreadable = None
        self.computed = None
        self.chunks = chunks
        self.opens = opens
        self.streams = streams
        self.lost_stream = None

    def observe_input(self, step_input, state_before, sessions):
        self.lost_stream, self.unreadable, self.computed = None, None, None
        if self.role_name != "sender" or state_before not in SENDING_STATES:
            return
        if self.is_a_failed_read(step_input):
            self.unreadable = step_input["entryIndex"]
        if step_input["kind"] == "sessionClosed":
            self.lost_stream = sessions.get(step_input["sessionIdentifier"])

    def is_a_failed_read(self, step_input):
        if step_input.get("reason") != UNREADABLE or self.done.is_done(step_input.get("entryIndex")):
            return False
        return step_input["kind"] == "chunkReadFailed" or step_input["kind"] == "chunkHashed" and self.report.is_current_hash(step_input)

    def observe_outputs(self, step_input, outputs, required):
        if required.get("answer") == "current":
            self.computed = step_input["entryIndex"]

    def check_reads_and_digests(self, outputs, running):
        if self.unreadable is not None and not any(message["entryIndex"] == self.unreadable for message in sent(outputs, "entryUnavailable")):
            self.require(f"{RETRY_TIMER}{self.unreadable}" in running, f"entry {self.unreadable} could not be read and has no retry timer")
        if self.computed is not None:
            self.require(COMPLETION_TIMER in running or sent(outputs, "entryEndBatch"), f"the digest of entry {self.computed} is pending without the entryBatch timer")

    def require(self, condition, wait):
        if not condition:
            raise LedgerViolation(f"a wait stays open: {wait} (PROTOCOL.md 7.14 rule 6)")

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "sender":
            return
        if state_after == "connecting":
            self.require("timedWindow" in running, "connecting without the timed window")
            self.require("reconnect" in running or CONTROL_STREAM_INDEX in self.opens.waiting, "connecting without a connect attempt or the reconnect timer")
        if state_after == "cancelling":
            self.require("timedWindow" in running, "cancelling without the timed window")
        if state_after in SENDING_STATES:
            self.check_streams(running)
            self.check_reads_and_digests(outputs, running)

    def check_streams(self, running):
        for entry_index, chunks in self.chunks.held.items():
            self.require(not chunks or f"sourceReadRetry{entry_index}" in running, f"chunks of entry {entry_index} are held without its retry timer")
        for stream in self.chunks.sessions:
            waiting = stream != CONTROL_STREAM_INDEX and self.chunks.unacknowledged.get(stream)
            self.require(not waiting or f"streamProgress{stream}" in running, f"stream {stream} has unacknowledged chunks and no progress timer")
        lost = self.lost_stream
        if lost and lost not in self.streams.retired:
            self.require(f"{STREAM_RECONNECT_TIMER}{lost}" in running, f"the lost data stream {lost} has no {STREAM_RECONNECT_TIMER} timer")
