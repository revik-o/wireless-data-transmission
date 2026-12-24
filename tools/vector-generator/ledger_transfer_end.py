from ledger_outputs import given, journal_records, sent, traced
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import DECISION_RECORD, ENDING_STATE, TERMINAL_STATES, TRANSFER_END_RECORD

TERMINAL_TRACES = {"completed": "transferCompleted", "cancelled": "transferCancelled", "failed": "transferFailed"}
UNANSWERED_SENDER_INPUTS = ("error", "transferDecision")
SILENT_FAILURE_KINDS = ("timerFired", "started")
ANSWERING_RESULTS = ("committed", "failed")


def answer_of(outcome, step_input):
    kind, message_type = step_input["kind"], step_input.get("message", {}).get("type")
    if outcome == "completed":
        return "transferCompleted"
    if message_type == "error":
        return None
    if outcome == "cancelled":
        return "transferCancel"
    return None if kind in SILENT_FAILURE_KINDS else "error"


class TransferEnd(LedgerPart):
    def __init__(self, role_name, sessions):
        self.role_name = role_name
        self.sessions = sessions
        self.ends = {}
        self.end_commits = set()
        self.state_before = None

    def observe_input(self, step_input, state_before, sessions):
        self.state_before = state_before

    def require(self, condition, output):
        if not condition:
            raise LedgerViolation(f"the end of the transfer lacks {output} (PROTOCOL.md 7.14 endTransfer)")

    def check_the_sender(self, step_input, outputs):
        unanswered = step_input.get("message", {}).get("type") in UNANSWERED_SENDER_INPUTS
        failed = any(record["outcome"] == "failed" for record in journal_records(outputs, TRANSFER_END_RECORD))
        if failed and not unanswered and self.sessions.control_is_open():
            self.require(sent(outputs, "error"), "the transfer error")

    def note_the_end(self, step_input, outputs):
        for output in given(outputs, "commitJournal"):
            kinds = {record["kind"] for record in output["records"]}
            if TRANSFER_END_RECORD not in kinds:
                continue
            self.end_commits.add(output["commitIdentifier"])
            if DECISION_RECORD in kinds:
                continue
            record = next(record for record in output["records"] if record["kind"] == TRANSFER_END_RECORD)
            earlier = next(iter(self.ends.values()), None) if self.state_before == ENDING_STATE else None
            self.ends[output["commitIdentifier"]] = earlier or (record["outcome"], answer_of(record["outcome"], step_input))

    def announced_end(self, step_input, outputs, state_after):
        answered = step_input["kind"] == "journalCommitted" and (step_input["result"] in ANSWERING_RESULTS or state_after in TERMINAL_STATES)
        if answered and step_input["commitIdentifier"] in self.ends:
            return self.ends[step_input["commitIdentifier"]]
        completes = step_input.get("command") == "cancel" and self.state_before == ENDING_STATE
        if self.ends and (completes or given(outputs, "transferEnded")):
            return list(self.ends.values())[-1]
        return None

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name == "sender":
            self.check_the_sender(step_input, outputs)
            return
        self.note_the_end(step_input, outputs)
        if step_input["kind"] == "journalCommitted" and given(outputs, "transferEnded") and step_input["commitIdentifier"] not in self.end_commits:
            raise LedgerViolation(f"commit {step_input['commitIdentifier']} announces the end of the transfer and does not hold the transferEnded record (PROTOCOL.md 7.14 endTransfer)")
        end = self.announced_end(step_input, outputs, state_after)
        if end is None:
            return
        outcome, answer = end
        self.require(traced(outputs, TERMINAL_TRACES[outcome]), f"the trace {TERMINAL_TRACES[outcome]}")
        self.require(given(outputs, "transferEnded"), "transferEnded")
        if answer is not None and self.sessions.control_is_open():
            self.require(sent(outputs, answer), f"the message {answer}")
