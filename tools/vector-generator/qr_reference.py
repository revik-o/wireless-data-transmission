import ipaddress
import re

MAXIMUM_URI_BYTES = 512
REQUIRED_PARAMETERS = ("version", "host", "port", "fingerprint", "token", "name")
PREFIX = "wdt://pair?"
DOTTED_QUAD = re.compile(r"(0|[1-9][0-9]{0,2})(\.(0|[1-9][0-9]{0,2})){3}")
PORT = re.compile(r"[1-9][0-9]{0,4}")
VERSION = re.compile(r"[1-9][0-9]*")
FINGERPRINT = re.compile(r"[0-9a-f]{64}")
TOKEN = re.compile(r"[A-Z2-7]{25}[AEIMQUY4]")
PERCENT_TRIPLET = re.compile(r"%([0-9A-Fa-f]{2})")
QUERY = re.compile(r"(?:[A-Za-z0-9\-._~!$&'()*+,;=:@/?]|%[0-9A-Fa-f]{2})*")
LOCAL_NETWORKS = tuple(ipaddress.ip_network(text) for text in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"))


def is_dotted_quad(text):
    return bool(DOTTED_QUAD.fullmatch(text)) and all(int(part) <= 255 for part in text.split("."))


def local_subnets_of(context):
    context = context or {}
    texts = ([context["localSubnet"]] if "localSubnet" in context else []) + list(context.get("additionalLocalSubnets", []))
    return [ipaddress.ip_network(text) for text in texts]


def is_network_or_broadcast_address(address, subnet):
    return subnet.prefixlen <= 30 and address in (subnet.network_address, subnet.broadcast_address)


def is_local_address(text, context=None):
    if not is_dotted_quad(text):
        return False
    address = ipaddress.ip_address(text)
    if any(is_network_or_broadcast_address(address, subnet) for subnet in local_subnets_of(context)):
        return False
    return any(address in network for network in LOCAL_NETWORKS)


def percent_decoded(value):
    raw = PERCENT_TRIPLET.sub(lambda match: chr(int(match.group(1), 16)), value)
    try:
        return raw.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return None


def collect_parameters(query):
    parameters = {}
    for part in query.split("&"):
        name, separator, value = part.partition("=")
        if not separator:
            return None
        parameters.setdefault(name, []).append(value)
    return parameters


def parse_qr_uri(uri, context=None):
    if not uri.isascii() or len(uri) > MAXIMUM_URI_BYTES or not uri.startswith(PREFIX) or "#" in uri:
        return "invalidCode", None
    query = uri[len(PREFIX):]
    parameters = collect_parameters(query) if QUERY.fullmatch(query) else None
    if parameters is None:
        return "invalidCode", None
    versions = parameters.get("version", [])
    if len(versions) != 1 or not VERSION.fullmatch(versions[0]):
        return "invalidCode", None
    if versions[0] != "1":
        return "newerVersion", None
    if any(len(parameters.get(name, [])) != 1 for name in REQUIRED_PARAMETERS):
        return "invalidCode", None
    values = {name: parameters[name][0] for name in REQUIRED_PARAMETERS}
    name = percent_decoded(values["name"])
    port_is_valid = PORT.fullmatch(values["port"]) and 1 <= int(values["port"]) <= 65535
    fields_are_valid = FINGERPRINT.fullmatch(values["fingerprint"]) and TOKEN.fullmatch(values["token"])
    if not (port_is_valid and fields_are_valid and name is not None and 1 <= len(name) <= 64 and is_dotted_quad(values["host"])):
        return "invalidCode", None
    if not is_local_address(values["host"], context):
        return "addressNotLocal", None
    return "valid", {"host": values["host"], "port": int(values["port"]), "fingerprint": values["fingerprint"], "token": values["token"], "name": name}
