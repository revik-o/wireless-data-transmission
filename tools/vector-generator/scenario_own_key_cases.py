from message_bases import PAIRING_TOKEN, TRANSFER_IDENTIFIER
from pairing_script import OWN_IDENTITY_LABEL, own_identity
from scenario_builder import Scenario, peer_fingerprint
from scenario_pairing_cases import request, result, setup, trust_state
from scenario_trust_cases import refused

COPY = OWN_IDENTITY_LABEL
SCANNER = "scanner"
VICTIM = "victim device"
PURPOSE_FIELDS = {"control": {}, "transferData": {"transferIdentifier": TRANSFER_IDENTIFIER, "streamIndex": 1}, "presence": {}}


def own_key_setup(*labels, qr_code=False):
    return setup(*labels, qr_code=qr_code, pairingScreenOpen=qr_code, identity=own_identity())


def refused_as_the_initiator(purpose, fields):
    scenario = Scenario(f"own-key-{purpose}-session-is-refused", f"A peer with the key of the device under test opens a {purpose} session to a device visible to everyone: untrustedPeer as the only record, then the close", own_key_setup(COPY))
    return refused(scenario.connect(COPY, purpose, **fields), COPY)


def refused_with_a_valid_token():
    scenario = Scenario("own-key-with-a-valid-token-is-refused", "A peer with the own key and the valid shown token gets untrustedPeer as the only record, then the close, and the token stays unused: the next scanner pairs with it", own_key_setup(COPY, SCANNER, qr_code=True))
    refused(scenario.connect(COPY, "control", pairingToken=PAIRING_TOKEN), COPY)
    scenario.connect(SCANNER, "control").send(SCANNER, request(PAIRING_TOKEN)).expect_message(SCANNER, result(True))
    return scenario.expect(localState=trust_state(SCANNER, "pairing"))


def aborted_as_the_responder(suffix, expected_label, words):
    labels = [COPY] if expected_label == COPY else [COPY, expected_label]
    scenario = Scenario(f"own-key-answers-a-scan-that-expects-{suffix}", f"The device under test scans a code that expects {words}, and the key that answers is its own: it aborts after message 2 with remoteKeyMismatch and never sends message 3", own_key_setup(*labels))
    scenario.local("startPairing", peer=COPY, qrToken=PAIRING_TOKEN, qrFingerprint=peer_fingerprint(expected_label))
    scenario.peer(COPY, "listen", connectionPurpose="control")
    scenario.expect(COPY, handshakeAborted={"messageThreeReceived": False})
    scenario.expect(localState={"connectionFailure": {"failureKind": "remoteKeyMismatch"}})
    return scenario.expect(localState=trust_state(COPY, "none"))


def own_key_scenarios():
    return [
        *(refused_as_the_initiator(purpose, fields) for purpose, fields in PURPOSE_FIELDS.items()),
        refused_with_a_valid_token(),
        aborted_as_the_responder("the-own-key", COPY, "its own fingerprint"),
        aborted_as_the_responder("another-device", VICTIM, "another device"),
    ]
