from ledger_outputs import given, journal_records, sent, started_timers, traced
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONTROL_STREAM_INDEX, DECISION_RECORD, TRANSFER_END_RECORD

RESTART_RECORDS_OF_ROLE = {"sender": ("entryRestarted",), "receiver": ("entryRestartApplied", "entryProgressLost")}
ACKNOWLEDGED_RECORD = "chunksAcknowledged"
OFFER_RECORDS = {"sender": "offerSent", "receiver": "offerReceived"}
NO_CLIPBOARD_CONTENT = "none"


class CompanionOutputs(LedgerPart):
    def __init__(self, role_name, repeats, configuration):
        self.role_name = role_name
        self.configuration = configuration
        self.repeats = repeats
        self.control_sessions_opened = 0
        self.state_before = None
        self.input_stream = None

    def observe_input(self, step_input, state_before, sessions):
        self.state_before = state_before
        self.input_stream = sessions.get(step_input.get("sessionIdentifier"))
        if step_input["kind"] == "started":
            self.control_sessions_opened = 0

    def require(self, condition, rule):
        if not condition:
            raise LedgerViolation(f"{rule} (PROTOCOL.md 7.14)")

    def check_commit_trace(self, step_input, outputs):
        if step_input["kind"] != "journalCommitted" or step_input["result"] != "committed":
            return
        first = outputs[:1]
        self.require(traced(first, "journalCommitted"), "the trace journalCommitted comes first for a committed commit")

    def check_first_start(self, step_input, outputs):
        if step_input["kind"] == "started" and not step_input["records"]:
            offer = OFFER_RECORDS[self.role_name]
            self.require(journal_records(outputs, offer), f"a start without records journals {offer}")

    def check_undecided_start(self, step_input, outputs):
        if self.role_name != "receiver" or step_input["kind"] != "started":
            return
        records = {record["kind"]: record for record in step_input["records"]}
        if "offerReceived" not in records or DECISION_RECORD in records or TRANSFER_END_RECORD in records:
            return
        offer = records["offerReceived"]["offer"]
        if offer["clipboardContentKind"] != NO_CLIPBOARD_CONTENT:
            return
        if "totalBytesEstimate" in offer:
            self.require(given(outputs, "checkFreeSpace"), "a start with an offer and no decision checks the free space")
        elif self.configuration["automaticAccept"]:
            self.require(journal_records(outputs, DECISION_RECORD), "a start with an offer and no decision accepts automatically")
        else:
            self.require(given(outputs, "requestDecision"), "a start with an offer and no decision asks the user")

    def check_network_change(self, step_input, outputs):
        if step_input["kind"] == "networkChanged":
            self.require(traced(outputs, "networkChanged"), "a networkChanged input is traced")

    def check_restarts(self, outputs):
        recorded = [record["entryIndex"] for record in self.repeats.first_issued if record["kind"] in RESTART_RECORDS_OF_ROLE[self.role_name]]
        given = [trace["entryIndex"] for trace in traced(outputs, "entryRestarted")]
        self.require(recorded == given, f"each entry that is recorded as restarted {recorded} has one trace entryRestarted, not {given}")

    def check_pairs(self, outputs):
        timers = started_timers(outputs)
        self.require(("reconnect" in timers) == bool(traced(outputs, "reconnectScheduled")), "the reconnect timer and the trace reconnectScheduled go together")
        self.require(("retention" in timers) == ("retentionPersist" in timers) or "retentionPersist" in timers, "the retention timer starts with retentionPersist")

    def check_sender(self, step_input, outputs):
        self.require(len(sent(outputs, "manifestBatch")) == len(traced(outputs, "manifestBatchSent")), "each manifestBatch is traced")
        ended = [entry["entryIndex"] for message in sent(outputs, "entryEndBatch") for entry in message["entries"]]
        self.require(ended == [trace["entryIndex"] for trace in traced(outputs, "entryEnded")], f"each entry end that is sent {ended} is traced")
        if step_input["kind"] == "sessionOpened" and step_input["streamIndex"] == CONTROL_STREAM_INDEX and self.state_before in ("connecting", "waitingForDevice"):
            self.require(bool(traced(outputs, "reconnectSucceeded")) == bool(self.control_sessions_opened), "reconnectSucceeded is traced for every control session but the first")
            self.control_sessions_opened += 1
        if self.input_stream and journal_records(outputs, ACKNOWLEDGED_RECORD) and step_input["kind"] == "controlMessageReceived":
            self.require(f"streamProgress{self.input_stream}" in started_timers(outputs), "an acknowledgement restarts the progress timer of its stream")

    def end_step(self, step_input, outputs, state_after, running):
        self.check_commit_trace(step_input, outputs)
        self.check_first_start(step_input, outputs)
        self.check_undecided_start(step_input, outputs)
        self.check_network_change(step_input, outputs)
        self.check_restarts(outputs)
        self.check_pairs(outputs)
        if self.role_name == "sender":
            self.check_sender(step_input, outputs)
