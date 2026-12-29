from discovery_cases import discovery_base
from scenario_builder import peer_fingerprint
from scenario_discovery_cases import FIRST_PEER_ADDRESS, LOCAL_SUBNET, address


def announced(scenario, label):
    position = [peer["name"] for peer in scenario.setup["peers"]].index(label)
    fingerprint = peer_fingerprint(label)
    scenario.setup["localSubnet"] = LOCAL_SUBNET
    scenario.datagram(label, "announce", discovery_base(deviceFingerprint=fingerprint, deviceName=label), address(FIRST_PEER_ADDRESS + position))
    return scenario.expect(livePeerList={"contains": [fingerprint]})
