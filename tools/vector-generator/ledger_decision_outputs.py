from ledger_outputs import given, journal_records, sent, traced
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import DECISION_RECORD, TRANSFER_END_RECORD

ACCEPTED = "accepted"


class DecisionOutputs(LedgerPart):
    def __init__(self, role_name, sessions):
        self.role_name = role_name
        self.sessions = sessions
        self.decisions = {}

    def require(self, condition, output):
        if not condition:
            raise LedgerViolation(f"the decision lacks {output} (PROTOCOL.md 7.14 decide)")

    def note_the_decision(self, outputs):
        for output in given(outputs, "commitJournal"):
            for record in output["records"]:
                if record["kind"] != DECISION_RECORD:
                    continue
                decision = record["decision"]["decision"]
                self.decisions[output["commitIdentifier"]] = decision
                ended = any(other["kind"] == TRANSFER_END_RECORD for other in output["records"])
                self.require(ended == (decision != ACCEPTED), f"the transferEnded record that stands with a decision other than {ACCEPTED} and with no other")

    def check_the_answer(self, outputs, decision):
        self.require(traced(outputs, "decisionSent"), "the trace decisionSent")
        if self.sessions.control_is_open():
            self.require(sent(outputs, "transferDecision"), "transferDecision")
        if decision != ACCEPTED:
            self.require(traced(outputs, "transferFailed") and given(outputs, "transferEnded"), "the trace transferFailed and transferEnded")

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver":
            return
        if journal_records(outputs, DECISION_RECORD):
            self.note_the_decision(outputs)
        if step_input["kind"] == "journalCommitted" and step_input["result"] == "committed" and step_input["commitIdentifier"] in self.decisions:
            self.check_the_answer(outputs, self.decisions[step_input["commitIdentifier"]])
