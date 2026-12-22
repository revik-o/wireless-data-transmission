from discovery_cases import discovery_base
from message_bases import PAIRING_TOKEN
from scenario_builder import Scenario, peer_fingerprint
from scenario_discovery_cases import FIRST_PEER_ADDRESS, LOCAL_SUBNET, address
from scenario_pairing_cases import setup, trust_state

IMPOSTOR = "impostor device"
VICTIM = "victim device"
IMPOSTOR_PORT = 47100


def spoofed_announcement(scenario):
    payload = discovery_base(deviceFingerprint=peer_fingerprint(VICTIM), deviceName="Victim", tcpPort=IMPOSTOR_PORT)
    return scenario.datagram(IMPOSTOR, "announce", payload, address(FIRST_PEER_ADDRESS))


def aborted_before_message_three(scenario, purpose, victim_source):
    scenario.peer(IMPOSTOR, "listen", connectionPurpose=purpose)
    scenario.expect(IMPOSTOR, handshakeAborted={"messageThreeReceived": False})
    scenario.expect(IMPOSTOR, noMessage=True)
    scenario.expect(localState={"connectionFailure": {"failureKind": "remoteKeyMismatch"}})
    scenario.expect(localState=trust_state(VICTIM, victim_source))
    return scenario.expect(localState=trust_state(IMPOSTOR, "none"))


def initiator_check_cases():
    qr = Scenario("pairing-initiator-qr-fingerprint-mismatch", "The device under test scans a QR code whose fingerprint differs from the key of the device that answers: it aborts after message 2 and never sends message 3, so the harness sees no deviceHello and no pairingRequest; the failure kind is remoteKeyMismatch and the trust store stays unchanged", setup(IMPOSTOR, VICTIM, qr_code=False, localSubnet=LOCAL_SUBNET))
    qr.local("startPairing", peer=IMPOSTOR, qrToken=PAIRING_TOKEN, qrFingerprint=peer_fingerprint(VICTIM))
    aborted_before_message_three(qr, "control", "none")
    trusted = Scenario("pairing-initiator-trusted-peer-with-a-changed-key", "The device under test connects to a trusted device whose discovery entry now answers with another key: it aborts after message 2 and never sends message 3; the failure kind is remoteKeyMismatch and the trust of the device stays as it was", setup(IMPOSTOR, VICTIM, qr_code=False, trustStore=[{"peer": VICTIM, "source": "pairing"}], localSubnet=LOCAL_SUBNET))
    spoofed_announcement(trusted).local("connectToPeer", deviceFingerprint=peer_fingerprint(VICTIM), connectionPurpose="presence")
    aborted_before_message_three(trusted, "presence", "pairing")
    discovered = Scenario("pairing-initiator-discovery-entry-with-another-key", "The device under test starts pairing with a device chosen from discovery whose beacon fingerprint differs from the key that answers: it aborts after message 2 and never sends message 3; the failure kind is remoteKeyMismatch and the trust store stays unchanged", setup(IMPOSTOR, VICTIM, qr_code=False, localSubnet=LOCAL_SUBNET))
    spoofed_announcement(discovered).local("startPairing", deviceFingerprint=peer_fingerprint(VICTIM))
    aborted_before_message_three(discovered, "control", "none")
    return [qr, trusted, discovered]
