import json
import tempfile
import unittest
from pathlib import Path

from startup_evaluation import evaluate_startup
from startup_report import build_report, render_markdown, write_report
from startup_runner import StartupRunResult
from startup_sample import StartupSample

HOST = {
    "cpuModel": "Test CPU",
    "logicalCoreCount": 4,
    "memoryMebibytes": 8192,
    "operatingSystem": "Test Linux",
    "kernel": "6.0",
    "displayServer": {"measuredDisplay": ":9", "windowManager": "none or unknown"},
    "webView": "WebKitGTK 2.54.3 (webkit2gtk-4.1)",
}


def result_with(run_index: int, failures: list[str]) -> StartupRunResult:
    sample = StartupSample(
        spawn_nanoseconds=0,
        mark_milliseconds={"windowCreated": 100.0, "firstContentfulPaint": 200.0},
        metric_milliseconds={"DS1": 100.04, "DS2": 200.0, "DS3": 300.0, "DS4": 500.0},
        violation_descriptions=(),
        missing_marks=(),
        platform="linux",
        end_marks={"DS1": "windowShown"},
        window_revealed_by="pageLoadStarted",
    )
    return StartupRunResult(run_index=run_index, sample=sample, frame_analysis=None, failures=failures)


def report_for(results: list[StartupRunResult]) -> dict:
    return build_report(
        started_at="2026-12-15T10:00:00+00:00",
        binary_description={"path": "wdt-desktop", "description": "release", "sizeBytes": 10, "sha256": "ab"},
        run_settings={"runs": len(results), "recording": False, "extraEnvironment": []},
        host=HOST,
        results=results,
        evaluation=evaluate_startup(results, "warm", False, 100),
    )


class StartupReportTest(unittest.TestCase):
    def test_the_json_report_carries_the_summary_the_host_and_every_run(self):
        report = report_for([result_with(1, []), result_with(2, [])])

        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["metrics"]["DS1"]["medianMilliseconds"], 100.0)
        self.assertEqual(report["metrics"]["DS1"]["ninetiethPercentileMilliseconds"], 100.0)
        self.assertEqual(report["metrics"]["DS4"]["sampleCount"], 2)
        self.assertEqual(report["host"]["cpuModel"], "Test CPU")
        self.assertEqual([run["runIndex"] for run in report["runs"]], [1, 2])

    def test_a_failing_run_makes_the_verdict_fail_and_names_the_reason(self):
        report = report_for([result_with(1, ["content security policy violation: style-src-attr blocked inline"])])

        self.assertEqual(report["verdict"], "fail")
        self.assertEqual(len(report["failures"]), 1)

    def test_the_report_names_the_platform_its_source_and_the_time_to_window_end_mark(self):
        report = report_for([result_with(1, [])])

        self.assertEqual(report["platform"], "linux")
        self.assertEqual(report["metrics"]["DS1"]["endMark"], "windowShown")
        self.assertEqual(report["runs"][0]["windowRevealedBy"], "pageLoadStarted")
        markdown = render_markdown(report)
        self.assertIn("| Platform | linux |", markdown)
        self.assertIn("| DS1 end mark | `windowShown` |", markdown)

    def test_the_markdown_report_shows_the_host_and_the_result_table(self):
        markdown = render_markdown(report_for([result_with(1, [])]))

        self.assertIn("Test CPU", markdown)
        self.assertIn("WebKitGTK 2.54.3", markdown)
        self.assertIn("| DS1 | Time to window | 200 | 100 | 100 | 100 | 100 | within |", markdown)
        self.assertNotIn("## Recording", markdown)

    def test_both_files_are_written_and_the_json_reads_back(self):
        report = report_for([result_with(1, [])])
        with tempfile.TemporaryDirectory() as directory:
            json_path, markdown_path = write_report(report, Path(directory) / "nested", "desktop-startup")

            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8")), report)
            self.assertTrue(markdown_path.read_text(encoding="utf-8").startswith("# Desktop startup"))


if __name__ == "__main__":
    unittest.main()
