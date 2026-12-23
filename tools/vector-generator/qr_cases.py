from message_bases import FINGERPRINT, PAIRING_TOKEN, TOKEN_ENDINGS
from qr_reference import is_local_address, parse_qr_uri
from vector_mismatch import require_same

PARAMETER_ORDER = ("version", "host", "port", "fingerprint", "token", "name")
DEFAULTS = {"version": "1", "host": "192.168.1.20", "port": "47002", "fingerprint": FINGERPRINT, "token": PAIRING_TOKEN, "name": "Vector%20Phone"}
BROADCAST_CONTEXT = {"localSubnet": "192.168.1.0/24"}
TWO_INTERFACES_CONTEXT = {"localSubnet": "192.168.1.0/24", "additionalLocalSubnets": ["10.0.0.0/24"]}
SMALL_SUBNETS_CONTEXT = {"localSubnet": "192.168.1.4/31", "additionalLocalSubnets": ["192.168.1.9/32", "192.168.1.12/30"]}
FORBIDDEN_NAME_CHARACTERS = (
    ("a raw space", " "),
    ("a raw TAB", "\t"),
    ("a raw line feed", "\n"),
    ("a raw NUL", "\u0000"),
    ("a raw DEL", "\u007f"),
    ("a double quote", '"'),
    ("a less-than sign", "<"),
    ("a left square bracket", "["),
    ("a backslash", "\\"),
    ("a caret", "^"),
    ("a backtick", "`"),
    ("a left brace", "{"),
    ("a vertical bar", "|"),
)
INVALID_UTF8_NAMES = (
    ("a lone continuation byte", "%80"),
    ("an overlong NUL", "%C0%80"),
    ("an encoded surrogate", "%ED%A0%80"),
    ("a truncated sequence", "%E2%80"),
    ("a code point above U+10FFFF", "%F4%90%80%80"),
)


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


def query_syntax_cases():
    invalid = "invalidCode"
    cases = [
        qr_case("a part without =", uri_from(extra=("flag",)), invalid),
        qr_case("an empty part after a trailing ampersand", uri_from(extra=("",)), invalid),
        qr_case("version 2 with a part without =, the query is checked first", uri_from(version="2", extra=("flag",)), invalid),
        qr_case("version 2 with a bad percent sign in an unknown parameter, the query is checked first", uri_from(version="2", extra=("x=%G1",)), invalid),
        qr_case("version 2 with a raw space in another parameter, the query is checked first", uri_from(version="2", name="a b"), invalid),
        qr_case("an encoded host name is an unknown parameter, host is missing", uri_from(host=None, extra=("%68ost=192.168.1.20",)), invalid),
        qr_case("an encoded host name is an unknown parameter, ignored", uri_from(extra=("%68ost=8.8.8.8",)), "valid"),
        qr_case("an encoded name name is an unknown parameter, name is missing", uri_from(name=None, extra=("%6Eame=Vector",)), invalid),
        qr_case("an encoded version name is an unknown parameter, version is missing", uri_from(version=None, extra=("%76ersion=1",)), invalid),
        qr_case("a plus sign in name is a plus sign", uri_from(name="a+b"), "valid"),
        qr_case("an equals sign inside the value of name", uri_from(name="a=b"), "valid"),
        qr_case("an empty parameter name, ignored", uri_from(extra=("=1",)), "valid"),
        qr_case("every other character that RFC 3986 allows in an unknown parameter", uri_from(extra=("x=a:b@c/d?e!$'()*,;~-._",)), "valid"),
        qr_case("lowercase hexadecimal digits in a percent-encoding", uri_from(name="Caf%c3%a9"), "valid"),
        qr_case("a percent sign with one hexadecimal digit before an ampersand", uri_from(order=("name", "version", "host", "port", "fingerprint", "token"), name="Vector%4"), invalid),
        qr_case("a bad percent sign in an unknown parameter", uri_from(extra=("x=%G1",)), invalid),
        qr_case("a bad percent sign in a parameter name", uri_from(extra=("%G1=x",)), invalid),
        qr_case("a raw space in an unknown parameter", uri_from(extra=("x=a b",)), invalid),
        qr_case("a name of one NUL", uri_from(name="%00"), "valid"),
        qr_case("a name with NUL, line feed and U+202E", uri_from(name="Vector%00%0A%E2%80%AE"), "valid"),
        qr_case("a name of 64 code points that include NUL and U+202E", uri_from(name="%00%E2%80%AE" + "n" * 62), "valid"),
        qr_case("a name of 65 code points that include NUL and U+202E", uri_from(name="%00%E2%80%AE" + "n" * 63), invalid),
    ]
    cases += [qr_case(f"{label} in name", uri_from(name="Vector" + character), invalid) for label, character in FORBIDDEN_NAME_CHARACTERS]
    cases += [qr_case(f"name that decodes to invalid UTF-8: {label}", uri_from(name="Vector" + encoded), invalid) for label, encoded in INVALID_UTF8_NAMES]
    return cases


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
        qr_case("the scheme in uppercase, WDT://pair", uri_from(scheme_and_path="WDT://pair"), invalid),
        qr_case("the host in uppercase, wdt://PAIR", uri_from(scheme_and_path="wdt://PAIR"), invalid),
        qr_case("a raw non-ASCII character", uri_from(name="Caf\u00e9"), invalid),
        qr_case("a host with a leading zero", uri_from(host="192.168.01.5"), invalid),
        qr_case("a host that is not dotted decimal", uri_from(host="printer.local"), invalid),
        qr_case("a host octet above 255", uri_from(host="192.168.1.256"), invalid),
        qr_case("a host that is not local", uri_from(host="8.8.8.8"), "addressNotLocal"),
        qr_case("a host that is the broadcast address of the local subnet", uri_from(host="192.168.1.255"), "addressNotLocal", BROADCAST_CONTEXT),
        qr_case("a host that is the network address of the local subnet", uri_from(host="192.168.1.0"), "addressNotLocal", BROADCAST_CONTEXT),
        qr_case("a host that is the broadcast address of a second local subnet", uri_from(host="10.0.0.255"), "addressNotLocal", TWO_INTERFACES_CONTEXT),
        qr_case("a host that is the network address of a second local subnet", uri_from(host="10.0.0.0"), "addressNotLocal", TWO_INTERFACES_CONTEXT),
        qr_case("a host that is an ordinary address of a second local subnet", uri_from(host="10.0.0.254"), "valid", TWO_INTERFACES_CONTEXT),
        qr_case("a host outside every local subnet that looks like a network address", uri_from(host="192.168.5.0"), "valid", BROADCAST_CONTEXT),
        qr_case("the first address of a /31 subnet", uri_from(host="192.168.1.4"), "valid", SMALL_SUBNETS_CONTEXT),
        qr_case("the second address of a /31 subnet", uri_from(host="192.168.1.5"), "valid", SMALL_SUBNETS_CONTEXT),
        qr_case("the address of a /32 subnet", uri_from(host="192.168.1.9"), "valid", SMALL_SUBNETS_CONTEXT),
        qr_case("the network address of a /30 subnet", uri_from(host="192.168.1.12"), "addressNotLocal", SMALL_SUBNETS_CONTEXT),
        qr_case("the broadcast address of a /30 subnet", uri_from(host="192.168.1.15"), "addressNotLocal", SMALL_SUBNETS_CONTEXT),
        *query_syntax_cases(),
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
        ("the network address of the local subnet", "192.168.1.0", BROADCAST_CONTEXT, "addressNotLocal"),
        ("the network address of a 192.168.0.0/16 subnet", "192.168.0.0", {"localSubnet": "192.168.0.0/16"}, "addressNotLocal"),
        ("the broadcast address of a 192.168.0.0/16 subnet", "192.168.255.255", {"localSubnet": "192.168.0.0/16"}, "addressNotLocal"),
        ("the network address of a 10.0.0.0/8 subnet", "10.0.0.0", {"localSubnet": "10.0.0.0/8"}, "addressNotLocal"),
        ("the broadcast address of a 10.0.0.0/8 subnet", "10.255.255.255", {"localSubnet": "10.0.0.0/8"}, "addressNotLocal"),
        ("the network address of a link-local subnet", "169.254.0.0", {"localSubnet": "169.254.0.0/16"}, "addressNotLocal"),
        ("the broadcast address of a link-local subnet", "169.254.255.255", {"localSubnet": "169.254.0.0/16"}, "addressNotLocal"),
        ("the network address of a /30 subnet", "192.168.1.4", {"localSubnet": "192.168.1.4/30"}, "addressNotLocal"),
        ("the first host of a /30 subnet", "192.168.1.5", {"localSubnet": "192.168.1.4/30"}, "valid"),
        ("the second host of a /30 subnet", "192.168.1.6", {"localSubnet": "192.168.1.4/30"}, "valid"),
        ("the broadcast address of a /30 subnet", "192.168.1.7", {"localSubnet": "192.168.1.4/30"}, "addressNotLocal"),
        ("the first address of a /31 subnet", "192.168.1.4", {"localSubnet": "192.168.1.4/31"}, "valid"),
        ("the second address of a /31 subnet", "192.168.1.5", {"localSubnet": "192.168.1.4/31"}, "valid"),
        ("the address of a /32 subnet", "192.168.1.4", {"localSubnet": "192.168.1.4/32"}, "valid"),
        ("an address outside every local subnet that looks like a network address", "192.168.5.0", BROADCAST_CONTEXT, "valid"),
        ("an address outside every local subnet that looks like a broadcast address", "192.168.5.255", BROADCAST_CONTEXT, "valid"),
        ("the network address of a second local subnet", "10.0.0.0", TWO_INTERFACES_CONTEXT, "addressNotLocal"),
        ("the broadcast address of a second local subnet", "10.0.0.255", TWO_INTERFACES_CONTEXT, "addressNotLocal"),
        ("the broadcast address of the first of two local subnets", "192.168.1.255", TWO_INTERFACES_CONTEXT, "addressNotLocal"),
        ("an ordinary address of a second local subnet", "10.0.0.1", TWO_INTERFACES_CONTEXT, "valid"),
        ("an address that is a broadcast address only outside the second subnet", "10.0.1.255", TWO_INTERFACES_CONTEXT, "valid"),
        ("a /24 broadcast address is refused although a wider local subnet holds it as a host", "192.168.1.255", {"localSubnet": "192.168.0.0/16", "additionalLocalSubnets": ["192.168.1.0/24"]}, "addressNotLocal"),
        ("a /24 broadcast address is refused although a /31 local subnet holds it as a host", "192.168.1.255", {"localSubnet": "192.168.1.254/31", "additionalLocalSubnets": ["192.168.1.0/24"]}, "addressNotLocal"),
        ("the address of a /32 subnet among several local subnets", "192.168.1.9", SMALL_SUBNETS_CONTEXT, "valid"),
        ("the network address of a third small subnet", "192.168.1.12", SMALL_SUBNETS_CONTEXT, "addressNotLocal"),
        ("the broadcast address of a third small subnet", "192.168.1.15", SMALL_SUBNETS_CONTEXT, "addressNotLocal"),
    ]
    return cases


def code_documents():
    cases = []
    for name, uri, declared, context in code_cases():
        expected, decoded = parse_qr_uri(uri, context)
        require_same(f"qr codes: {name}", declared, expected)
        cases.append({"name": name, "uri": uri, "expected": expected, **({"decoded": decoded} if decoded else {}), **({"context": context} if context else {})})
    return {"vectorSet": "qrCodes", "cases": cases}


def address_document():
    cases = []
    for name, address, context, expected in address_cases():
        require_same(f"qr addresses: {name}", expected, "valid" if is_local_address(address, context) else "addressNotLocal")
        cases.append({"name": name, "address": address, "context": context, "expected": expected})
    return {"vectorSet": "qrAddresses", "cases": cases}
