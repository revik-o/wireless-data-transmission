from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import FREE_SPACE_TIMER, WAITING_STATE
from protocol_constants import FREE_SPACE_RESERVE_BYTES, SAFE_INTEGER_MAXIMUM

DECIDING_STATE = "deciding"
FREE_SPACE_CHECK_STATES = ("waitingForSender", "resuming", "paused")


def with_reserve(byte_count):
    return min(byte_count + FREE_SPACE_RESERVE_BYTES, SAFE_INTEGER_MAXIMUM)


class FreeSpace(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.offer = None
        self.records = []

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver" or step_input["kind"] != "started" or state_after != WAITING_STATE:
            return
        reasons = next((record["reasons"] for record in reversed(self.records) if record["kind"] == "pauseChanged" and record["pausedBy"] == "receiver"), [])
        started = any(output["kind"] == "startTimer" and output["timerName"] == FREE_SPACE_TIMER for output in outputs)
        if started != ("insufficientStorage" in reasons):
            raise LedgerViolation(f"a start with the pause reasons {reasons} {'starts' if started else 'does not start'} {FREE_SPACE_TIMER}; it starts exactly with insufficientStorage in force")

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] != "started":
            return
        self.records = step_input["records"]
        recorded = next((record["offer"] for record in step_input["records"] if record["kind"] == "offerReceived"), None)
        self.offer = step_input.get("offer", recorded)

    def required(self, step_input, state):
        if self.role_name != "receiver" or step_input["kind"] != "freeSpaceChecked":
            return {}
        if state == DECIDING_STATE:
            needed = with_reserve(self.offer["totalBytesEstimate"])
        elif state in FREE_SPACE_CHECK_STATES:
            needed = with_reserve(step_input["bytesStillToAllocate"])
        else:
            return {}
        return {"space": "below" if step_input["availableBytes"] < needed else "enough"}
