import json
import tempfile
import unittest
from pathlib import Path

import lab_reports

SCENARIO = {"scenarioIdentifier": "example-scenario"}


class ReportWriterTest(unittest.TestCase):
    def failing_report(self):
        invariants = {"I1": {"status": "passed", "detail": "ok"}, "I3": {"status": "failed", "detail": "expected completed, sender ended failed"}}
        return lab_reports.scenario_report(SCENARIO, "rust-to-rust", 7, lab_reports.FAILED, invariants, tracePaths=["a.jsonl"], timings={"totalSeconds": 1.5})

    def test_a_failed_invariant_makes_the_result_failed(self):
        invariants = {"I3": {"status": "failed", "detail": "x"}}

        self.assertEqual(lab_reports.decide_result(invariants, []), "failed")

    def test_not_applicable_invariants_do_not_count_as_passed_or_failed(self):
        invariants = {"I2": {"status": "notApplicable", "detail": "x"}}

        self.assertEqual(lab_reports.decide_result(invariants, []), "passed")

    def test_trace_problems_make_the_result_failed(self):
        self.assertEqual(lab_reports.decide_result({}, ["sender line is not JSON"]), "failed")

    def test_writes_json_and_markdown_with_seed_invariants_and_trace_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            lab_reports.write_run(directory, "run-1", [self.failing_report(), lab_reports.skipped_report(SCENARIO, "kotlin-to-rust", 8, "peer pairing kotlin-to-rust is not available yet")])
            document = json.loads((Path(directory) / "report.json").read_text())
            summary = (Path(directory) / "summary.md").read_text()

        self.assertEqual(document["scenarios"][0]["seed"], 7)
        self.assertIn("I3 failed", summary)
        self.assertIn("- I3: expected completed, sender ended failed", summary)
        self.assertIn("- traces: a.jsonl", summary)
        self.assertIn("skipped", summary)
        self.assertIn("not available yet", summary)

    def test_the_summary_lists_a_netem_run_without_a_seed(self):
        report = lab_reports.scenario_report(SCENARIO, "rust-to-rust", 1, "passed", {}, netemSeeded=False, netemSeedReason="no seed in this tc")

        self.assertIn("example-scenario rust-to-rust seed 1: no seed in this tc", lab_reports.markdown_summary("run", [report]))

    def test_the_summary_labels_a_partial_invariant(self):
        invariants = {"I4": {"status": "passed", "detail": "x", "scope": "partial"}}
        report = lab_reports.scenario_report(SCENARIO, "rust-to-rust", 1, "passed", invariants)

        self.assertIn("I4 passed (partial)", lab_reports.markdown_summary("run", [report]))

    def test_a_local_only_scenario_is_listed_with_its_reason_and_does_not_fail_the_run(self):
        report = lab_reports.local_only_report(SCENARIO, "rust-to-rust", 1, "netem scenarios run on the owner's workstation (Q-37)")

        self.assertEqual(report["result"], "localOnly")
        self.assertIn("| localOnly | netem scenarios run on the owner's workstation (Q-37)", lab_reports.markdown_summary("run", [report]))
        self.assertEqual(lab_reports.exit_code([report]), 0)

    def test_the_exit_code_is_one_for_failures_and_zero_for_skips(self):
        skipped = lab_reports.skipped_report(SCENARIO, "kotlin-to-rust", 1, "later")

        self.assertEqual(lab_reports.exit_code([skipped]), 0)
        self.assertEqual(lab_reports.exit_code([skipped, self.failing_report()]), 1)


class PendingProductionEngineTest(unittest.TestCase):
    PENDING = [{"invariant": "I3", "reason": "the prototype never pauses"}]

    def invariants(self, **statuses):
        return {name: {"status": status, "detail": "x"} for name, status in statuses.items()}

    def test_a_failure_of_only_pending_invariants_is_an_expected_failure(self):
        self.assertEqual(lab_reports.decide_result(self.invariants(I1="passed", I3="failed"), [], ["I3"]), "expectedFailure")

    def test_a_failure_outside_the_pending_list_is_a_failure(self):
        self.assertEqual(lab_reports.decide_result(self.invariants(I3="failed", I5="failed"), [], ["I3"]), "failed")

    def test_trace_problems_are_never_expected(self):
        self.assertEqual(lab_reports.decide_result(self.invariants(I3="failed"), ["bad line"], ["I3"]), "failed")

    def test_pending_invariants_that_now_hold_are_an_unexpected_pass(self):
        self.assertEqual(lab_reports.decide_result(self.invariants(I3="passed"), [], ["I3"]), "unexpectedPass")

    def test_an_unexpected_pass_fails_the_run_and_an_expected_failure_does_not(self):
        expected = lab_reports.scenario_report(SCENARIO, "rust-to-rust", 1, "expectedFailure", {})
        unexpected = lab_reports.scenario_report(SCENARIO, "rust-to-rust", 1, "unexpectedPass", {})

        self.assertEqual(lab_reports.exit_code([expected]), 0)
        self.assertEqual(lab_reports.exit_code([unexpected]), 1)

    def test_a_run_problem_fails_the_run_whatever_is_pending(self):
        self.assertEqual(lab_reports.decide_result(self.invariants(I3="failed"), [], ["I3"], ["step failed: x"]), "failed")

    def test_lists_the_pending_invariants_that_held(self):
        invariants = self.invariants(I3="failed", I6="passed", I4="notApplicable")

        self.assertEqual(lab_reports.held_pending_invariants(invariants, ["I3", "I4", "I6"]), ["I4", "I6"])

    def test_the_summary_names_a_stale_pending_marker_and_the_run_problems(self):
        report = lab_reports.scenario_report(
            SCENARIO, "rust-to-rust", 1, "expectedFailure", self.invariants(I3="failed"), pendingHeld=["I6"], runProblems=["fault evidence traceEvent: missing"]
        )

        summary = lab_reports.markdown_summary("run", [report])

        self.assertIn("pending marker for I6 now holds: remove it", summary)
        self.assertIn("fault evidence traceEvent: missing", summary)

    def test_the_summary_shows_the_pending_reason_and_the_failed_evidence(self):
        invariants = self.invariants(I3="failed")
        report = lab_reports.scenario_report(SCENARIO, "rust-to-rust", 1, "expectedFailure", invariants, pendingProductionEngine=self.PENDING, tracePaths=["a.jsonl"])

        summary = lab_reports.markdown_summary("run", [report])

        self.assertIn("I3 pending: the prototype never pauses", summary)
        self.assertIn("- traces: a.jsonl", summary)
