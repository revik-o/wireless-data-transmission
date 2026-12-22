import unittest
from pathlib import Path

from startup_sample import StartupSample
from startup_trace import StartupTrace

FIXTURES = Path(__file__).parent / "fixtures"
SPAWN_NANOSECONDS = 900_000_000


def trace_from(name: str) -> StartupTrace:
    return StartupTrace.parse((FIXTURES / name).read_text(encoding="utf-8"))


def sample_from(name: str, run_platform: str = "linux") -> StartupSample:
    return StartupSample.from_trace(trace_from(name), SPAWN_NANOSECONDS, run_platform)


class StartupSampleTest(unittest.TestCase):
    def test_times_count_from_the_spawn_reading(self):
        sample = sample_from("trace-normal.jsonl")

        self.assertEqual(sample.metric_milliseconds["DS2"], 320)
        self.assertEqual(sample.metric_milliseconds["DS3"], 360)
        self.assertEqual(sample.metric_milliseconds["DS4"], 550)

    def test_on_linux_the_time_to_window_ends_at_the_window_shown_mark(self):
        sample = sample_from("trace-normal.jsonl", "linux")

        self.assertEqual(sample.metric_milliseconds["DS1"], 260)
        self.assertEqual(sample.end_marks["DS1"], "windowShown")
        self.assertEqual(sample.platform, "linux")
        self.assertEqual(sample.window_revealed_by, "pageLoadStarted")

    def test_on_windows_the_time_to_window_ends_at_the_window_created_mark(self):
        sample = sample_from("trace-normal.jsonl", "windows")

        self.assertEqual(sample.metric_milliseconds["DS1"], 200)
        self.assertEqual(sample.end_marks["DS1"], "windowCreated")

    def test_on_linux_a_trace_without_window_shown_is_an_error_and_never_falls_back(self):
        trace = StartupTrace.parse(
            '{"mark":"windowCreated","monotonicNanoseconds":1100000000}\n'
            '{"mark":"firstContentfulPaint","monotonicNanoseconds":1220000000}\n'
        )

        sample = StartupSample.from_trace(trace, SPAWN_NANOSECONDS, "linux")

        self.assertNotIn("DS1", sample.metric_milliseconds)
        self.assertIn("windowShown", sample.missing_marks)
        self.assertIn("the trace has no windowShown mark", sample.failure_reasons())

    def test_on_windows_a_trace_without_window_shown_is_complete(self):
        trace = StartupTrace.parse('{"mark":"windowCreated","monotonicNanoseconds":1100000000}\n')

        sample = StartupSample.from_trace(trace, SPAWN_NANOSECONDS, "windows")

        self.assertEqual(sample.metric_milliseconds["DS1"], 200)
        self.assertNotIn("windowShown", sample.missing_marks)

    def test_on_linux_a_window_shown_mark_without_a_reveal_reason_fails_the_run(self):
        trace = StartupTrace.parse('{"mark":"windowShown","monotonicNanoseconds":1160000000}\n')

        reasons = StartupSample.from_trace(trace, SPAWN_NANOSECONDS, "linux").failure_reasons()

        self.assertIn("the windowShown mark has no revealedBy field", reasons)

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
