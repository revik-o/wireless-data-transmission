from ledger_part import LedgerPart, LedgerViolation

CONTROL_STREAM_INDEX = 0
SENDING_STATES = ("sending", "paused")
RECONNECT_TIMER = "streamReconnect"


class SenderWaits(LedgerPart):
    def __init__(self, role_name, chunks, opens, streams):
        self.role_name = role_name
        self.chunks = chunks
        self.opens = opens
        self.streams = streams
        self.lost_stream = None

    def observe_input(self, step_input, state_before, sessions):
        self.lost_stream = None
        if self.role_name != "sender" or state_before not in SENDING_STATES:
            return
        if step_input["kind"] == "sessionClosed":
            self.lost_stream = sessions.get(step_input["sessionIdentifier"])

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

    def check_streams(self, running):
        for entry_index, chunks in self.chunks.held.items():
            self.require(not chunks or f"sourceReadRetry{entry_index}" in running, f"chunks of entry {entry_index} are held without its retry timer")
        for stream in self.chunks.sessions:
            waiting = stream != CONTROL_STREAM_INDEX and self.chunks.unacknowledged.get(stream)
            self.require(not waiting or f"streamProgress{stream}" in running, f"stream {stream} has unacknowledged chunks and no progress timer")
        lost = self.lost_stream
        if lost and lost not in self.streams.retired:
            self.require(f"{RECONNECT_TIMER}{lost}" in running, f"the lost data stream {lost} has no {RECONNECT_TIMER} timer")
