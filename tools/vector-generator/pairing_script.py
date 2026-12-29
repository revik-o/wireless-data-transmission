from message_bases import PAIRING_TOKEN, variant
from pairing_reference import PairingDevice
from pairing_rules import OWN_SESSION
from reliability_messages import error_message
from scenario_announcement import announced
from scenario_builder import Scenario, peer_fingerprint, peer_identity
from scenario_pairing_cases import confirmation, request, result, setup, trust_state

PING_INTERVAL_MILLISECONDS = 30000
EXCHANGE_WAIT_MILLISECONDS = 10000
CROSSING_WAIT_MILLISECONDS = 10000
RATE_WINDOW_MILLISECONDS = 60000
ATTEMPTS_BEFORE_PAUSE = 5
PEER_REASON = "cancelled"
NEW_TOKEN = "KRSXG5CTMVRXEZLUKRSXG5CTMU"
OWN_IDENTITY_LABEL = "device under test"
OFFER = variant("transferOffer")


def own_identity():
    identity = peer_identity(OWN_IDENTITY_LABEL)
    return {key: value for key, value in identity.items() if key != "name"}


class PairingScript:
    def __init__(self, rules, identifier, name, labels, trusted=(), screen_open=True, token=False, identity=False, test_clock=False, visibility="everyone"):
        changes = {"visibility": visibility, "pairingScreenOpen": screen_open, "trustStore": [{"peer": label, "source": source} for label, source in trusted]}
        if token and not screen_open:
            raise ValueError(f"{identifier} shows a QR code with the pairing screen closed")
        if token:
            changes["qrCode"] = {"token": PAIRING_TOKEN}
        if identity:
            changes["identity"] = own_identity()
        self.scenario = Scenario(identifier, name, setup(*labels, qr_code=False, **changes), test_clock=test_clock)
        self.device = PairingDevice(
            rules,
            [(peer_fingerprint(label), source) for label, source in trusted],
            screen_open,
            PAIRING_TOKEN if token else None,
            peer_fingerprint(OWN_IDENTITY_LABEL) if identity else None,
            visibility,
        )

    def flush(self):
        for kind, (label, session), value in self.device.take_outputs():
            if kind == "message":
                self.scenario.expect_message(label, value, session=session)
            elif kind == "error":
                self.scenario.expect_error(label, value, session=session)
            elif kind == "closed":
                self.scenario.expect_closed(label, session=session)
            elif kind == "sas":
                self.scenario.expect_exchange_message(label, value, session)
            elif kind == "code":
                self.scenario.expect_shown_code(label, session)
            else:
                self.scenario.expect(label, noConnection=True)
        return self

    def connect(self, label, session=None, token=None):
        self.scenario.connect(label, "control", session, **({"pairingToken": token} if token else {}))
        self.device.connect((label, session), peer_fingerprint(label), token)
        return self.flush()

    def request(self, label, session=None, token=None):
        self.scenario.send(label, request(token), session)
        self.device.request((label, session), token)
        return self.flush()

    def attempt(self, label, session=None, token=None):
        return self.connect(label, session).request(label, session, token)

    def nonce(self, label, session=None):
        self.scenario.send_exchange_value(label, "sasNonce", self.scenario.next_nonce(), session)
        self.device.nonce_received((label, session))
        return self.flush()

    def shown(self, label, session=None):
        return self.attempt(label, session).nonce(label, session)

    def commitment(self, label, nonce, session=OWN_SESSION):
        self.scenario.send_exchange_value(label, "sasCommitment", nonce, session)
        self.device.commitment_received((label, session), nonce)
        return self.flush()

    def reveal(self, label, nonce, session=OWN_SESSION):
        self.scenario.send_exchange_value(label, "sasReveal", nonce, session)
        self.device.reveal_received((label, session), nonce)
        return self.flush()

    def initiator_exchange(self, label):
        nonce = self.scenario.next_nonce()
        return self.commitment(label, nonce).reveal(label, nonce)

    def confirm(self, label, confirmed=True, session=None):
        self.scenario.send(label, confirmation(confirmed), session)
        self.device.confirmation_received((label, session), confirmed)
        return self.flush()

    def answer(self, label, codes_match=True, session=None):
        self.scenario.local("answerPairing", codesMatch=codes_match)
        self.device.answer((label, session), codes_match)
        return self.flush()

    def result(self, label, trusted=True, reason=None, session=None):
        attempt = self.device.attempts.get((label, session))
        if reason not in (None, PEER_REASON) and (attempt is None or attempt.result_sent is not False):
            self.device.misuses.append(f"the peer answers a {reason} that the device under test has not sent")
        self.scenario.send(label, result(trusted, reason), session)
        self.device.result_received((label, session), trusted, reason)
        return self.flush()

    def succeed(self, label, session=None):
        return self.confirm(label, session=session).answer(label, session=session).result(label, session=session)

    def close(self, label, session=None):
        self.scenario.peer(label, "close", session)
        self.device.close_by_peer((label, session))
        return self

    def give_up(self, label, reason=PEER_REASON, session=None):
        return self.result(label, False, reason, session).close(label, session)

    def cancel(self, label, session=None):
        self.scenario.local("cancelPairing")
        self.device.cancel((label, session))
        return self.flush()

    def pairing_screen(self, is_open, token=None):
        self.scenario.local("openPairingScreen" if is_open else "closePairingScreen", **({"token": token} if token else {}))
        self.device.open_pairing_screen(is_open, token)
        return self.flush()

    def offer(self, label, session=None):
        self.scenario.send(label, OFFER, session)
        self.device.offer((label, session))
        return self.flush()

    def start(self, label, token=None, fingerprint_in_the_code=None):
        if token is None:
            announced(self.scenario, label)
        code = {"qrToken": token} if token else {}
        if fingerprint_in_the_code:
            code["qrFingerprint"] = fingerprint_in_the_code
        self.scenario.local("startPairing", peer=label, **code)
        self.device.start(label, peer_fingerprint(label), by_qr_code=token is not None)
        return self.flush()

    def handshake_fails(self, label):
        self.scenario.peer(label, "listen", OWN_SESSION, connectionPurpose="control")
        self.scenario.expect(label, session=OWN_SESSION, handshakeAborted={"messageThreeReceived": False})
        self.scenario.expect(localState={"connectionFailure": {"failureKind": "remoteKeyMismatch"}})
        self.device.start_fails(label)
        return self.flush()

    def listen(self, label, token=None):
        self.scenario.peer(label, "listen", OWN_SESSION, connectionPurpose="control")
        self.device.listen(label, token)
        return self.flush()

    def duplicate_session(self, label):
        self.scenario.send(label, error_message("duplicateSession", with_identifier=False), OWN_SESSION)
        self.device.duplicate_session_received(label)
        if (label, OWN_SESSION) not in self.device.open_links:
            self.scenario.peer(label, "close", OWN_SESSION)
        return self.flush()

    def advance(self, milliseconds):
        remaining = milliseconds
        while remaining > 0:
            step = min(PING_INTERVAL_MILLISECONDS, remaining)
            remaining -= step
            self.scenario.local("advanceTestClock", milliseconds=step)
            self.device.advance(step)
            self.flush()
            if remaining:
                for label, session in list(self.device.open_links):
                    self.alive(label, session)
        return self

    def alive(self, label, session=None):
        self.scenario.peer(label, "ping", session).expect(label, session=session, pong=True)
        return self

    def quiet(self, label, session=None):
        self.scenario.expect(label, session=session, noMessage=True)
        return self

    def trust(self, label):
        source = self.device.trust.get(peer_fingerprint(label), "none")
        self.scenario.expect(localState=trust_state(label, source))
        return self

    def no_code(self, label, session=None):
        self.scenario.expect(localState={"shownCode": {"peer": label, **({"session": session} if session else {}), "shown": False}})
        return self

    def timed_out(self):
        if not self.device.timed_out:
            self.device.misuses.append("the reference has not ended the attempt of the user as timed out")
        self.scenario.expect(localState={"pairingAttempt": "timedOut"})
        return self
