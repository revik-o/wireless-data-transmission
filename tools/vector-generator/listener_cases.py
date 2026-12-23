from listener_reference import bound_addresses
from vector_mismatch import require_same

ANNOUNCED_PORT = 47001
HOME = {"name": "wlan0", "address": "192.168.1.10", "prefixLength": 24, "up": True}
VPN = {"name": "tun0", "address": "10.8.0.2", "prefixLength": 24, "up": True}
LOOPBACK = {"name": "lo", "address": "127.0.0.1", "prefixLength": 8, "up": True}
PUBLIC = {"name": "eth1", "address": "203.0.113.7", "prefixLength": 24, "up": True}
CARRIER_GRADE = {"name": "rmnet0", "address": "100.64.12.5", "prefixLength": 10, "up": True}
LINK_LOCAL = {"name": "eth0", "address": "169.254.3.4", "prefixLength": 16, "up": True}


def interface(name, address, prefix_length, up=True):
    return {"name": name, "address": address, "prefixLength": prefix_length, "up": up}


def listener_cases():
    usual = [HOME, LOOPBACK]
    mixed = [HOME, VPN, LOOPBACK, PUBLIC, CARRIER_GRADE, LINK_LOCAL]
    return [
        ("visible to everyone, one home network and loopback", "everyone", False, usual, ["192.168.1.10"]),
        ("trustedOnly binds like everyone", "trustedOnly", False, usual, ["192.168.1.10"]),
        ("hidden with the pairing screen closed binds nothing", "hidden", False, mixed, []),
        ("hidden with the pairing screen open binds like everyone", "hidden", True, usual, ["192.168.1.10"]),
        ("one socket per allowed address: home, VPN and link-local, never loopback, public or carrier-grade addresses", "everyone", False, mixed, ["192.168.1.10", "10.8.0.2", "169.254.3.4"]),
        ("no allowed address binds nothing", "everyone", False, [LOOPBACK, PUBLIC, CARRIER_GRADE], []),
        ("an interface that is down is not bound", "everyone", False, [HOME, interface("eth0", "10.0.0.5", 24, up=False)], ["192.168.1.10"]),
        ("after an interface change the listener binds the new address only", "everyone", False, [interface("wlan0", "192.168.7.20", 24), LOOPBACK], ["192.168.7.20"]),
        ("172.31.255.254 is bound and 172.32.0.1 is not", "everyone", False, [interface("eth0", "172.31.255.254", 12), interface("eth1", "172.32.0.1", 16)], ["172.31.255.254"]),
        ("both addresses of a /31 subnet are hosts and bound", "everyone", False, [interface("ptp0", "10.0.0.0", 31), interface("ptp1", "10.0.0.1", 31)], ["10.0.0.0", "10.0.0.1"]),
        ("the address of a /32 subnet is bound", "everyone", False, [interface("tun1", "10.1.2.3", 32)], ["10.1.2.3"]),
        ("an interface address that is the broadcast address of its own subnet is not bound", "everyone", False, [interface("eth0", "192.168.1.255", 24), HOME], ["192.168.1.10"]),
        ("an interface address that is the broadcast address of another local subnet is not bound", "everyone", False, [interface("eth0", "10.0.0.255", 16), interface("eth1", "10.0.0.1", 24)], ["10.0.0.1"]),
        ("an up interface without an address, reported as 0.0.0.0, is not bound", "everyone", False, [interface("eth2", "0.0.0.0", 0), HOME], ["192.168.1.10"]),
        ("an up interface reported as 0.0.0.0/8 with no other interface binds nothing", "everyone", False, [interface("eth2", "0.0.0.0", 8)], []),
        ("the same address on two interfaces gets one socket", "everyone", False, [HOME, interface("br0", "192.168.1.10", 24)], ["192.168.1.10"]),
    ]


def listener_document():
    cases = []
    for name, visibility, pairing_screen_open, interfaces, declared in listener_cases():
        require_same(f"listener addresses: {name}", declared, bound_addresses(visibility, pairing_screen_open, interfaces))
        cases.append({"name": name, "visibility": visibility, "pairingScreenOpen": pairing_screen_open, "announcedPort": ANNOUNCED_PORT, "interfaces": interfaces, "expectedBoundAddresses": declared})
    return {"vectorSet": "listenerAddresses", "cases": cases}
