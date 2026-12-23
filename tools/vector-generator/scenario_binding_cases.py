from discovery_cases import discovery_base
from message_bases import variant
from scenario_builder import Scenario, peer_fingerprint
from scenario_discovery_cases import FIRST_PEER_ADDRESS, LOCAL_SUBNET, address
from scenario_pairing_cases import TRUSTED_DEVICE, paired_trust_store, request, result, setup
from scenario_trust_cases import alive
from session_binding_reference import UNEXPECTED_MESSAGE, initiator_answer

LISTENING_PORT = 47100


def initiator_binding_cases():
    scenario = Scenario("purpose-an-unbound-initiator-session-rejects-binding-messages", "The device under test opens a control session to a trusted device and sends nothing on it yet; a transferOffer, a pairingRequest and a pairingResult that the responder sends on that unbound session are unexpectedMessage, because an initiator binds its session only with the first binding message it sends and every message it receives before that is unexpected, and the session stays open", setup(TRUSTED_DEVICE, qr_code=False, trustStore=paired_trust_store([TRUSTED_DEVICE]), localSubnet=LOCAL_SUBNET))
    payload = discovery_base(deviceFingerprint=peer_fingerprint(TRUSTED_DEVICE), deviceName="Trusted", tcpPort=LISTENING_PORT)
    scenario.datagram(TRUSTED_DEVICE, "announce", payload, address(FIRST_PEER_ADDRESS))
    scenario.local("connectToPeer", deviceFingerprint=peer_fingerprint(TRUSTED_DEVICE), connectionPurpose="control")
    scenario.peer(TRUSTED_DEVICE, "listen", connectionPurpose="control")
    for message in (variant("transferOffer"), request(), result(True)):
        scenario.send(TRUSTED_DEVICE, message)
        if initiator_answer(False, message["type"]) == UNEXPECTED_MESSAGE:
            scenario.expect_error(TRUSTED_DEVICE, UNEXPECTED_MESSAGE)
    alive(scenario, TRUSTED_DEVICE)
    return [scenario]
