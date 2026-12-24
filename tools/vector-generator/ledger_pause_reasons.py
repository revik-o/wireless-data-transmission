from ledger_part import LedgerPart, LedgerViolation

CONTROL_STREAM_INDEX = 0
PAUSE_RECORD = "pauseChanged"
PAUSE_MESSAGE = "transferPause"
SENDER = "sender"
RECEIVER = "receiver"
WAITING_STATE = "waitingForSender"
MESSAGES_THAT_CLEAR_THE_SENDER = ("transferOffer", "transferResumeRequest")


class PauseReasons(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.clear()

    def clear(self):
        self.reasons = {SENDER: [], RECEIVER: []}

    def of(self, side):
        return self.reasons[side]

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.clear()
            for record in step_input["records"]:
                if record["kind"] == PAUSE_RECORD:
                    self.reasons[record["pausedBy"]] = record["reasons"]
        if self.role_name == SENDER and kind == "sessionOpened" and step_input["streamIndex"] == CONTROL_STREAM_INDEX:
            self.reasons[RECEIVER] = []
        repeated = kind == "controlMessageReceived" and step_input["message"]["type"] in MESSAGES_THAT_CLEAR_THE_SENDER
        if self.role_name == RECEIVER and repeated and state_before == WAITING_STATE:
            self.reasons[SENDER] = []

    def observe_outputs(self, step_input, outputs, required):
        for output in outputs:
            for record in output.get("records", []):
                if record["kind"] == PAUSE_RECORD:
                    self.change(record["pausedBy"], record["reasons"])

    def change(self, side, reasons):
        before = self.reasons[side]
        kept = [reason for reason in before if reason in reasons]
        added = [reason for reason in reasons if reason not in before]
        if reasons != kept + added or len(added) > 1:
            raise LedgerViolation(f"pauseChanged of the {side} has the reasons {reasons} after {before}; they stand in the order in which they were added, oldest first (PROTOCOL.md 7.14)")
        self.reasons[side] = reasons

    def end_step(self, step_input, outputs, state_after, running):
        own = self.reasons[self.role_name]
        for output in outputs:
            message = output.get("message", {})
            if output["kind"] == "sendControlMessage" and message["type"] == PAUSE_MESSAGE and own[-1:] != [message["reason"]]:
                raise LedgerViolation(f"transferPause carries {message['reason']} and the newest own reason is the last of {own} (PROTOCOL.md 7.14)")
