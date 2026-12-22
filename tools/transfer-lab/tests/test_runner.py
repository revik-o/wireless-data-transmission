import unittest
from pathlib import Path
from unittest import mock

from lab_capabilities import HostCapabilities
import lab_runner
from lab_runner import describe_error, pending_invariants, run_scenario, run_steps_reporting, skip_reason, transfer_identifier
from transfer_lab import foreign_interfaces, selftest_outcome


def scenario(**changes):
    base = {"requires": [], "dataset": {"kind": "generatedPayload", "sizeBytes": 1}, "steps": [{"trigger": {"afterSeconds": 1}, "action": {"kind": "linkDown"}}]}
    return {**base, **changes}


class SkipReasonTest(unittest.TestCase):
    def test_a_supported_scenario_is_not_skipped(self):
        self.assertIsNone(skip_reason(scenario(), "rust-to-rust"))

    def test_a_kotlin_pairing_is_skipped_with_its_name(self):
        self.assertIn("kotlin-to-rust", skip_reason(scenario(), "kotlin-to-rust"))

    def test_a_required_capability_that_was_not_probed_is_skipped(self):
        self.assertIn("netem", skip_reason(scenario(requires=["netem"]), "rust-to-rust"))

    def test_a_required_capability_the_host_lacks_is_skipped_with_the_probe_reason(self):
        capabilities = HostCapabilities({"netem": lambda: "the kernel has no sch_netem"})

        reason = skip_reason(scenario(requires=["netem"]), "rust-to-rust", capabilities)

        self.assertEqual(reason, "requires netem: the kernel has no sch_netem")

    def test_a_required_capability_the_host_has_does_not_skip(self):
        capabilities = HostCapabilities({"netem": lambda: None})

        self.assertIsNone(skip_reason(scenario(requires=["netem"]), "rust-to-rust", capabilities))

    def test_a_fat32_destination_is_skipped_when_loop_devices_need_privilege(self):
        capabilities = HostCapabilities({"fat32Image": lambda: "a loop device needs real root"})

        reason = skip_reason(scenario(storage={"kind": "fat32Image", "sizeBytes": 1}), "rust-to-rust", capabilities)

        self.assertIn("fat32Image", reason)
        self.assertIn("real root", reason)

    def test_an_unsupported_dataset_is_skipped(self):
        self.assertIn("mixedTree", skip_reason(scenario(dataset={"kind": "mixedTree", "sizeBytes": 1}), "rust-to-rust"))

    def test_an_unimplemented_action_is_skipped_and_named(self):
        steps = [{"trigger": {"afterSeconds": 1}, "action": {"kind": "killReceiver"}}]

        self.assertIn("killReceiver", skip_reason(scenario(steps=steps), "rust-to-rust"))

    def test_the_transfer_identifier_follows_the_seed(self):
        self.assertEqual(transfer_identifier(5), transfer_identifier(5))
        self.assertNotEqual(transfer_identifier(5), transfer_identifier(6))


class PendingInvariantsTest(unittest.TestCase):
    def test_lists_the_invariants_a_scenario_marks_as_pending(self):
        pending = [{"invariant": "I3", "reason": "x"}, {"invariant": "I6", "reason": "y"}]

        self.assertEqual(pending_invariants({"pendingProductionEngine": pending}), ["I3", "I6"])

    def test_a_scenario_without_the_marker_has_none(self):
        self.assertEqual(pending_invariants({}), [])


class StepReportingTest(unittest.TestCase):
    def test_any_exception_in_the_step_thread_is_recorded_as_a_step_error(self):
        errors = []
        with mock.patch.object(lab_runner, "run_steps", side_effect=KeyError("kind")):
            run_steps_reporting(errors, [], None, None, [], 1)

        self.assertEqual(errors, ["KeyError: 'kind'"])


class CapabilityProbeFailureTest(unittest.TestCase):
    def test_a_probe_that_raises_gives_an_error_report_and_does_not_crash_the_run(self):
        capabilities = mock.Mock()
        capabilities.unavailable_reason.side_effect = OSError("no /proc")
        scenario = {"scenarioIdentifier": "x", "requires": ["sudo"], "network": {}, "dataset": {"kind": "generatedPayload", "sizeBytes": 1}, "steps": []}

        report = run_scenario(scenario, "rust-to-rust", 1, Path("unused"), {}, capabilities)

        self.assertEqual(report["result"], "error")
        self.assertIn("no /proc", report["reason"])


class NetemSeedingTest(unittest.TestCase):
    NETEM_SCENARIO = {"network": {"lossPercent": 1}}

    def test_a_scenario_without_netem_reports_nothing(self):
        self.assertEqual(lab_runner.netem_seeding({"network": {}}, None), {})

    def test_a_tc_with_seed_reports_a_seeded_run(self):
        capabilities = HostCapabilities({"netemSeed": lambda: None})

        self.assertEqual(lab_runner.netem_seeding(self.NETEM_SCENARIO, capabilities), {"netemSeeded": True})

    def test_a_tc_without_seed_reports_an_unseeded_run_with_the_reason_and_does_not_skip(self):
        capabilities = HostCapabilities({"netem": lambda: None, "netemSeed": lambda: 'What is "seed"?'})

        seeding = lab_runner.netem_seeding(self.NETEM_SCENARIO, capabilities)

        self.assertFalse(seeding["netemSeeded"])
        self.assertIn("not reproducible", seeding["netemSeedReason"])
        self.assertIsNone(skip_reason({**self.NETEM_SCENARIO, "requires": ["netem"], "dataset": {"kind": "generatedPayload", "sizeBytes": 1}, "steps": []}, "rust-to-rust", capabilities))


class DescribeErrorTest(unittest.TestCase):
    def test_names_the_error_type_and_message(self):
        self.assertEqual(describe_error(ValueError("bad")), "ValueError: bad")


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
