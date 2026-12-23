from discovery_cases import discovery_base
from discovery_parsing_reference import PARSED, PARSED_PER_ADDRESS_LIMIT, PARSED_TOTAL_LIMIT, ParsingReference
from json_text import compact_text, padded_to_bytes
from scenario_builder import DATAGRAM_KINDS, Scenario, datagram_bytes, peer_fingerprint, peer_identity
from scenario_discovery_cases import FIRST_PEER_ADDRESS, LOCAL_SUBNET, address, setup
from vector_mismatch import require_same

OUTSIDE_ADDRESS = "10.9.8.7"
OVERSIZE_PAYLOAD_BYTES = 1201
FLOOD_ADDRESSES = PARSED_TOTAL_LIMIT // PARSED_PER_ADDRESS_LIMIT - 1
FIRST_PORT = 40000
DEVICE_UNDER_TEST = "device under test"
IDENTITY_MEMBERS = ("staticPrivateKeyHex", "staticPublicKeyHex", "deviceFingerprint")


class ParsingScript:
    def __init__(self, library, identifier, title, **setup_changes):
        self.scenario = Scenario(identifier, title, setup(**setup_changes), test_clock=True)
        own_fingerprint = setup_changes.get("identity", {}).get("deviceFingerprint")
        self.reference = ParsingReference(library, LOCAL_SUBNET, own_fingerprint)
        self.last_outcome = None

    def raw(self, label, datagram, source_address):
        self.scenario.peer(label, "sendDatagram", datagramHex=datagram.hex(), sourceAddress=source_address)
        self.last_outcome = self.reference.receive(datagram, source_address)

    def send(self, label, source_address, kind="announce", **changes):
        payload = discovery_base(deviceFingerprint=peer_fingerprint(label), deviceName=label, **changes)
        self.raw(label, datagram_bytes(kind, compact_text(payload).encode("utf-8")), source_address)

    def fill(self, label, source_address, count):
        for _ in range(count):
            self.send(label, source_address)

    def advance(self, milliseconds):
        self.scenario.local("advanceTestClock", milliseconds=milliseconds)
        self.reference.advance(milliseconds)

    def expect_list(self, listed, unlisted=(), ports=None):
        label = self.scenario.identifier
        entries = self.reference.entries
        require_same(f"{label}: listed", sorted(peer_fingerprint(name) for name in listed), sorted(entries))
        require_same(f"{label}: unlisted", [], [name for name in unlisted if peer_fingerprint(name) in entries])
        expectation = {"count": len(listed), "contains": [peer_fingerprint(name) for name in listed]}
        if unlisted:
            expectation["notContains"] = [peer_fingerprint(name) for name in unlisted]
        if ports:
            for name, port in ports.items():
                require_same(f"{label}: port of {name}", port, entries[peer_fingerprint(name)][1])
            expectation["entries"] = [{"deviceFingerprint": peer_fingerprint(name), "tcpPort": port} for name, port in ports.items()]
        self.scenario.expect(livePeerList=expectation)

    def expect_no_reply(self, label):
        require_same(f"{self.scenario.identifier}: the query of {label} is parsed", False, self.last_outcome == PARSED)
        self.scenario.expect(label, noDatagram=True)


def per_address_case(library):
    script = ParsingScript(library, "discovery-parsing-limit-16-datagrams-per-address", "The 17th datagram of one source address within one second is not parsed: its goodbye removes nothing, a new peer is not listed and a query gets no reply, while another address is still parsed")
    flooding = address(FIRST_PEER_ADDRESS)
    for number in range(PARSED_PER_ADDRESS_LIMIT):
        script.send("flooding", flooding, tcpPort=FIRST_PORT + number)
    last_port = FIRST_PORT + PARSED_PER_ADDRESS_LIMIT - 1
    script.send("flooding", flooding, kind="goodbye")
    script.send("refused", flooding)
    script.send("flooding", flooding, kind="query")
    script.expect_no_reply("flooding")
    script.expect_list(["flooding"], ["refused"], {"flooding": last_port})
    script.send("neighbour", address(FIRST_PEER_ADDRESS + 1))
    script.expect_list(["flooding", "neighbour"], ["refused"])
    return script.scenario


def window_case(library):
    script = ParsingScript(library, "discovery-parsing-limit-counts-in-any-one-second", "The limit counts the datagrams of the last 1,000 ms: at 999 ms after the first of 16 the next one is not parsed, at 1,000 ms one is parsed again, and the one after it is not")
    source = address(FIRST_PEER_ADDRESS)
    script.send("flooding", source)
    script.advance(500)
    script.fill("flooding", source, PARSED_PER_ADDRESS_LIMIT - 1)
    script.advance(499)
    script.send("early", source)
    script.expect_list(["flooding"], ["early"])
    script.advance(1)
    script.send("late", source)
    script.send("after", source)
    script.expect_list(["flooding", "late"], ["early", "after"])
    return script.scenario


def dropped_datagrams_case(library):
    script = ParsingScript(library, "discovery-parsing-limit-dropped-datagrams-do-not-count", "Datagrams over the limit do not count, so a flood does not extend its own block: 1,000 ms after the parsed ones a datagram is parsed although 16 more arrived 500 ms before")
    source = address(FIRST_PEER_ADDRESS)
    script.fill("flooding", source, PARSED_PER_ADDRESS_LIMIT)
    script.advance(500)
    script.fill("flooding", source, PARSED_PER_ADDRESS_LIMIT)
    script.advance(500)
    script.send("fresh", source)
    script.expect_list(["flooding", "fresh"])
    return script.scenario


def flood(script, addresses):
    names = []
    for number in range(addresses):
        names.append(f"flood {number}")
        script.fill(names[-1], address(FIRST_PEER_ADDRESS + number), PARSED_PER_ADDRESS_LIMIT)
    return names


def total_case(library):
    script = ParsingScript(library, "discovery-parsing-limit-512-datagrams-in-total", "Within one second the 512th datagram of all sources is parsed and the 513th is not, datagrams dropped by the limit of their address not counted; a second later it is parsed")
    names = flood(script, 1)
    script.fill(names[0], address(FIRST_PEER_ADDRESS), PARSED_PER_ADDRESS_LIMIT)
    for number in range(1, FLOOD_ADDRESSES):
        names.append(f"flood {number}")
        script.fill(names[-1], address(FIRST_PEER_ADDRESS + number), PARSED_PER_ADDRESS_LIMIT)
    names.append("almost full")
    script.fill("almost full", address(FIRST_PEER_ADDRESS + FLOOD_ADDRESSES), PARSED_PER_ADDRESS_LIMIT - 1)
    script.send("boundary", address(200))
    script.send("refused", address(201))
    script.send("asking", address(202), kind="query")
    script.expect_no_reply("asking")
    script.expect_list([*names, "boundary"], ["refused", "asking"])
    script.advance(1000)
    script.send("refused", address(201))
    script.expect_list([*names, "boundary", "refused"], ["asking"])
    return script.scenario


def bad_header_datagrams():
    valid = compact_text(discovery_base()).encode("utf-8")
    oversize = compact_text(padded_to_bytes(discovery_base(), OVERSIZE_PAYLOAD_BYTES)).encode("utf-8")
    kind = DATAGRAM_KINDS["announce"]
    return [
        ("wrong magic", b"WDTX" + bytes([1, kind]) + valid),
        ("another version", b"WDTD" + bytes([2, kind]) + valid),
        ("unknown kind", b"WDTD" + bytes([1, 5]) + valid),
        ("too short", datagram_bytes("announce", b"{")),
        ("too long", datagram_bytes("announce", oversize)),
    ]


def bad_header_case(library):
    script = ParsingScript(library, "discovery-parsing-limit-wrong-header-or-size-does-not-count", "A datagram with a wrong magic, another version, an unknown kind or a size outside the limits is dropped before the limit and does not count: after 16 of them from one address a valid datagram from it is parsed")
    names = []
    for number, (label, datagram) in enumerate(bad_header_datagrams()):
        source = address(FIRST_PEER_ADDRESS + number)
        for _ in range(PARSED_PER_ADDRESS_LIMIT):
            script.raw(label, datagram, source)
        names.append(f"valid after {label}")
        script.send(names[-1], source)
    script.expect_list(names)
    return script.scenario


def outside_subnet_case(library):
    script = ParsingScript(library, "discovery-parsing-limit-sources-outside-the-subnet-do-not-count", "A datagram from outside the subnet is dropped before the limit and does not count toward the 512: with 496 parsed datagrams and 16 from outside, one from a local address is still parsed")
    names = flood(script, FLOOD_ADDRESSES)
    script.fill("outsider", OUTSIDE_ADDRESS, PARSED_PER_ADDRESS_LIMIT)
    script.send("inside", address(200))
    script.expect_list([*names, "inside"], ["outsider"])
    return script.scenario


def failed_payload_case(library):
    script = ParsingScript(library, "discovery-parsing-limit-a-payload-that-fails-counts", "A datagram that is parsed counts whatever the parser finds: after 15 valid ones and one that fails its schema, or one that is not JSON, the next one of the address is not parsed")
    names = []
    for number, (label, payload) in enumerate((("fails its schema", b"{}"), ("is not JSON", b"{{"))):
        source = address(FIRST_PEER_ADDRESS + number)
        names.append(f"before one that {label}")
        script.fill(names[-1], source, PARSED_PER_ADDRESS_LIMIT - 1)
        script.raw(names[-1], datagram_bytes("announce", payload), source)
        script.send(f"after one that {label}", source)
    script.expect_list(names, ["after one that fails its schema", "after one that is not JSON"])
    return script.scenario


def own_fingerprint_case(library):
    identity = {member: peer_identity(DEVICE_UNDER_TEST)[member] for member in IDENTITY_MEMBERS}
    script = ParsingScript(library, "discovery-parsing-limit-the-own-fingerprint-counts", "A datagram with the fingerprint of the device itself is parsed and counts before it is dropped: after 15 of another peer and one with the own fingerprint, the next one of the address is not parsed", identity=identity)
    source = address(FIRST_PEER_ADDRESS)
    script.fill("flooding", source, PARSED_PER_ADDRESS_LIMIT - 1)
    script.send(DEVICE_UNDER_TEST, source)
    script.send("refused", source)
    script.expect_list(["flooding"], [DEVICE_UNDER_TEST, "refused"])
    return script.scenario


def discovery_parsing_scenarios(library):
    builders = (per_address_case, window_case, dropped_datagrams_case, total_case, bad_header_case, outside_subnet_case, failed_payload_case, own_fingerprint_case)
    return [builder(library) for builder in builders]
