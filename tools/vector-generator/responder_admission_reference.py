UNKNOWN_SESSIONS_PER_FINGERPRINT = 1
UNKNOWN_SESSIONS_IN_TOTAL = 4
TOKEN_VALID_MILLISECONDS = 120000
BINDING_DEADLINE_MILLISECONDS = 10000
PAIRING_TIMER_MILLISECONDS = 120000
DECISION_DEADLINE_MILLISECONDS = 120000
ADMITTED = "admitted"
LIMIT_EXCEEDED = "limitExceeded"
UNTRUSTED_PEER = "untrustedPeer"
PAIRING_TRUSTED = "trusted"
PAIRING_WAITING_FOR_USER = "waitingForUser"
PAIRING_REJECTED = "pairingRejected"


class ResponderAdmission:
    def __init__(self, shown_token=None, trusted=()):
        self.shown_token = shown_token
        self.token_used = False
        self.clock_milliseconds = 0
        self.identity_generation = 0
        self.trusted = set(trusted)
        self.open_sessions = {}
        self.unknown_sessions = {}
        self.token_sessions = {}
        self.pending_handshakes = {}
        self.deadlines = {}
        self.pending_offers = set()
        self.answered_busy = set()

    def token_is_valid(self, token):
        fresh = self.clock_milliseconds < TOKEN_VALID_MILLISECONDS
        return token is not None and token == self.shown_token and not self.token_used and fresh

    def is_token_session(self, session):
        return session in self.token_sessions

    def advance(self, milliseconds):
        self.clock_milliseconds += milliseconds
        expired = sorted((deadline, order, session) for order, (session, deadline) in enumerate(self.deadlines.items()) if deadline <= self.clock_milliseconds)
        for _, _, session in expired:
            if session in self.pending_offers:
                self.answered_busy.add(session)
            self.close(session)
        return [session for _, _, session in expired]

    def begin_handshake(self, session):
        self.pending_handshakes[session] = self.identity_generation

    def finish_handshake(self, session, fingerprint, intent_token=None):
        if self.pending_handshakes.pop(session) < self.identity_generation:
            return UNTRUSTED_PEER
        return self.admit(session, fingerprint, intent_token)

    def admit(self, session, fingerprint, intent_token=None):
        if fingerprint in self.trusted:
            self.open_sessions[session] = fingerprint
            return ADMITTED
        if self.token_is_valid(intent_token):
            if intent_token in self.token_sessions.values():
                return LIMIT_EXCEEDED
            self.token_sessions[session] = intent_token
            return self.opened_unknown(session, fingerprint)
        same_fingerprint = sum(1 for owner in self.unknown_sessions.values() if owner == fingerprint)
        if same_fingerprint >= UNKNOWN_SESSIONS_PER_FINGERPRINT or len(self.unknown_sessions) >= UNKNOWN_SESSIONS_IN_TOTAL:
            return LIMIT_EXCEEDED
        self.unknown_sessions[session] = fingerprint
        return self.opened_unknown(session, fingerprint)

    def opened_unknown(self, session, fingerprint):
        self.open_sessions[session] = fingerprint
        self.deadlines[session] = self.clock_milliseconds + BINDING_DEADLINE_MILLISECONDS
        return ADMITTED

    def refuse_non_pairing_message(self, session):
        if not self.is_token_session(session):
            raise ValueError("only a token-admitted session refuses a message that is not a pairing message")
        self.close(session)
        return UNTRUSTED_PEER

    def offer(self, session):
        if self.is_token_session(session) or session not in self.unknown_sessions:
            raise ValueError("the decision deadline applies to an offer from an unknown device on an ordinary session")
        self.pending_offers.add(session)
        self.deadlines[session] = self.clock_milliseconds + DECISION_DEADLINE_MILLISECONDS

    def decide(self, session):
        self.pending_offers.discard(session)
        self.deadlines.pop(session, None)

    def require_open(self, session):
        if session not in self.open_sessions:
            raise ClosedSessionUsed(f"{session} was closed by the device, a deadline or a refusal before this step")

    def pairing_request(self, session, token):
        self.deadlines.pop(session, None)
        admitted_with = self.token_sessions.get(session)
        if admitted_with is not None and token != admitted_with:
            return PAIRING_REJECTED
        if token is None:
            return PAIRING_WAITING_FOR_USER
        if not self.token_is_valid(token):
            return PAIRING_REJECTED
        self.token_used = True
        self.trusted.add(self.open_sessions[session])
        if self.is_token_session(session):
            self.deadlines[session] = self.clock_milliseconds + PAIRING_TIMER_MILLISECONDS
        return PAIRING_TRUSTED

    def responder_closes_after_its_result(self, session, outcome):
        return self.is_token_session(session) and outcome == PAIRING_REJECTED

    def responder_closes_after_both_results(self, session):
        return self.is_token_session(session)

    def close(self, session):
        for sessions in (self.open_sessions, self.unknown_sessions, self.token_sessions, self.deadlines):
            sessions.pop(session, None)
        self.pending_offers.discard(session)

    def reset_identity(self):
        closed = list(self.open_sessions)
        self.identity_generation += 1
        self.shown_token = None
        self.trusted.clear()
        for session in closed:
            self.close(session)
        return closed


class ClosedSessionUsed(Exception):
    pass
