import os
import tempfile
from pathlib import Path

from lab_commands import CommandFailed, run_checked
from lab_executables import ExecutableMissing, find_executable
from lab_netem import needs_netem
from lab_storage import MEBIBYTE, Fat32Destination

NETEM = "netem"
NETEM_SEED = "netemSeed"
FAT32_IMAGE = "fat32Image"
SUDO = "sudo"
PROBE_INTERFACE = "lo"
PROBE_IMAGE_BYTES = 64 * MEBIBYTE
IDENTITY_USER_MAP = ["0", "0", "4294967295"]


def required_capabilities(scenario):
    required = set(scenario["requires"])
    if needs_netem(scenario.get("network", {})):
        required.add(NETEM)
    if scenario.get("storage", {}).get("kind") == "fat32Image":
        required.add(FAT32_IMAGE)
    return sorted(required)


def probe_netem_qdisc(options, failure_description):
    tc = find_executable("tc")
    if tc is None:
        return "tc is not installed"
    try:
        run_checked([tc, "qdisc", "replace", "dev", PROBE_INTERFACE, "root", "netem", "delay", "1ms", *options])
    except CommandFailed as error:
        return f"{failure_description} ({error})"
    try:
        run_checked([tc, "qdisc", "del", "dev", PROBE_INTERFACE, "root"])
    except CommandFailed as error:
        return f"the probe qdisc cannot be removed again ({error})"
    return None


def probe_netem():
    return probe_netem_qdisc([], "the kernel or tc cannot create a netem qdisc")


def probe_netem_seed():
    return probe_netem_qdisc(["seed", "1"], "this tc does not know the netem seed option")


def probe_fat32_image():
    with tempfile.TemporaryDirectory(prefix="lab-probe-") as directory:
        try:
            destination = Fat32Destination(Path(directory) / "mount", Path(directory) / "probe.img", PROBE_IMAGE_BYTES)
        except (OSError, CommandFailed, ExecutableMissing) as error:
            return f"a FAT32 image cannot be created and loop-mounted here, a loop device needs real root ({error})"
        destination.unmount()
    return None


def probe_sudo():
    if os.geteuid() != 0:
        return "the lab does not run as root"
    if Path("/proc/self/uid_map").read_text().split()[:3] != IDENTITY_USER_MAP:
        return "root inside a user namespace is not real root"
    return None


PROBES = {NETEM: probe_netem, NETEM_SEED: probe_netem_seed, FAT32_IMAGE: probe_fat32_image, SUDO: probe_sudo}


class HostCapabilities:
    def __init__(self, probes=None):
        self.probes = PROBES if probes is None else probes
        self.reasons = {}

    def unavailable_reason(self, name):
        if name not in self.reasons:
            probe = self.probes.get(name)
            self.reasons[name] = probe() if probe else f"capability {name} is not known to the lab"
        return self.reasons[name]
