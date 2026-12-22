import unittest
from unittest import mock

import lab_netem
from lab_netem import NetemSettingsError, impair_receiver_path, needs_netem, netem_arguments


class NetemArgumentsTest(unittest.TestCase):
    def test_a_network_without_impairment_needs_no_netem(self):
        self.assertFalse(needs_netem({"latencyMilliseconds": 5, "bandwidthMegabitsPerSecond": 100}))
        self.assertIsNone(netem_arguments({"latencyMilliseconds": 5}, 1))

    def test_loss_alone_needs_netem(self):
        self.assertTrue(needs_netem({"lossPercent": 1}))
        self.assertEqual(netem_arguments({"lossPercent": 1}, 9), ["loss", "1%", "seed", "9"])

    def test_an_unseeded_command_line_has_no_seed_option(self):
        self.assertEqual(netem_arguments({"jitterMilliseconds": 3, "lossPercent": 1}, 9, seeded=False), ["delay", "3ms", "3ms", "loss", "1%"])

    def test_jitter_becomes_a_delay_with_the_same_spread(self):
        self.assertEqual(netem_arguments({"jitterMilliseconds": 3}, 9), ["delay", "3ms", "3ms", "seed", "9"])

    def test_loss_jitter_and_reordering_are_combined(self):
        arguments = netem_arguments({"jitterMilliseconds": 3, "lossPercent": 1, "reorderPercent": 10}, 4)

        self.assertEqual(arguments, ["delay", "3ms", "3ms", "reorder", "10%", "50%", "loss", "1%", "seed", "4"])

    def test_reordering_without_jitter_is_rejected_because_netem_reorders_only_delayed_packets(self):
        with self.assertRaises(NetemSettingsError):
            netem_arguments({"reorderPercent": 10}, 1)


class ImpairReceiverPathTest(unittest.TestCase):
    def test_both_ends_of_the_receiver_link_get_a_qdisc_with_different_seeds(self):
        network = mock.Mock()
        network.command_in.side_effect = lambda role, command: ["nsenter", role, *command]
        with mock.patch.object(lab_netem, "run_checked") as run_checked, mock.patch.object(lab_netem, "require_executable", return_value="/sbin/tc"):
            impair_receiver_path(network, {"lossPercent": 1}, 5)

        commands = [call.args[0] for call in run_checked.call_args_list]
        self.assertEqual(commands[0], ["/sbin/tc", "qdisc", "add", "dev", "lab-r0", "root", "netem", "loss", "1%", "seed", "5"])
        self.assertEqual(commands[1], ["nsenter", "receiver", "/sbin/tc", "qdisc", "add", "dev", "lab-r1", "root", "netem", "loss", "1%", "seed", "6"])

    def test_unseeded_qdiscs_carry_no_seed_on_either_end(self):
        network = mock.Mock()
        network.command_in.side_effect = lambda role, command: ["nsenter", role, *command]
        with mock.patch.object(lab_netem, "run_checked") as run_checked, mock.patch.object(lab_netem, "require_executable", return_value="/sbin/tc"):
            impair_receiver_path(network, {"lossPercent": 1}, 5, seeded=False)

        commands = [call.args[0] for call in run_checked.call_args_list]
        self.assertEqual(commands[0][-3:], ["netem", "loss", "1%"])
        self.assertEqual(commands[1][-3:], ["netem", "loss", "1%"])

    def test_nothing_runs_without_impairment(self):
        with mock.patch.object(lab_netem, "run_checked") as run_checked:
            impair_receiver_path(mock.Mock(), {"latencyMilliseconds": 5}, 1)

        run_checked.assert_not_called()
