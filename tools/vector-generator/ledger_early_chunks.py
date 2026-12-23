from ledger_part import LedgerPart

BEFORE_THE_DECISION_STATE = "deciding"
AFTER_THE_DECISION_STATES = ("waitingForSender", "resuming")


class EarlyChunks(LedgerPart):
    def required(self, step_input, state):
        if step_input["kind"] != "chunkStarted":
            return {}
        if state == BEFORE_THE_DECISION_STATE:
            return {"earlyChunk": "beforeTheDecision"}
        return {"earlyChunk": "afterTheDecision"} if state in AFTER_THE_DECISION_STATES else {}
