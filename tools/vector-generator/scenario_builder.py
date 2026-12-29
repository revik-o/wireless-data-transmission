import hashlib
from functools import cache

from json_text import compact_text
from message_bases import TRANSFER_IDENTIFIER
from noise_session import fingerprint, key_from_label
from x25519_reference import public_key

DEFAULT_WITHIN_MILLISECONDS = 1000
DISCOVERY_MAGIC = b"WDTD"
DATAGRAM_KINDS = {"announce": 1, "query": 2, "reply": 3, "goodbye": 4}
cached_public_key = cache(public_key)


def datagram_bytes(kind, body):
    return DISCOVERY_MAGIC + bytes([1, DATAGRAM_KINDS[kind]]) + body


def peer_identity(label):
    private = key_from_label(f"scenario {label}")
    public = cached_public_key(private)
    return {"name": label, "staticPrivateKeyHex": private.hex(), "staticPublicKeyHex": public.hex(), "deviceFingerprint": fingerprint(public)}


def peer_fingerprint(label):
    return peer_identity(label)["deviceFingerprint"]


def numbered_identity(label, number):
    return peer_identity(f"{label} {number}")


class Scenario:
    def __init__(self, identifier, name, setup=None, test_clock=False):
        self.identifier = identifier
        self.name = name
        self.setup = setup or {}
        self.test_clock = test_clock
        self.steps = []
        self.drawn_nonces = 0

    def peer(self, label, action, session=None, **fields):
        self.steps.append({"peer": {"name": label, **({"session": session} if session else {}), "action": action, **fields}})
        return self

    def connect(self, label, purpose, session=None, **fields):
        return self.peer(label, "connect", session, connectionPurpose=purpose, **fields)

    def presence_status(self):
        battery = self.setup.get("battery")
        return {"type": "presenceStatus", "visibility": self.setup.get("visibility", "everyone"), **({"batteryPercent": battery["percent"], "charging": battery["charging"]} if battery else {})}

    def open_presence(self, label, session=None, **fields):
        self.connect(label, "presence", session, **fields)
        return self.expect_message(label, self.presence_status(), session=session)

    def send(self, label, message, session=None):
        return self.peer(label, "send", session, json=compact_text(message))

    def next_nonce(self):
        self.drawn_nonces += 1
        return hashlib.sha256(f"WDT scenario nonce {self.identifier} {self.drawn_nonces}".encode()).digest()

    def send_exchange_value(self, label, message_type, nonce, session=None):
        return self.peer(label, "sendSas", session, message=message_type, nonceHex=nonce.hex())

    def expect_exchange_message(self, label, message_type, session=None):
        return self.expect(label, session=session, sasMessage=message_type)

    def expect_shown_code(self, label, session=None):
        return self.expect(localState={"shownCode": {"peer": label, **({"session": session} if session else {})}})

    def code_exchange_with_the_device_as_responder(self, label, session=None):
        self.expect_exchange_message(label, "sasCommitment", session)
        self.send_exchange_value(label, "sasNonce", self.next_nonce(), session)
        self.expect_exchange_message(label, "sasReveal", session)
        return self.expect_shown_code(label, session)

    def code_exchange_with_the_device_as_initiator(self, label, session=None):
        nonce = self.next_nonce()
        self.send_exchange_value(label, "sasCommitment", nonce, session)
        self.expect_exchange_message(label, "sasNonce", session)
        self.send_exchange_value(label, "sasReveal", nonce, session)
        return self.expect_shown_code(label, session)

    def datagram(self, label, kind, payload, source_address):
        body = compact_text(payload).encode("utf-8")
        return self.peer(label, "sendDatagram", datagramHex=datagram_bytes(kind, body).hex(), sourceAddress=source_address)

    def local(self, action, **fields):
        self.steps.append({"local": {"action": action, **fields}})
        return self

    def expect(self, label=None, within=DEFAULT_WITHIN_MILLISECONDS, session=None, **what):
        self.steps.append({"expect": {**({"peer": label} if label else {}), **({"session": session} if session else {}), "withinMilliseconds": within, **what}})
        return self

    def expect_message(self, label, message, within=DEFAULT_WITHIN_MILLISECONDS, session=None):
        return self.expect(label, within, session, message=message)

    def expect_error(self, label, code, with_identifier=False, within=DEFAULT_WITHIN_MILLISECONDS, session=None):
        return self.expect(label, within, session, error={"code": code, **({"transferIdentifier": TRANSFER_IDENTIFIER} if with_identifier else {})})

    def expect_closed(self, label, by_peer=False, session=None):
        return self.expect(label, session=session, sessionClosed={"byPeer": by_peer})

    def to_document(self):
        return {"name": self.name, "setup": self.setup, "steps": self.steps, **({"testClock": True} if self.test_clock else {})}


def scenario_document(vector_set_name, scenarios):
    return {"vectorSet": "scenarios", "scenarioSet": vector_set_name, "cases": [scenario.to_document() for scenario in scenarios]}
