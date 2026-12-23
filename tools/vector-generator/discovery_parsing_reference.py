import ipaddress

from control_message_classifier import VALID, classify_discovery_payload, parse_body
from scenario_builder import DATAGRAM_KINDS, DISCOVERY_MAGIC

PARSED_PER_ADDRESS_LIMIT = 16
PARSED_TOTAL_LIMIT = 512
WINDOW_MILLISECONDS = 1000
HEADER_BYTES = 6
MINIMUM_DATAGRAM_BYTES = HEADER_BYTES + 2
MAXIMUM_DATAGRAM_BYTES = HEADER_BYTES + 1200
FINGERPRINTS_PER_ADDRESS = 4
LIVE_LIST_LIMIT = 256
PROTOCOL_VERSION = 1

PARSED = "parsed"
FAILED_PAYLOAD = "failedPayload"
OWN_FINGERPRINT = "ownFingerprint"
OVER_LIMIT = "overLimit"
BAD_HEADER = "badHeader"
OUTSIDE_SUBNET = "outsideSubnet"


class ParsingReference:
    def __init__(self, library, local_subnet, own_fingerprint=None):
        self.library = library
        self.own_fingerprint = own_fingerprint
        self.subnet = ipaddress.ip_network(local_subnet)
        self.now = 0
        self.parsed = []
        self.entries = {}

    def advance(self, milliseconds):
        self.now += milliseconds

    def header_is_valid(self, datagram):
        if not MINIMUM_DATAGRAM_BYTES <= len(datagram) <= MAXIMUM_DATAGRAM_BYTES:
            return False
        return datagram[:4] == DISCOVERY_MAGIC and datagram[4] == PROTOCOL_VERSION and datagram[5] in DATAGRAM_KINDS.values()

    def over_a_limit(self, source_address):
        self.parsed = [(time, address) for time, address in self.parsed if self.now - time < WINDOW_MILLISECONDS]
        from_the_address = sum(1 for _, address in self.parsed if address == source_address)
        return from_the_address >= PARSED_PER_ADDRESS_LIMIT or len(self.parsed) >= PARSED_TOTAL_LIMIT

    def receive(self, datagram, source_address):
        if ipaddress.ip_address(source_address) not in self.subnet:
            return OUTSIDE_SUBNET
        if not self.header_is_valid(datagram):
            return BAD_HEADER
        if self.over_a_limit(source_address):
            return OVER_LIMIT
        self.parsed.append((self.now, source_address))
        return self.handle(datagram[5], datagram[HEADER_BYTES:], source_address)

    def handle(self, kind, payload, source_address):
        if classify_discovery_payload(self.library, payload) != VALID:
            return FAILED_PAYLOAD
        members = parse_body(payload).value
        fingerprint = members["deviceFingerprint"]
        if fingerprint == self.own_fingerprint:
            return OWN_FINGERPRINT
        if kind == DATAGRAM_KINDS["goodbye"]:
            self.entries.pop(fingerprint, None)
            return PARSED
        self.entries[fingerprint] = (source_address, members["tcpPort"])
        self.require_room(source_address)
        return PARSED

    def require_room(self, source_address):
        at_the_address = sum(1 for address, _ in self.entries.values() if address == source_address)
        if at_the_address > FINGERPRINTS_PER_ADDRESS or len(self.entries) > LIVE_LIST_LIMIT:
            raise ValueError("the parsing limit cases stay inside the limits of the live list")
