from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONTROL_STREAM_INDEX, RESTARTED_RECORD

FIRST_BASE_MILLISECONDS = 1000
LAST_BASE_MILLISECONDS = 30000
RECONNECT_TIMER = "reconnect"
STABLE_TIMER = "sessionStable"
REQUESTED_RESTART_INPUT = "sourceInspected"
DEVICE_WAITING_STATE = "waitingForDevice"
WAITING_RESET_INPUTS = ("peerSeen", "networkChanged")


class RestartBackoff(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.reset()

    def reset(self):
        self.attempt = 0
        self.reconnected_for_the_receiver = False

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        retried = kind == "userCommand" and step_input["command"] == "retry"
        seen_while_waiting = state_before == DEVICE_WAITING_STATE and (kind in WAITING_RESET_INPUTS or retried)
        stable = kind == "timerFired" and step_input["timerName"] == STABLE_TIMER
        if kind == "started" or seen_while_waiting or stable:
            self.reset()

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "sender":
            return
        if any(record["kind"] == RESTARTED_RECORD for output in outputs if output["kind"] == "commitJournal" for record in output["records"]):
            self.check_reconnect(step_input, outputs)
        self.attempt += sum(1 for output in outputs if output["kind"] == "startTimer" and output["timerName"] == RECONNECT_TIMER)

    def check_reconnect(self, step_input, outputs):
        requested = step_input["kind"] == REQUESTED_RESTART_INPUT
        delayed = [output["delayMilliseconds"] for output in outputs if output["kind"] == "startTimer" and output["timerName"] == RECONNECT_TIMER]
        immediate = any(output["kind"] == "openSession" and output["streamIndex"] == CONTROL_STREAM_INDEX for output in outputs)
        backs_off = requested and self.reconnected_for_the_receiver
        expected = [min(FIRST_BASE_MILLISECONDS << self.attempt, LAST_BASE_MILLISECONDS)] if backs_off else []
        if delayed != expected or immediate == backs_off:
            raise LedgerViolation(f"the restart reconnects {'at once' if immediate else 'not at once'} with the delays {delayed}; expected {'the delays ' + str(expected) if backs_off else 'a reconnect at once'} (PROTOCOL.md 7.13 step 2)")
        self.reconnected_for_the_receiver = self.reconnected_for_the_receiver or requested
