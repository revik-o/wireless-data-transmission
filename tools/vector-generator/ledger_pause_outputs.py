from ledger_outputs import journal_records, sent, traced
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONNECTED_STATES, PAUSE_RECORD, RECEIVER, RESUMING_STATE, SENDER, TRANSFER_END_RECORD, WAITING_STATE

USER_REASON = "userRequested"
CHECKED_INPUT = "partialEntriesChecked"
PEER_PAUSE_STATES = {SENDER: (RESUMING_STATE, "sending", "paused"), RECEIVER: (RESUMING_STATE, *CONNECTED_STATES)}
COMMAND_STATES = {
    (SENDER, "pause"): ("connecting", "resuming", "sending", "paused", "cancelling", "waitingForDevice"),
    (SENDER, "continue"): ("connecting", "resuming", "sending", "paused", "cancelling", "waitingForDevice"),
    (RECEIVER, "pause"): (WAITING_STATE, RESUMING_STATE, *CONNECTED_STATES),
    (RECEIVER, "continue"): (WAITING_STATE, RESUMING_STATE, "paused"),
}


class PauseOutputs(LedgerPart):
    def __init__(self, role_name, reasons, sessions, outcomes):
        self.role_name = role_name
        self.reasons = reasons
        self.sessions = sessions
        self.outcomes = outcomes
        self.accepted = False
        self.state_before = None
        self.before = {}

    def observe_input(self, step_input, state_before, sessions):
        kind, message = step_input["kind"], step_input.get("message", {})
        if kind == "started":
            self.accepted = any(record["kind"] == "decisionReceived" and record["decision"]["decision"] == "accepted" for record in step_input["records"])
        self.accepted = self.accepted or message.get("type") == "transferDecision" and message["decision"] == "accepted"
        self.state_before = state_before
        self.before = {side: list(self.reasons.of(side)) for side in (SENDER, RECEIVER)}

    def require(self, condition, output):
        if not condition:
            raise LedgerViolation(f"the pause outputs lack {output} (PROTOCOL.md 7.14 pauses)")

    def lifts_without_the_procedure(self, step_input):
        return step_input["kind"] == CHECKED_INPUT and (self.state_before == RESUMING_STATE or bool(self.outcomes.lost))

    def check_change(self, step_input, outputs, side):
        before, after = self.before[side], self.reasons.of(side)
        own = side == self.role_name
        for reason in [reason for reason in after if reason not in before]:
            self.require(any(trace["pausedBy"] == side and trace["reason"] == reason for trace in traced(outputs, "transferPaused")), f"the trace transferPaused of the {side} for {reason}")
            if own and self.sessions.control_is_open():
                self.require([message["reason"] for message in sent(outputs, "transferPause")] == [reason], f"transferPause with {reason}")
        removed = [reason for reason in before if reason not in after]
        if not removed or (own and (after or self.lifts_without_the_procedure(step_input))):
            return
        self.require(any(trace["pausedBy"] == side for trace in traced(outputs, "transferContinued")), f"the trace transferContinued of the {side}")
        if own and self.sessions.control_is_open():
            self.require(sent(outputs, "transferContinue"), "transferContinue")

    def check_message_of_the_peer(self, step_input, outputs):
        message = step_input.get("message", {})
        peer = RECEIVER if self.role_name == SENDER else SENDER
        if self.state_before not in PEER_PAUSE_STATES[self.role_name] or journal_records(outputs, TRANSFER_END_RECORD):
            return
        records = [record["reasons"] for record in journal_records(outputs, PAUSE_RECORD) if record["pausedBy"] == peer]
        if message.get("type") == "transferPause":
            self.require(records and message["reason"] in records[0], f"pauseChanged of the {peer} with {message['reason']}")
        if message.get("type") == "transferContinue" and self.before[peer]:
            self.require(records == [[]], f"pauseChanged of the {peer} without reasons")

    def check_command(self, step_input, outputs):
        command = step_input.get("command")
        if self.state_before not in COMMAND_STATES.get((self.role_name, command), ()) or (self.role_name == SENDER and not self.accepted):
            return
        in_force = USER_REASON in self.before[self.role_name]
        if in_force == (command == "continue"):
            self.require(any(record["pausedBy"] == self.role_name for record in journal_records(outputs, PAUSE_RECORD)), f"pauseChanged for userCommand {command}")

    def check_repeated_pause(self, step_input, outputs, state_after):
        opened = step_input["kind"] == "sessionOpened" and state_after == RESUMING_STATE and self.role_name == SENDER
        offered = step_input.get("message", {}).get("type") == "transferOffer" and self.state_before == WAITING_STATE and self.role_name == RECEIVER
        reported = step_input["kind"] == CHECKED_INPUT and self.state_before == RESUMING_STATE and self.role_name == RECEIVER
        own = self.reasons.of(self.role_name)
        if (opened or offered or reported) and own:
            self.require([message["reason"] for message in sent(outputs, "transferPause")] == own[-1:], f"the transferPause that repeats {own[-1]}")

    def end_step(self, step_input, outputs, state_after, running):
        for side in {record["pausedBy"] for record in journal_records(outputs, PAUSE_RECORD)}:
            self.check_change(step_input, outputs, side)
        self.check_command(step_input, outputs)
        self.check_message_of_the_peer(step_input, outputs)
        self.check_repeated_pause(step_input, outputs, state_after)
