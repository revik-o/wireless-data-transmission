import unittest
from pathlib import Path

from startup_sample import StartupSample
from startup_trace import StartupTrace

FIXTURES = Path(__file__).parent / "fixtures"
SPAWN_NANOSECONDS = 900_000_000


def sample_from(name: str) -> StartupSample:
    trace = StartupTrace.parse((FIXTURES / name).read_text(encoding="utf-8"))
    return StartupSample.from_trace(trace, SPAWN_NANOSECONDS)


class StartupSampleTest(unittest.TestCase):
    def test_times_count_from_the_spawn_reading(self):
        sample = sample_from("trace-normal.jsonl")

        self.assertEqual(sample.metric_milliseconds["DS1"], 200)
        self.assertEqual(sample.metric_milliseconds["DS2"], 320)
        self.assertEqual(sample.metric_milliseconds["DS3"], 360)
        self.assertEqual(sample.metric_milliseconds["DS4"], 550)

    def test_the_first_contentful_paint_mark_is_taken_as_placed_by_the_application(self):
        sample = sample_from("trace-normal.jsonl")

        self.assertEqual(sample.mark_milliseconds["firstContentfulPaint"], 320)
        self.assertEqual(sample.mark_milliseconds["processEntered"], 100)

    def test_a_complete_trace_without_violations_has_no_failure_reason(self):
        self.assertEqual(sample_from("trace-normal.jsonl").failure_reasons(), ())

    def test_a_policy_violation_fails_the_run_whatever_its_times(self):
        reasons = sample_from("trace-with-violation.jsonl").failure_reasons()

        self.assertEqual(len(reasons), 1)
        self.assertIn("style-src-attr", reasons[0])
        self.assertIn("inline", reasons[0])

    def test_a_missing_metric_mark_fails_the_run(self):
        sample = sample_from("trace-without-interactive.jsonl")

        self.assertEqual(sample.missing_marks, ("titleBarRendered", "mainInterfaceInteractive"))
        self.assertEqual(len(sample.failure_reasons()), 2)
        self.assertNotIn("DS4", sample.metric_milliseconds)


if __name__ == "__main__":
    unittest.main()
