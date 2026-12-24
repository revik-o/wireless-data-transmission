from ledger_vocabulary import CONTROL_STREAM_INDEX, RETENTION_TIMER
from transition_walker import WalkViolation

STATES_WITH_A_CONTROL_SESSION = {
    "sender": ("offering", "resuming", "sending", "paused", "cancelling"),
    "receiver": ("resuming", "receiving", "paused"),
}
STATE_WITH_A_CONTROL_SESSION_OR_RETENTION = {"receiver": "waitingForSender"}
STATES_WITHOUT_RETENTION_WHILE_OPEN = {"receiver": ("waitingForSender", "resuming", "receiving", "paused")}


class ControlSessions:
    def __init__(self, role_name):
        self.role_name = role_name
        self.open_sessions = set()

    def apply_input(self, step_input):
        kind = step_input["kind"]
        opened = kind == "sessionOpened" and step_input["streamIndex"] == CONTROL_STREAM_INDEX
        if opened or (kind == "started" and "sessionIdentifier" in step_input):
            self.open_sessions.add(step_input["sessionIdentifier"])
        if kind == "sessionClosed":
            self.open_sessions.discard(step_input["sessionIdentifier"])

    def check_step(self, outputs, state, running_timers):
        self.open_sessions -= {output["sessionIdentifier"] for output in outputs if output["kind"] == "closeSession"}
        if self.open_sessions:
            if state in STATES_WITHOUT_RETENTION_WHILE_OPEN.get(self.role_name, ()) and RETENTION_TIMER in running_timers:
                raise WalkViolation(f"the retention time runs in {state} while a control session is open (PROTOCOL.md 7.14 stopRetention)")
            return
        if state in STATES_WITH_A_CONTROL_SESSION[self.role_name]:
            raise WalkViolation(f"the {self.role_name} has no open control session in {state} (PROTOCOL.md 7.14 rule 3)")
        if state == STATE_WITH_A_CONTROL_SESSION_OR_RETENTION.get(self.role_name) and RETENTION_TIMER not in running_timers:
            raise WalkViolation(f"the {self.role_name} has no open control session in {state} and no retention time runs (PROTOCOL.md 7.14 rule 3)")
