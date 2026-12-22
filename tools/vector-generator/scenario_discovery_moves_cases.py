from scenario_builder import Scenario, peer_fingerprint, peer_identity
from scenario_discovery_cases import FINGERPRINTS_PER_ADDRESS, FIRST_PEER_ADDRESS, LIST_LIMIT, address, announce_payload, filled_list, setup, trusted_announcement, trusted_entry
from discovery_cases import discovery_base

WIDE_SUBNET = "192.168.0.0/16"
SPOOF_ADDRESS_COUNT = 256
FULL_ADDRESS_COUNT = LIST_LIMIT // FINGERPRINTS_PER_ADDRESS
INSIDE_STALENESS_MILLISECONDS = 5000
OUTSIDE_STALENESS_MILLISECONDS = 60000


def wide_address(number):
    return f"192.168.{number // 250 + 1}.{number % 250 + 1}"


def full_address_with(scenario, label, source_address, advance_milliseconds=1):
    fingerprints = []
    for number in range(FINGERPRINTS_PER_ADDRESS):
        identity, payload = announce_payload(label, number)
        scenario.datagram(f"{label} {number}", "announce", payload, source_address)
        fingerprints.append(identity["deviceFingerprint"])
        if advance_milliseconds:
            scenario.local("advanceTestClock", milliseconds=advance_milliseconds)
    return fingerprints


def both_caps_cases():
    trusted = setup(trustStore=[trusted_entry("trusted")], peers=[peer_identity("trusted")])
    trusted_case = Scenario("discovery-both-caps-at-once-the-address-limit-decides-for-a-trusted-peer", "With 256 entries listed and the address full, a trusted peer replaces the oldest unknown entry of that address, not the oldest of the list", trusted, test_clock=True)
    fingerprints = filled_list(trusted_case, advance_milliseconds=1)
    target_address = FIRST_PEER_ADDRESS + 10
    at_address = fingerprints[10 * FINGERPRINTS_PER_ADDRESS:11 * FINGERPRINTS_PER_ADDRESS]
    trusted_announcement(trusted_case, "trusted", address(target_address))
    trusted_case.expect(livePeerList={"count": LIST_LIMIT, "contains": [peer_fingerprint("trusted"), fingerprints[0], *at_address[1:]], "notContains": [at_address[0]]})
    unknown_case = Scenario("discovery-both-caps-at-once-an-unknown-peer-adds-nothing", "With 256 entries listed and the address full, an unknown peer adds nothing and evicts nothing", setup())
    unknown_fingerprints = filled_list(unknown_case)
    _, payload = announce_payload("outsider", 0)
    unknown_case.datagram("outsider 0", "announce", payload, address(FIRST_PEER_ADDRESS))
    unknown_case.expect(livePeerList={"count": LIST_LIMIT, "contains": [unknown_fingerprints[0], unknown_fingerprints[-1]], "notContains": [announce_payload("outsider", 0)[0]["deviceFingerprint"]]})
    return [trusted_case, unknown_case]


def move_cases():
    plain = Scenario("discovery-a-listed-peer-moves-to-its-new-address", "A peer that announces from another address moves its entry and refreshes it: the number of entries stays", setup())
    identity, payload = announce_payload("mover", 0)
    plain.datagram("mover 0", "announce", payload, address(FIRST_PEER_ADDRESS))
    _, moved = announce_payload("mover", 0, tcpPort=47097)
    plain.datagram("mover 0", "announce", moved, address(FIRST_PEER_ADDRESS + 1))
    plain.expect(livePeerList={"count": 1, "entries": [{"deviceFingerprint": identity["deviceFingerprint"], "tcpPort": 47097, "sourceAddress": address(FIRST_PEER_ADDRESS + 1)}]})
    full_list = Scenario("discovery-a-move-is-not-limited-by-the-list-limit", "With 256 entries listed, a listed peer still moves to an address that has room", setup())
    fingerprints = filled_list(full_list)
    _, moved = announce_payload("listed", 0, tcpPort=47096)
    full_list.datagram("listed 0", "announce", moved, address(FIRST_PEER_ADDRESS + FULL_ADDRESS_COUNT))
    full_list.expect(livePeerList={"count": LIST_LIMIT, "entries": [{"deviceFingerprint": fingerprints[0], "tcpPort": 47096, "sourceAddress": address(FIRST_PEER_ADDRESS + FULL_ADDRESS_COUNT)}]})
    unknown_into_full = Scenario("discovery-an-unknown-peer-cannot-move-into-a-full-address", "A move into an address that holds 4 entries is an addition at a full address: for an unknown peer nothing changes, and its entry is not refreshed", setup(), test_clock=True)
    unknown_into_full.datagram("mover 0", "announce", payload, address(FIRST_PEER_ADDRESS))
    full_address_with(unknown_into_full, "resident", address(FIRST_PEER_ADDRESS + 1))
    _, rejected = announce_payload("mover", 0, tcpPort=47095)
    unknown_into_full.datagram("mover 0", "announce", rejected, address(FIRST_PEER_ADDRESS + 1))
    unknown_into_full.expect(livePeerList={"count": FINGERPRINTS_PER_ADDRESS + 1, "entries": [{"deviceFingerprint": identity["deviceFingerprint"], "tcpPort": 47002, "sourceAddress": address(FIRST_PEER_ADDRESS)}]})
    trusted_into_full = Scenario("discovery-a-trusted-peer-moves-into-a-full-address-and-evicts-one", "A trusted peer that moves into a full address replaces the unknown entry of that address with the oldest datagram, and leaves its old address", setup(trustStore=[trusted_entry("trusted")], peers=[peer_identity("trusted")]), test_clock=True)
    trusted_announcement(trusted_into_full, "trusted", address(FIRST_PEER_ADDRESS))
    residents = full_address_with(trusted_into_full, "resident", address(FIRST_PEER_ADDRESS + 1))
    trusted_into_full.datagram("trusted", "announce", discovery_base(deviceFingerprint=peer_fingerprint("trusted"), deviceName="trusted", tcpPort=47094), address(FIRST_PEER_ADDRESS + 1))
    trusted_into_full.expect(livePeerList={"count": FINGERPRINTS_PER_ADDRESS, "contains": [peer_fingerprint("trusted"), *residents[1:]], "notContains": [residents[0]], "entries": [{"deviceFingerprint": peer_fingerprint("trusted"), "tcpPort": 47094, "sourceAddress": address(FIRST_PEER_ADDRESS + 1)}]})
    return [plain, full_list, unknown_into_full, trusted_into_full]


def spoof_cases():
    one_entry = Scenario("discovery-one-fingerprint-from-256-addresses-holds-one-entry", "One fingerprint announced from 256 source addresses into an empty list holds one entry, at the address of the newest datagram", setup(localSubnet=WIDE_SUBNET))
    identity, _ = announce_payload("spoofed", 0)
    for number in range(SPOOF_ADDRESS_COUNT):
        _, payload = announce_payload("spoofed", 0, tcpPort=40000 + number)
        one_entry.datagram("spoofed 0", "announce", payload, wide_address(number))
    one_entry.expect(livePeerList={"count": 1, "entries": [{"deviceFingerprint": identity["deviceFingerprint"], "tcpPort": 40000 + SPOOF_ADDRESS_COUNT - 1, "sourceAddress": wide_address(SPOOF_ADDRESS_COUNT - 1)}]})
    full_list = Scenario("discovery-a-trusted-fingerprint-from-256-addresses-evicts-exactly-one-unknown-peer", "One trusted fingerprint sent in turn from 256 addresses to a full list of 256 unknown entries, one per address, replaces exactly one unknown entry, the one whose last datagram is oldest: the list still holds 256 entries and the trusted device sits at the address of its newest datagram", setup(localSubnet=WIDE_SUBNET, trustStore=[trusted_entry("trusted")], peers=[peer_identity("trusted")]), test_clock=True)
    listed = []
    for number in range(LIST_LIMIT):
        identity, payload = announce_payload("listed", number)
        full_list.datagram(f"listed {number}", "announce", payload, wide_address(number))
        full_list.local("advanceTestClock", milliseconds=1)
        listed.append(identity["deviceFingerprint"])
    for number in range(SPOOF_ADDRESS_COUNT):
        trusted_announcement(full_list, "trusted", wide_address(number))
    full_list.expect(livePeerList={"count": LIST_LIMIT, "contains": [peer_fingerprint("trusted"), *listed[1:]], "notContains": [listed[0]], "entries": [{"deviceFingerprint": peer_fingerprint("trusted"), "sourceAddress": wide_address(SPOOF_ADDRESS_COUNT - 1)}]})
    bounded = Scenario("discovery-a-spoofed-trusted-fingerprint-evicts-one-unknown-peer-per-address", "A trusted fingerprint announced from each of the 64 full addresses of a full list evicts one unknown peer per address and holds one entry: 192 unknown peers and the trusted one remain", setup(trustStore=[trusted_entry("trusted")], peers=[peer_identity("trusted")]), test_clock=True)
    filled_list(bounded, advance_milliseconds=1)
    for number in range(FULL_ADDRESS_COUNT):
        trusted_announcement(bounded, "trusted", address(FIRST_PEER_ADDRESS + number))
    bounded.expect(livePeerList={"count": LIST_LIMIT - FULL_ADDRESS_COUNT + 1, "contains": [peer_fingerprint("trusted")], "entries": [{"deviceFingerprint": peer_fingerprint("trusted"), "sourceAddress": address(FIRST_PEER_ADDRESS + FULL_ADDRESS_COUNT - 1)}]})
    return [one_entry, full_list, bounded]


def tie_cases():
    address_tie = Scenario("discovery-tie-at-an-address-evicts-the-lowest-fingerprint", "With 4 unknown entries whose last datagrams are at one instant, a trusted peer at that address evicts the lowest fingerprint in byte order", setup(trustStore=[trusted_entry("trusted")], peers=[peer_identity("trusted")]), test_clock=True)
    residents = full_address_with(address_tie, "resident", address(FIRST_PEER_ADDRESS), advance_milliseconds=0)
    trusted_announcement(address_tie, "trusted", address(FIRST_PEER_ADDRESS))
    lowest = min(residents)
    address_tie.expect(livePeerList={"count": FINGERPRINTS_PER_ADDRESS, "contains": [peer_fingerprint("trusted"), *[value for value in residents if value != lowest]], "notContains": [lowest]})
    move_tie = Scenario("discovery-tie-in-a-move-into-a-full-address-evicts-the-lowest-fingerprint", "A trusted move into a full address whose entries share one instant evicts the lowest fingerprint in byte order", setup(trustStore=[trusted_entry("trusted")], peers=[peer_identity("trusted")]), test_clock=True)
    trusted_announcement(move_tie, "trusted", address(FIRST_PEER_ADDRESS))
    move_residents = full_address_with(move_tie, "resident", address(FIRST_PEER_ADDRESS + 1), advance_milliseconds=0)
    trusted_announcement(move_tie, "trusted", address(FIRST_PEER_ADDRESS + 1))
    move_lowest = min(move_residents)
    move_tie.expect(livePeerList={"count": FINGERPRINTS_PER_ADDRESS, "contains": [peer_fingerprint("trusted")], "notContains": [move_lowest]})
    return [address_tie, move_tie]


def goodbye_cases():
    other = Scenario("discovery-goodbye-from-another-address-removes-the-entry", "A goodbye removes the entry of its fingerprint from whatever address it comes; a goodbye of an unlisted fingerprint changes nothing", setup())
    identity, payload = announce_payload("leaving", 0)
    _, bystander = announce_payload("staying", 0)
    other.datagram("leaving 0", "announce", payload, address(FIRST_PEER_ADDRESS))
    other.datagram("staying 0", "announce", bystander, address(FIRST_PEER_ADDRESS + 1))
    _, unlisted = announce_payload("unlisted", 0)
    other.datagram("unlisted 0", "goodbye", unlisted, address(FIRST_PEER_ADDRESS))
    other.expect(livePeerList={"count": 2})
    other.datagram("leaving 0", "goodbye", payload, address(FIRST_PEER_ADDRESS + 2))
    other.expect(livePeerList={"count": 1, "notContains": [identity["deviceFingerprint"]]})
    outside = Scenario("discovery-goodbye-from-outside-the-subnet-is-dropped", "A goodbye from a source outside the local subnet is dropped by rule 7 and removes nothing", setup())
    outside.datagram("leaving 0", "announce", payload, address(FIRST_PEER_ADDRESS))
    outside.datagram("leaving 0", "goodbye", payload, "10.9.8.7")
    outside.expect(livePeerList={"count": 1, "contains": [identity["deviceFingerprint"]]})
    return [other, outside]


def staleness_cases():
    moved = Scenario("discovery-staleness-counts-from-the-datagram-of-the-move", "A move refreshes the entry: it is still listed after the time that would have made its first datagram stale, and stale when the time since the move passes the limit", setup(), test_clock=True)
    identity, payload = announce_payload("mover", 0)
    moved.datagram("mover 0", "announce", payload, address(FIRST_PEER_ADDRESS))
    moved.local("advanceTestClock", milliseconds=OUTSIDE_STALENESS_MILLISECONDS - INSIDE_STALENESS_MILLISECONDS)
    moved.datagram("mover 0", "announce", payload, address(FIRST_PEER_ADDRESS + 1))
    moved.local("advanceTestClock", milliseconds=INSIDE_STALENESS_MILLISECONDS)
    moved.expect(livePeerList={"count": 1, "contains": [identity["deviceFingerprint"]]})
    moved.local("advanceTestClock", milliseconds=OUTSIDE_STALENESS_MILLISECONDS)
    moved.expect(livePeerList={"count": 0})
    per_entry = Scenario("discovery-staleness-counts-per-entry", "Staleness counts per entry: one peer is removed while another at the same address stays", setup(), test_clock=True)
    first_identity, first_payload = announce_payload("first", 0)
    second_identity, second_payload = announce_payload("second", 0)
    per_entry.datagram("first 0", "announce", first_payload, address(FIRST_PEER_ADDRESS))
    per_entry.datagram("second 0", "announce", second_payload, address(FIRST_PEER_ADDRESS))
    per_entry.local("advanceTestClock", milliseconds=OUTSIDE_STALENESS_MILLISECONDS - INSIDE_STALENESS_MILLISECONDS)
    per_entry.datagram("second 0", "announce", second_payload, address(FIRST_PEER_ADDRESS))
    per_entry.local("advanceTestClock", milliseconds=INSIDE_STALENESS_MILLISECONDS)
    per_entry.expect(livePeerList={"count": 1, "contains": [second_identity["deviceFingerprint"]], "notContains": [first_identity["deviceFingerprint"]]})
    return [moved, per_entry]


def discovery_move_scenarios():
    return [*both_caps_cases(), *move_cases(), *spoof_cases(), *tie_cases(), *goodbye_cases(), *staleness_cases()]
