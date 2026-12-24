from ledger_outputs import given, journal_records
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONNECTED_STATES, CONTROL_STREAM_INDEX, OPEN_CONTROL_STATES, PAUSED_STATE, RESUMING_STATE, WAITING_STATE

GRACEFUL = ("graceful", "completed")
SUPERSEDED = ("abort", "superseded")
ALL_SESSIONS_END_STATES = (*CONNECTED_STATES, RESUMING_STATE)


class OwedCloses(LedgerPart):
    def __init__(self, role_name, sessions, outcomes):
        self.role_name = role_name
        self.sessions = sessions
        self.outcomes = outcomes
        self.state_before = None
        self.input_stream = None

    def observe_input(self, step_input, state_before, sessions):
        self.state_before = state_before
        self.input_stream = sessions.get(step_input.get("sessionIdentifier"))

    def lost_the_control_session(self, step_input, states):
        return step_input["kind"] == "sessionClosed" and self.input_stream == CONTROL_STREAM_INDEX and self.state_before in states

    def owed_by_the_sender(self, step_input, outputs, state_after):
        records = {record["kind"] for record in journal_records(outputs)}
        if "transferEnded" in records:
            return GRACEFUL, list(self.sessions.at_input)
        if "entryRestarted" in records or self.lost_the_control_session(step_input, OPEN_CONTROL_STATES):
            return SUPERSEDED, list(self.sessions.at_input)
        if step_input.get("command") == "cancel" and state_after == "cancelling" != self.state_before:
            return SUPERSEDED, self.sessions.data_sessions()
        return SUPERSEDED, []

    def owed_by_the_receiver(self, step_input):
        if step_input["kind"] == "sessionOpened":
            return self.superseded_by(step_input)
        if self.lost_the_control_session(step_input, ALL_SESSIONS_END_STATES):
            return self.sessions.data_sessions()
        if step_input["kind"] == "partialEntriesChecked" and self.state_before == PAUSED_STATE and self.outcomes.lost:
            return list(self.sessions.at_input)
        return []

    def superseded_by(self, step_input):
        stream, opened = step_input["streamIndex"], step_input["sessionIdentifier"]
        if stream == CONTROL_STREAM_INDEX:
            return [session for session in self.sessions.at_input if session != opened]
        older = [session for session, other in self.sessions.at_input.items() if other == stream and session != opened]
        return older + ([opened] if self.state_before in ("deciding", WAITING_STATE, RESUMING_STATE) else [])

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name == "sender":
            (mode, reason), owed = self.owed_by_the_sender(step_input, outputs, state_after)
        else:
            (mode, reason), owed = SUPERSEDED, self.owed_by_the_receiver(step_input)
        closed = {output["sessionIdentifier"]: (output["mode"], output["reason"]) for output in given(outputs, "closeSession")}
        for session in owed:
            if closed.get(session) != (mode, reason):
                raise LedgerViolation(f"the open session {session} gets no closeSession ({mode}, {reason}) (PROTOCOL.md 7.14 session closes)")
