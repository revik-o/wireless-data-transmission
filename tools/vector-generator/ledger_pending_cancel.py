from ledger_part import LedgerPart, LedgerViolation

CANCEL_RECORD = "cancelRequested"
CANCEL_MESSAGE = "transferCancel"
CONNECT_STATES = ("connecting", "waitingForDevice")
WINDOW_STATES = ("connecting", "cancelling")
WINDOW_TIMER = "timedWindow"


class PendingCancel(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.reason = None

    def required(self, step_input, state):
        if self.role_name != "sender":
            return {}
        opens = step_input["kind"] == "sessionOpened" and step_input["streamIndex"] == 0 and state in CONNECT_STATES
        expires = step_input["kind"] == "timerFired" and step_input["timerName"] == WINDOW_TIMER and state in WINDOW_STATES
        return {"pendingCancel": "yes" if self.reason else "no"} if opens or expires else {}

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.reason = None
            self.observe_records(step_input["records"])

    def observe_records(self, records):
        for record in records:
            if record["kind"] == CANCEL_RECORD:
                self.reason = record["reason"]

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "sender":
            return
        for output in outputs:
            if output["kind"] == "commitJournal":
                self.observe_records(output["records"])
            if output["kind"] == "sendControlMessage" and output["message"]["type"] == CANCEL_MESSAGE and output["message"]["reason"] != self.reason:
                raise LedgerViolation(f"transferCancel carries the reason {output['message']['reason']} and the pending cancel has {self.reason}")
