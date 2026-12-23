import ipaddress

from qr_reference import is_local_address


def listener_is_open(visibility, pairing_screen_open):
    return visibility != "hidden" or pairing_screen_open


def interface_subnet(interface):
    return str(ipaddress.ip_interface(f"{interface['address']}/{interface['prefixLength']}").network)


def bound_addresses(visibility, pairing_screen_open, interfaces):
    if not listener_is_open(visibility, pairing_screen_open):
        return []
    up = [interface for interface in interfaces if interface["up"]]
    context = {"additionalLocalSubnets": [interface_subnet(interface) for interface in up]}
    addresses = []
    for interface in up:
        if is_local_address(interface["address"], context) and interface["address"] not in addresses:
            addresses.append(interface["address"])
    return addresses
