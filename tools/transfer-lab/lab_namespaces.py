import subprocess
import sys

HOLDER_SOURCE = "import os, sys; os.unshare(os.CLONE_NEWNET); print('ready', flush=True); sys.stdin.read()"
ROLES = {
    "sender": {"root_link": "lab-s0", "peer_link": "lab-s1", "root_address": "10.77.1.1", "peer_address": "10.77.1.2"},
    "receiver": {"root_link": "lab-r0", "peer_link": "lab-r1", "root_address": "10.77.2.1", "peer_address": "10.77.2.2"},
}
PREFIX_LENGTH = 24


def run_checked(command):
    subprocess.run(command, check=True, capture_output=True, text=True)


def peer_address(role):
    return ROLES[role]["peer_address"]


def root_address(role):
    return ROLES[role]["root_address"]


class LabNetwork:
    def __init__(self, registry):
        self.registry = registry
        self.holders = {}

    def command_in(self, role, command):
        return ["nsenter", f"--net=/proc/{self.holders[role].pid}/ns/net", "--", *command]

    def setup(self):
        self.teardown()
        run_checked(["ip", "link", "set", "lo", "up"])
        for role, names in ROLES.items():
            holder = self.registry.start(
                [sys.executable, "-c", HOLDER_SOURCE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
            )
            holder.stdout.readline()
            self.holders[role] = holder
            run_checked(["ip", "link", "add", "name", names["root_link"], "type", "veth", "peer", "name", names["peer_link"]])
            run_checked(["ip", "link", "set", names["peer_link"], "netns", str(holder.pid)])
            run_checked(["ip", "address", "add", f"{names['root_address']}/{PREFIX_LENGTH}", "dev", names["root_link"]])
            run_checked(["ip", "link", "set", names["root_link"], "up"])
            run_checked(self.command_in(role, ["ip", "link", "set", "lo", "up"]))
            run_checked(self.command_in(role, ["ip", "address", "add", f"{names['peer_address']}/{PREFIX_LENGTH}", "dev", names["peer_link"]]))
            run_checked(self.command_in(role, ["ip", "link", "set", names["peer_link"], "up"]))

    def teardown(self):
        for names in ROLES.values():
            subprocess.run(["ip", "link", "delete", names["root_link"]], capture_output=True)
        for holder in self.holders.values():
            self.registry.stop(holder)
        self.holders = {}

    def __enter__(self):
        self.setup()
        return self

    def __exit__(self, *exception_information):
        self.teardown()
