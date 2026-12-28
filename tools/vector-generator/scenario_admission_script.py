from responder_admission_reference import ADMITTED, LIMIT_EXCEEDED, PAIRING_REJECTED, PAIRING_TRUSTED, PAIRING_WAITING_FOR_USER, ResponderAdmission
from message_bases import variant
from reliability_messages import cancel, decision
from scenario_builder import Scenario, peer_fingerprint
from scenario_pairing_cases import paired_trust_store, request, result, setup, trust_state
from scenario_trust_cases import alive, refused

OFFER = variant("transferOffer")


class AdmissionScript:
    def __init__(self, identifier, name, *labels, trusted=(), shown_token=None, **changes):
        qr_code = {"qrCode": {"token": shown_token}} if shown_token else {}
        self.scenario = Scenario(identifier, name, setup(*labels, qr_code=False, trustStore=paired_trust_store(trusted), **qr_code, **changes), test_clock=True)
        self.reference = ResponderAdmission(shown_token, [peer_fingerprint(label) for label in trusted])

    def advance(self, milliseconds):
        closed = self.reference.advance(milliseconds)
        self.scenario.local("advanceTestClock", milliseconds=milliseconds)
        for label, session in closed:
            if (label, session) in self.reference.answered_busy:
                self.scenario.expect_message(label, decision("busy", streams=1), session=session)
            self.scenario.expect_closed(label, session=session)
        if any(key in self.reference.answered_busy for key in closed):
            self.scenario.expect(localState={"pendingDecisions": len(self.reference.pending_offers)})
        return self.synchronized() if closed else self

    def advance_with_pings(self, label, total_milliseconds, interval_milliseconds, session=None):
        remaining = total_milliseconds
        while remaining > 0:
            step = min(interval_milliseconds, remaining)
            self.advance(step).expect_alive(label, session)
            remaining -= step
        return self

    def offer(self, label, session=None):
        self.reference.require_open((label, session))
        self.reference.offer((label, session))
        self.scenario.send(label, OFFER, session).code_exchange_with_the_device_as_responder(label, session).expect(label, session=session, noMessage=True)
        self.scenario.expect(localState={"pendingDecisions": len(self.reference.pending_offers)})
        return self

    def accept(self, label, session=None):
        self.reference.require_open((label, session))
        self.reference.decide((label, session))
        self.scenario.local("decide", decision="accepted", trustSender=False)
        self.scenario.expect_message(label, decision("accepted", streams=1), session=session)
        return self

    def cancel_transfer(self, label, session=None):
        self.reference.require_open((label, session))
        self.reference.close((label, session))
        self.scenario.send(label, cancel("userRequested"), session).expect_message(label, cancel("userRequested"), session=session)
        self.scenario.expect_closed(label, session=session)
        return self.synchronized()

    def synchronized(self):
        counts = {"count": len(self.reference.unknown_sessions), "tokenAdmitted": len(self.reference.token_sessions)}
        self.scenario.expect(localState={"unknownSessions": counts})
        return self

    def send_non_pairing_message(self, label, message, session=None):
        self.reference.require_open((label, session))
        self.reference.refuse_non_pairing_message((label, session))
        self.scenario.send(label, message, session)
        refused(self.scenario, label, session)
        return self.synchronized()

    def connect(self, label, session=None, token=None, purpose="control"):
        self.scenario.connect(label, purpose, session, **({"pairingToken": token} if token else {}))
        return self.observe(label, session, self.reference.admit((label, session), peer_fingerprint(label), token), purpose)

    def begin_handshake(self, label, session=None):
        self.reference.begin_handshake((label, session))
        self.scenario.connect(label, "control", session, pauseBeforeMessageThree=True)
        return self

    def finish_handshake(self, label, session=None):
        self.scenario.peer(label, "finishHandshake", session)
        return self.observe(label, session, self.reference.finish_handshake((label, session), peer_fingerprint(label)), "control")

    def observe(self, label, session, outcome, purpose):
        if outcome == ADMITTED:
            if purpose == "presence":
                self.scenario.expect_message(label, self.scenario.presence_status(), session=session)
            alive(self.scenario, label, session)
        elif outcome == LIMIT_EXCEEDED:
            self.scenario.expect_error(label, LIMIT_EXCEEDED, session=session).expect_closed(label, session=session)
        else:
            refused(self.scenario, label, session)
        return self

    def fill_unknown_slots(self, labels):
        for label in labels:
            self.connect(label)
        return self

    def pair(self, label, token=None, session=None, answer_result=True):
        key = (label, session)
        self.reference.require_open(key)
        outcome = self.reference.pairing_request(key, token)
        self.scenario.send(label, request(token), session)
        if outcome == PAIRING_WAITING_FOR_USER:
            self.scenario.code_exchange_with_the_device_as_responder(label, session)
            self.scenario.expect(label, session=session, noMessage=True).expect(localState={"pairingAttempt": "waitingForUser"})
            return self
        trusted = outcome == PAIRING_TRUSTED
        answer = result(True) if trusted else result(False, PAIRING_REJECTED)
        self.scenario.expect_message(label, answer, session=session)
        if self.reference.responder_closes_after_its_result(key, outcome):
            self.reference.close(key)
            self.scenario.expect_closed(label, session=session).expect(localState=trust_state(label, "none"))
            return self.synchronized()
        if not answer_result:
            return self
        self.scenario.send(label, answer, session)
        if self.reference.responder_closes_after_both_results(key):
            self.reference.close(key)
            self.scenario.expect_closed(label, session=session).expect(localState=trust_state(label, "pairing"))
            return self.synchronized()
        self.scenario.expect(localState=trust_state(label, "pairing" if trusted else "none"))
        return self.close(label, session)

    def close(self, label, session=None):
        self.reference.require_open((label, session))
        self.reference.close((label, session))
        self.scenario.peer(label, "close", session)
        return self.synchronized()

    def reset_identity(self):
        closed = self.reference.reset_identity()
        self.scenario.local("resetIdentity")
        for label, session in closed:
            refused(self.scenario, label, session)
        return self.synchronized()

    def expect_alive(self, label, session=None):
        self.reference.require_open((label, session))
        alive(self.scenario, label, session)
        return self

    def expect_trust(self, label, source):
        self.scenario.expect(localState=trust_state(label, source))
        return self
