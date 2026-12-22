import unittest

import transfer_lab


def identifiers(scenarios):
    return [scenario["scenarioIdentifier"] for scenario in scenarios]


class ScenarioSelectionTest(unittest.TestCase):
    def test_a_local_ci_run_does_not_include_the_netem_scenario(self):
        self.assertNotIn("network-moderate-loss-and-reordering", identifiers(transfer_lab.select_scenarios("ci", "local")))

    def test_a_ci_run_lists_the_netem_scenario_so_it_can_be_reported_as_local_only(self):
        self.assertIn("network-moderate-loss-and-reordering", identifiers(transfer_lab.select_scenarios("ci", "ci")))

    def test_the_netem_suite_holds_only_netem_scenarios(self):
        self.assertEqual(identifiers(transfer_lab.select_scenarios("netem", "local")), ["network-moderate-loss-and-reordering"])

    def test_a_scenario_filter_narrows_the_selection(self):
        self.assertEqual(identifiers(transfer_lab.select_scenarios("ci", "ci", "network-link-flap-smoke")), ["network-link-flap-smoke"])

    def test_both_commands_accept_the_environment_flag(self):
        parser = transfer_lab.build_parser()

        self.assertEqual(parser.parse_args(["run", "--environment", "ci"]).environment, "ci")
        self.assertEqual(parser.parse_args(["selftest"]).environment, "local")
