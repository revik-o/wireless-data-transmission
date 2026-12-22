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

    def test_the_summary_labels_a_partial_invariant(self):
        invariants = {"I4": {"status": "passed", "detail": "x", "scope": "partial"}}
        report = lab_reports.scenario_report(SCENARIO, "rust-to-rust", 1, "passed", invariants)

        self.assertIn("I4 passed (partial)", lab_reports.markdown_summary("run", [report]))

    def test_the_exit_code_is_one_for_failures_and_zero_for_skips(self):
        skipped = lab_reports.skipped_report(SCENARIO, "kotlin-to-rust", 1, "later")

        self.assertEqual(lab_reports.exit_code([skipped]), 0)
        self.assertEqual(lab_reports.exit_code([skipped, self.failing_report()]), 1)
