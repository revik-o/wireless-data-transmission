import unittest

from lab_runner import skip_reason, transfer_identifier
from transfer_lab import foreign_interfaces, selftest_outcome


def scenario(**changes):
    base = {"requires": [], "dataset": {"kind": "generatedPayload", "sizeBytes": 1}, "steps": [{"trigger": {"afterSeconds": 1}, "action": {"kind": "linkDown"}}]}
    return {**base, **changes}


class SkipReasonTest(unittest.TestCase):
    def test_a_supported_scenario_is_not_skipped(self):
        self.assertIsNone(skip_reason(scenario(), "rust-to-rust"))

    def test_a_kotlin_pairing_is_skipped_with_its_name(self):
        self.assertIn("kotlin-to-rust", skip_reason(scenario(), "kotlin-to-rust"))

    def test_a_required_capability_is_skipped(self):
        self.assertIn("netem", skip_reason(scenario(requires=["netem"]), "rust-to-rust"))

    def test_an_unsupported_dataset_is_skipped(self):
        self.assertIn("mixedTree", skip_reason(scenario(dataset={"kind": "mixedTree", "sizeBytes": 1}), "rust-to-rust"))

    def test_an_unimplemented_action_is_skipped_and_named(self):
        steps = [{"trigger": {"afterSeconds": 1}, "action": {"kind": "killReceiver"}}]

        self.assertIn("killReceiver", skip_reason(scenario(steps=steps), "rust-to-rust"))

    def test_the_transfer_identifier_follows_the_seed(self):
        self.assertEqual(transfer_identifier(5), transfer_identifier(5))
        self.assertNotEqual(transfer_identifier(5), transfer_identifier(6))


class SelftestOutcomeTest(unittest.TestCase):
    def report(self, result, i3_status):
        return {"scenarioIdentifier": "selftest-resume-disabled", "result": result, "invariants": {"I3": {"status": i3_status}}}

    def test_passes_when_the_run_failed_naming_i3(self):
        self.assertEqual(selftest_outcome([self.report("failed", "failed")]), [])

    def test_fails_when_the_run_passed(self):
        self.assertTrue(selftest_outcome([self.report("passed", "passed")]))

    def test_fails_when_the_run_failed_for_another_invariant(self):
        self.assertTrue(selftest_outcome([self.report("failed", "passed")]))

    def test_fails_when_nothing_ran(self):
        self.assertEqual(selftest_outcome([]), ["no selftest scenario ran"])


class FreshNamespaceTest(unittest.TestCase):
    HEADER = "Inter-|   Receive\n face |bytes\n"

    def test_a_namespace_with_only_loopback_is_fresh(self):
        self.assertEqual(foreign_interfaces(self.HEADER + "    lo:       0 0\n"), [])

    def test_a_namespace_with_a_host_interface_is_refused(self):
        self.assertEqual(foreign_interfaces(self.HEADER + "    lo: 0\n  eth0: 5\nwlan0: 1\n"), ["eth0", "wlan0"])
