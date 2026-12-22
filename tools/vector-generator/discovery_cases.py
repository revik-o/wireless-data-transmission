from json_text import compact_text, padded_to_bytes
from message_bases import FINGERPRINT, MISSING, apply_changes


def discovery_base(**changes):
    base = {
        "deviceFingerprint": FINGERPRINT,
        "deviceName": "Vector Laptop",
        "deviceKind": "laptop",
        "platform": "linux",
        "operatingSystemVersion": "Debian 13",
        "applicationVersion": "2.0.0",
        "tcpPort": 47002,
        "visibility": "everyone",
        "networkMedium": "wifi",
        "capabilities": ["transfer", "clipboard"],
        "announcementSequence": 7,
    }
    return apply_changes(base, changes)


def discovery_cases():
    trusted_only_without_name = {"visibility": "trustedOnly", "deviceName": MISSING}
    many = [f"capability{position}" for position in range(33)]
    return [
        ("everyone with name", discovery_base(), "valid"),
        ("trustedOnly without name", discovery_base(**trusted_only_without_name), "valid"),
        ("unknown capability, dropped", discovery_base(capabilities=["transfer", "holograms"]), "valid"),
        ("repeated capability, dropped", discovery_base(capabilities=["clipboard", "transfer", "clipboard"]), "valid"),
        ("name of 64 code points", discovery_base(deviceName="\u00c4" * 64), "valid"),
        ("wifiBand 5GHz", discovery_base(wifiBand="5GHz"), "valid"),
        ("unknown member, ignored", discovery_base(futureField=[1, 2]), "valid"),
        ("announcementSequence 4294967295", discovery_base(announcementSequence=4294967295), "valid"),
        ("a payload of exactly 1,200 bytes", padded_to_bytes(discovery_base(), 1200), "valid"),
        ("fingerprint of 64 lowercase hex characters", discovery_base(deviceFingerprint="0" * 64), "valid"),
        ("trustedOnly with name", discovery_base(visibility="trustedOnly"), "dropped"),
        ("everyone without name", discovery_base(deviceName=MISSING), "dropped"),
        ("name of 65 code points", discovery_base(deviceName="\u00c4" * 65), "dropped"),
        ("tcpPort 0", discovery_base(tcpPort=0), "dropped"),
        ("tcpPort 65,536", discovery_base(tcpPort=65536), "dropped"),
        ("33 capabilities", discovery_base(capabilities=many), "dropped"),
        ("capability Transfer", discovery_base(capabilities=["Transfer"]), "dropped"),
        ("uppercase fingerprint", discovery_base(deviceFingerprint=FINGERPRINT.upper()), "dropped"),
        ("fingerprint of 63 characters", discovery_base(deviceFingerprint=FINGERPRINT[:63]), "dropped"),
        ("wifiBand 3GHz", discovery_base(wifiBand="3GHz"), "dropped"),
        ("announcementSequence 4294967296", discovery_base(announcementSequence=4294967296), "dropped"),
        ("a payload of 1,201 bytes", padded_to_bytes(discovery_base(), 1201), "dropped"),
        ("a payload of 1 byte", "{", "dropped"),
        ("a payload that is a JSON array", "[]", "dropped"),
        ("a repeated member name", '{"deviceFingerprint":"a","deviceFingerprint":"b"}', "dropped"),
    ]


def datagram_cases():
    def datagram(magic=b"WDTD", version=1, kind=1, payload=None):
        body = payload if payload is not None else compact_text(discovery_base()).encode("utf-8")
        return magic + bytes([version, kind]) + body

    padded_payload = compact_text(padded_to_bytes(discovery_base(), 1201)).encode("utf-8")
    return [
        *[(f"valid datagram of kind {kind}", datagram(kind=kind), "valid") for kind in (1, 2, 3, 4)],
        ("wrong magic", datagram(magic=b"WDTX"), "dropped"),
        ("protocol version 2", datagram(version=2), "dropped"),
        ("protocol version 0", datagram(version=0), "dropped"),
        ("unknown kind 0", datagram(kind=0), "dropped"),
        ("unknown kind 5", datagram(kind=5), "dropped"),
        ("no payload", datagram(payload=b""), "dropped"),
        ("payload of 1 byte", datagram(payload=b"{"), "dropped"),
        ("payload of 1,201 bytes", datagram(payload=padded_payload), "dropped"),
        ("payload that fails its schema", datagram(payload=b"{}"), "dropped"),
        ("a datagram shorter than the header", b"WDTD\x01", "dropped"),
    ]
