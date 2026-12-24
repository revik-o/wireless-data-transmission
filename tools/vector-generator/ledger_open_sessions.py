from ledger_part import LedgerPart
from ledger_vocabulary import CONTROL_STREAM_INDEX


class OpenSessions(LedgerPart):
    def __init__(self):
        self.streams = {}
        self.at_input = {}

    def control_is_open(self):
        return CONTROL_STREAM_INDEX in self.at_input.values()

    def data_sessions(self):
        return [session for session, stream in self.at_input.items() if stream != CONTROL_STREAM_INDEX]

    def observe_ignored(self, step_input, state_before, sessions):
        if step_input["kind"] == "sessionClosed":
            self.streams.pop(step_input["sessionIdentifier"], None)

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.streams = {step_input["sessionIdentifier"]: CONTROL_STREAM_INDEX} if "sessionIdentifier" in step_input else {}
        if kind == "sessionOpened":
            self.streams[step_input["sessionIdentifier"]] = step_input["streamIndex"]
        if kind == "sessionClosed":
            self.streams.pop(step_input["sessionIdentifier"], None)
        self.at_input = dict(self.streams)

    def observe_outputs(self, step_input, outputs, required):
        for output in outputs:
            if output["kind"] == "closeSession":
                self.streams.pop(output["sessionIdentifier"], None)
