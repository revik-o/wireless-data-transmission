from discovery_cases import discovery_base
from scenario_builder import Scenario, numbered_identity, peer_fingerprint, peer_identity

LOCAL_SUBNET = "192.168.1.0/24"
FIRST_PEER_ADDRESS = 11
LIST_LIMIT = 256
FINGERPRINTS_PER_ADDRESS = 4
REPLIES_PER_SECOND = 20


def address(number):
    return f"192.168.1.{number}"


def announce_payload(label, number, **changes):
    identity = numbered_identity(label, number)
    return identity, discovery_base(deviceFingerprint=identity["deviceFingerprint"], deviceName=f"Peer {number}", **changes)


def filled_list(scenario, label="listed", advance_milliseconds=0):
    fingerprints = []
    for number in range(LIST_LIMIT):
        identity, payload = announce_payload(label, number)
        scenario.datagram(f"{label} {number}", "announce", payload, address(FIRST_PEER_ADDRESS + number // FINGERPRINTS_PER_ADDRESS))
        fingerprints.append(identity["deviceFingerprint"])
        if advance_milliseconds:
            scenario.local("advanceTestClock", milliseconds=advance_milliseconds)
    return fingerprints


def trusted_entry(label):
    return {"deviceFingerprint": peer_fingerprint(label), "source": "pairing"}


def trusted_announcement(scenario, label, source_address):
    scenario.datagram(label, "announce", discovery_base(deviceFingerprint=peer_fingerprint(label), deviceName=label), source_address)


def setup(**changes):
    return {"visibility": "everyone", "localSubnet": LOCAL_SUBNET, "settings": {}, **changes}


def full_list_cases():
    cases = []
    full = Scenario("discovery-list-limit-256", "The live list holds 256 peers: the 257th adds nothing, and a peer that is listed is still refreshed", setup())
    fingerprints = filled_list(full)
    full.expect(livePeerList={"count": LIST_LIMIT, "contains": [fingerprints[0], fingerprints[-1]]})
    extra, payload = announce_payload("extra", 0)
    full.datagram("extra 0", "announce", payload, address(200))
    full.expect(livePeerList={"count": LIST_LIMIT, "notContains": [extra["deviceFingerprint"]]})
    _, refreshed = announce_payload("listed", 0, tcpPort=47099)
    full.datagram("listed 0", "announce", refreshed, address(FIRST_PEER_ADDRESS))
    full.expect(livePeerList={"count": LIST_LIMIT, "entries": [{"deviceFingerprint": fingerprints[0], "tcpPort": 47099}]})
    cases.append(full)
    return cases


def eviction_cases():
    setup_with_trust = setup(trustStore=[trusted_entry("trusted")], peers=[peer_identity("trusted")])
    tie = Scenario("discovery-trusted-peer-evicts-the-lowest-fingerprint-on-a-tie", "A trusted peer that would pass the 256 limit evicts the unknown peer whose last datagram is oldest; with all datagrams at one instant the lowest fingerprint in byte order goes", setup_with_trust, test_clock=True)
    fingerprints = filled_list(tie)
    trusted_announcement(tie, "trusted", address(200))
    tie.expect(livePeerList={"count": LIST_LIMIT, "contains": [peer_fingerprint("trusted")], "notContains": [min(fingerprints)]})
    oldest = Scenario("discovery-trusted-peer-evicts-the-oldest-unknown-peer", "The unknown peer with the oldest last datagram is evicted, not the lowest fingerprint", setup_with_trust, test_clock=True)
    timed = filled_list(oldest, advance_milliseconds=1)
    trusted_announcement(oldest, "trusted", address(200))
    oldest.expect(livePeerList={"count": LIST_LIMIT, "contains": [peer_fingerprint("trusted"), min(timed)], "notContains": [timed[0]]})
    refreshed = Scenario("discovery-refresh-protects-a-peer-from-eviction", "A refresh moves a peer's last datagram forward, so the next oldest peer is evicted", setup_with_trust, test_clock=True)
    kept = filled_list(refreshed, advance_milliseconds=1)
    _, payload = announce_payload("listed", 0)
    refreshed.datagram("listed 0", "announce", payload, address(FIRST_PEER_ADDRESS))
    trusted_announcement(refreshed, "trusted", address(200))
    refreshed.expect(livePeerList={"count": LIST_LIMIT, "contains": [kept[0], peer_fingerprint("trusted")], "notContains": [kept[1]]})
    address_limit = Scenario("discovery-trusted-peer-evicts-the-oldest-on-its-address", "A trusted peer that would pass the 4 per address limit evicts the unknown peer of that address with the oldest last datagram", setup_with_trust, test_clock=True)
    unknown = []
    for number in range(FINGERPRINTS_PER_ADDRESS):
        identity, payload = announce_payload("shared", number)
        address_limit.datagram(f"shared {number}", "announce", payload, address(FIRST_PEER_ADDRESS))
        address_limit.local("advanceTestClock", milliseconds=1)
        unknown.append(identity["deviceFingerprint"])
    trusted_announcement(address_limit, "trusted", address(FIRST_PEER_ADDRESS))
    address_limit.expect(livePeerList={"count": FINGERPRINTS_PER_ADDRESS, "contains": [peer_fingerprint("trusted"), *unknown[1:]], "notContains": [unknown[0]]})
    only_trusted_address = Scenario("discovery-address-holding-only-trusted-peers-adds-nothing", "When the 4 fingerprints of an address are all trusted, a fifth trusted peer adds nothing", setup(trustStore=[trusted_entry(f"trusted {number}") for number in range(FINGERPRINTS_PER_ADDRESS + 1)]))
    for number in range(FINGERPRINTS_PER_ADDRESS + 1):
        trusted_announcement(only_trusted_address, f"trusted {number}", address(FIRST_PEER_ADDRESS))
    only_trusted_address.expect(livePeerList={"count": FINGERPRINTS_PER_ADDRESS, "notContains": [peer_fingerprint(f"trusted {FINGERPRINTS_PER_ADDRESS}")]})
    only_trusted_list = Scenario("discovery-list-holding-only-trusted-peers-adds-nothing", "When the 256 listed peers are all trusted, a 257th trusted peer adds nothing", setup(trustStore=[trusted_entry(f"trusted {number}") for number in range(LIST_LIMIT + 1)]))
    for number in range(LIST_LIMIT + 1):
        trusted_announcement(only_trusted_list, f"trusted {number}", address(FIRST_PEER_ADDRESS + number // FINGERPRINTS_PER_ADDRESS))
    only_trusted_list.expect(livePeerList={"count": LIST_LIMIT, "notContains": [peer_fingerprint(f"trusted {LIST_LIMIT}")]})
    return [tie, oldest, refreshed, address_limit, only_trusted_address, only_trusted_list]


def per_address_cases():
    scenario = Scenario("discovery-four-fingerprints-per-address", "A fifth fingerprint from one source address adds nothing; the four listed ones are still refreshed", setup())
    fingerprints = []
    for number in range(FINGERPRINTS_PER_ADDRESS + 1):
        identity, payload = announce_payload("shared", number)
        scenario.datagram(f"shared {number}", "announce", payload, address(FIRST_PEER_ADDRESS))
        fingerprints.append(identity["deviceFingerprint"])
    scenario.expect(livePeerList={"count": FINGERPRINTS_PER_ADDRESS, "contains": fingerprints[:FINGERPRINTS_PER_ADDRESS], "notContains": [fingerprints[-1]]})
    _, refreshed = announce_payload("shared", 0, tcpPort=47098)
    scenario.datagram("shared 0", "announce", refreshed, address(FIRST_PEER_ADDRESS))
    scenario.expect(livePeerList={"count": FINGERPRINTS_PER_ADDRESS, "entries": [{"deviceFingerprint": fingerprints[0], "tcpPort": 47098}]})
    return [scenario]


def reply_cases():
    total = Scenario("discovery-twenty-replies-per-second", "The 21st query from distinct addresses within one second gets no reply", setup(), test_clock=True)
    for number in range(REPLIES_PER_SECOND + 1):
        _, payload = announce_payload("asking", number)
        total.datagram(f"asking {number}", "query", payload, address(FIRST_PEER_ADDRESS + number))
    for number in range(REPLIES_PER_SECOND):
        total.expect(f"asking {number}", datagram={"kind": "reply", "destination": address(FIRST_PEER_ADDRESS + number)})
    total.expect(f"asking {REPLIES_PER_SECOND}", noDatagram=True)
    one = Scenario("discovery-one-reply-per-address-per-second", "A second query from one address within a second gets no reply; one a second later does", setup(), test_clock=True)
    _, payload = announce_payload("asking", 0)
    one.datagram("asking 0", "query", payload, address(FIRST_PEER_ADDRESS))
    one.expect("asking 0", datagram={"kind": "reply", "destination": address(FIRST_PEER_ADDRESS)})
    one.datagram("asking 0", "query", payload, address(FIRST_PEER_ADDRESS))
    one.expect("asking 0", noDatagram=True)
    one.local("advanceTestClock", milliseconds=1000)
    one.datagram("asking 0", "query", payload, address(FIRST_PEER_ADDRESS))
    one.expect("asking 0", datagram={"kind": "reply", "destination": address(FIRST_PEER_ADDRESS)})
    outside = Scenario("discovery-query-from-outside-the-subnet", "A query from outside the subnet of the receiving interface is dropped without a reply", setup())
    _, payload = announce_payload("asking", 0)
    outside.datagram("asking 0", "query", payload, "10.9.8.7")
    outside.expect("asking 0", noDatagram=True)
    outside.expect(livePeerList={"count": 0})
    hidden = Scenario("discovery-hidden-device-sends-nothing", "A Hidden device answers no query, but its list stays current", setup(visibility="hidden"))
    _, payload = announce_payload("asking", 0)
    hidden.datagram("asking 0", "announce", payload, address(FIRST_PEER_ADDRESS))
    hidden.expect(livePeerList={"count": 1, "contains": [numbered_identity("asking", 0)["deviceFingerprint"]]})
    hidden.datagram("asking 0", "query", payload, address(FIRST_PEER_ADDRESS))
    hidden.expect("asking 0", noDatagram=True)
    return [total, one, outside, hidden]


def discovery_scenarios():
    return [*full_list_cases(), *eviction_cases(), *per_address_cases(), *reply_cases()]
