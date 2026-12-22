from message_bases import FINGERPRINT, PAIRING_TOKEN, TOKEN_ENDINGS
from qr_reference import is_local_address, parse_qr_uri
from vector_mismatch import require_same

PARAMETER_ORDER = ("version", "host", "port", "fingerprint", "token", "name")
DEFAULTS = {"version": "1", "host": "192.168.1.20", "port": "47002", "fingerprint": FINGERPRINT, "token": PAIRING_TOKEN, "name": "Vector%20Phone"}
BROADCAST_CONTEXT = {"localSubnet": "192.168.1.0/24"}


def uri_from(order=PARAMETER_ORDER, extra=(), scheme_and_path="wdt://pair", fragment="", **changes):
    values = {**DEFAULTS, **changes}
    query = "&".join([f"{name}={values[name]}" for name in order if values.get(name) is not None] + list(extra))
    return f"{scheme_and_path}?{query}{fragment}"


def padded_uri(total_bytes):
    short = uri_from(extra=("x=",))
    return uri_from(extra=("x=" + "a" * (total_bytes - len(short)),))


def percent_encoded(text):
    return "".join(f"%{byte:02X}" for byte in text.encode("utf-8"))


def qr_case(name, uri, expected, context=None):
    return name, uri, expected, context


def code_cases():
    invalid = "invalidCode"
    cases = [
        qr_case("a valid code", uri_from(), "valid"),
        qr_case("parameters in another order", uri_from(order=tuple(reversed(PARAMETER_ORDER))), "valid"),
        qr_case("an unknown parameter, ignored", uri_from(extra=("future=1",)), "valid"),
        qr_case("port 1", uri_from(port="1"), "valid"),
        qr_case("port 65535", uri_from(port="65535"), "valid"),
        qr_case("name of 64 code points", uri_from(name=percent_encoded("\u00e9" * 16) + "n" * 48), "valid"),
        qr_case("name with a non-ASCII character", uri_from(name="Caf%C3%A9"), "valid"),
        qr_case("a URI of exactly 512 bytes", padded_uri(512), "valid"),
        *[qr_case(f"token ending in {ending}", uri_from(token=PAIRING_TOKEN[:25] + ending), "valid") for ending in TOKEN_ENDINGS],
        *[qr_case(f"token ending in {ending}, a padding bit set", uri_from(token=PAIRING_TOKEN[:25] + ending), invalid) for ending in "BHZ7"],
        qr_case("version 2, made by a newer version", uri_from(version="2"), "newerVersion"),
        qr_case("version 2 with token missing, other parameters are not checked", uri_from(version="2", token=None), "newerVersion"),
        qr_case("version 2 with port 0, other parameters are not checked", uri_from(version="2", port="0"), "newerVersion"),
        qr_case("version 0", uri_from(version="0"), invalid),
        qr_case("version 01", uri_from(version="01"), invalid),
        qr_case("an empty version", uri_from(version=""), invalid),
        qr_case("a URI of 513 bytes", padded_uri(513), invalid),
        qr_case("port 0", uri_from(port="0"), invalid),
        qr_case("port 65,536", uri_from(port="65536"), invalid),
        qr_case("port 0443", uri_from(port="0443"), invalid),
        qr_case("uppercase fingerprint", uri_from(fingerprint=FINGERPRINT.upper()), invalid),
        qr_case("fingerprint of 63 characters", uri_from(fingerprint=FINGERPRINT[:63]), invalid),
        qr_case("lowercase token", uri_from(token=PAIRING_TOKEN.lower()), invalid),
        qr_case("token of 25 characters", uri_from(token=PAIRING_TOKEN[:25]), invalid),
        qr_case("token with 1", uri_from(token="1" + PAIRING_TOKEN[1:]), invalid),
        qr_case("name of 65 code points", uri_from(name=percent_encoded("\u00e9" * 16) + "n" * 49), invalid),
        qr_case("empty name", uri_from(name=""), invalid),
        qr_case("name with bad percent-encoding %G1", uri_from(name="Vector%G1"), invalid),
        qr_case("name with a lone percent sign", uri_from(name="Vector%"), invalid),
        qr_case("name that decodes to invalid UTF-8", uri_from(name="Vector%FF"), invalid),
        qr_case("a path", uri_from(scheme_and_path="wdt://pair/x"), invalid),
        qr_case("a fragment", uri_from(fragment="#section"), invalid),
        qr_case("another scheme", uri_from(scheme_and_path="http://pair"), invalid),
        qr_case("another host", uri_from(scheme_and_path="wdt://other"), invalid),
        qr_case("a raw non-ASCII character", uri_from(name="Caf\u00e9"), invalid),
        qr_case("a host with a leading zero", uri_from(host="192.168.01.5"), invalid),
        qr_case("a host that is not dotted decimal", uri_from(host="printer.local"), invalid),
        qr_case("a host octet above 255", uri_from(host="192.168.1.256"), invalid),
        qr_case("a host that is not local", uri_from(host="8.8.8.8"), "addressNotLocal"),
        qr_case("a host that is the broadcast address of the local subnet", uri_from(host="192.168.1.255"), "addressNotLocal", BROADCAST_CONTEXT),
    ]
    for parameter in PARAMETER_ORDER:
        cases.append(qr_case(f"missing {parameter}", uri_from(**{parameter: None}), invalid))
        cases.append(qr_case(f"repeated {parameter}", uri_from(extra=(f"{parameter}={DEFAULTS[parameter]}",)), invalid))
    return cases


def address_cases():
    valid = ("10.0.0.1", "172.16.0.1", "172.31.255.254", "192.168.1.10", "169.254.3.4", "10.255.255.254")
    invalid = ("172.32.0.1", "172.15.255.255", "8.8.8.8", "127.0.0.1", "0.0.0.0", "224.0.0.251", "255.255.255.255", "100.64.0.1", "169.253.0.1", "192.169.0.1")
    cases = [(f"{address} is local", address, BROADCAST_CONTEXT, "valid") for address in valid]
    cases += [(f"{address} is not local", address, BROADCAST_CONTEXT, "addressNotLocal") for address in invalid]
    cases += [
        ("the broadcast address of the local subnet", "192.168.1.255", BROADCAST_CONTEXT, "addressNotLocal"),
        ("an ordinary host next to the broadcast address", "192.168.1.254", BROADCAST_CONTEXT, "valid"),
        ("a broadcast value of another subnet size is an ordinary host", "192.168.1.255", {"localSubnet": "192.168.0.0/16"}, "valid"),
        ("the broadcast address of a 10.0.0.0/16 subnet", "10.0.255.255", {"localSubnet": "10.0.0.0/16"}, "addressNotLocal"),
    ]
    return cases


def code_documents():
    cases = []
    for name, uri, declared, context in code_cases():
        expected, decoded = parse_qr_uri(uri, (context or BROADCAST_CONTEXT)["localSubnet"])
        require_same(f"qr codes: {name}", declared, expected)
        cases.append({"name": name, "uri": uri, "expected": expected, **({"decoded": decoded} if decoded else {}), **({"context": context} if context else {})})
    return {"vectorSet": "qrCodes", "cases": cases}


def address_document():
    cases = []
    for name, address, context, expected in address_cases():
        require_same(f"qr addresses: {name}", expected, "valid" if is_local_address(address, context["localSubnet"]) else "addressNotLocal")
        cases.append({"name": name, "address": address, "context": context, "expected": expected})
    return {"vectorSet": "qrAddresses", "cases": cases}
