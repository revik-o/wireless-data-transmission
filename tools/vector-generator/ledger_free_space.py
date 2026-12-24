from ledger_part import LedgerPart
from protocol_constants import FREE_SPACE_RESERVE_BYTES, SAFE_INTEGER_MAXIMUM

DECIDING_STATE = "deciding"
PAUSE_STATES = ("waitingForSender", "resuming", "paused")


def with_reserve(byte_count):
    return min(byte_count + FREE_SPACE_RESERVE_BYTES, SAFE_INTEGER_MAXIMUM)


class FreeSpace(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.offer = None

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] != "started":
            return
        recorded = next((record["offer"] for record in step_input["records"] if record["kind"] == "offerReceived"), None)
        self.offer = step_input.get("offer", recorded)

    def required(self, step_input, state):
        if self.role_name != "receiver" or step_input["kind"] != "freeSpaceChecked":
            return {}
        if state == DECIDING_STATE:
            needed = with_reserve(self.offer["totalBytesEstimate"])
        elif state in PAUSE_STATES:
            needed = with_reserve(step_input["bytesStillToAllocate"])
        else:
            return {}
        return {"space": "below" if step_input["availableBytes"] < needed else "enough"}
