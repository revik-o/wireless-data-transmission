import unittest
from unittest import mock

import lab_capabilities
from lab_capabilities import FAT32_IMAGE, NETEM, HostCapabilities, probe_fat32_image, probe_netem, required_capabilities
from lab_commands import CommandFailed
from lab_executables import ExecutableMissing


def scenario(**changes):
    return {"requires": [], "network": {}, **changes}


class RequiredCapabilitiesTest(unittest.TestCase):
    def test_a_plain_scenario_requires_nothing(self):
        self.assertEqual(required_capabilities(scenario()), [])

    def test_declared_requirements_are_kept(self):
        self.assertEqual(required_capabilities(scenario(requires=["sudo"])), ["sudo"])

    def test_packet_loss_implies_netem(self):
        self.assertEqual(required_capabilities(scenario(network={"lossPercent": 1})), [NETEM])

    def test_a_fat32_destination_implies_the_image_capability(self):
        self.assertEqual(required_capabilities(scenario(storage={"kind": "fat32Image", "sizeBytes": 1})), [FAT32_IMAGE])

    def test_a_requirement_that_is_also_implied_is_listed_once(self):
        self.assertEqual(required_capabilities(scenario(requires=["netem"], network={"lossPercent": 1})), [NETEM])


class HostCapabilitiesTest(unittest.TestCase):
    def test_a_probe_runs_once_and_its_reason_is_kept(self):
        probe = mock.Mock(return_value="no loop device")
        capabilities = HostCapabilities({FAT32_IMAGE: probe})

        self.assertEqual(capabilities.unavailable_reason(FAT32_IMAGE), "no loop device")
        self.assertEqual(capabilities.unavailable_reason(FAT32_IMAGE), "no loop device")
        probe.assert_called_once()

    def test_an_available_capability_has_no_reason(self):
        self.assertIsNone(HostCapabilities({NETEM: lambda: None}).unavailable_reason(NETEM))

    def test_an_unknown_capability_is_unavailable(self):
        self.assertIn("not known", HostCapabilities({}).unavailable_reason("hologram"))


class ProbeTest(unittest.TestCase):
    def test_netem_is_unavailable_without_tc(self):
        with mock.patch.object(lab_capabilities, "find_executable", return_value=None):
            self.assertIn("tc is not installed", probe_netem())

    def test_netem_is_unavailable_when_the_kernel_refuses_the_qdisc(self):
        with mock.patch.object(lab_capabilities, "find_executable", return_value="/sbin/tc"), mock.patch.object(lab_capabilities, "run_checked", side_effect=CommandFailed("unknown qdisc")):
            self.assertIn("unknown qdisc", probe_netem())

    def test_netem_is_unavailable_when_the_probe_qdisc_cannot_be_removed(self):
        with mock.patch.object(lab_capabilities, "find_executable", return_value="/sbin/tc"), mock.patch.object(lab_capabilities, "run_checked", side_effect=[None, CommandFailed("busy")]):
            self.assertIn("cannot be removed", probe_netem())

    def test_netem_is_available_when_the_qdisc_is_created_and_removed(self):
        with mock.patch.object(lab_capabilities, "find_executable", return_value="/sbin/tc"), mock.patch.object(lab_capabilities, "run_checked") as run_checked:
            self.assertIsNone(probe_netem())

        self.assertEqual(run_checked.call_count, 2)

    def test_fat32_is_unavailable_when_the_loop_mount_fails(self):
        with mock.patch.object(lab_capabilities, "Fat32Destination", side_effect=CommandFailed("failed to setup loop device")):
            self.assertIn("failed to setup loop device", probe_fat32_image())

    def test_fat32_is_unavailable_without_mkfs(self):
        with mock.patch.object(lab_capabilities, "Fat32Destination", side_effect=ExecutableMissing("mkfs.vfat is not installed")):
            self.assertIn("mkfs.vfat", probe_fat32_image())

    def test_fat32_is_available_when_the_probe_image_mounts_and_unmounts(self):
        destination = mock.Mock()
        with mock.patch.object(lab_capabilities, "Fat32Destination", return_value=destination):
            self.assertIsNone(probe_fat32_image())

        destination.unmount.assert_called_once()
