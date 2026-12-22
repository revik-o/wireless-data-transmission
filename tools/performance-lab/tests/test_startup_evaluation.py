import unittest

from frame_analysis import FrameAnalysis, Rectangle
from startup_evaluation import check_frames, evaluate_startup, summarize_metric
from startup_metrics import STARTUP_METRICS
from startup_runner import StartupRunResult
from startup_sample import StartupSample

SPAWN_NANOSECONDS = 5_000_000_000


def sample_with(first_paint: float, **metric_milliseconds: float) -> StartupSample:
    metrics = {"DS1": 100.0, "DS2": first_paint, "DS3": 300.0, "DS4": 500.0}
    metrics.update(metric_milliseconds)
    return StartupSample(
        spawn_nanoseconds=SPAWN_NANOSECONDS,
        mark_milliseconds={"firstContentfulPaint": first_paint},
        metric_milliseconds=metrics,
        violation_descriptions=(),
        missing_marks=(),
        platform="linux",
        end_marks={"DS1": "windowShown"},
    )


def run_with(run_index: int, sample: StartupSample, failures=None, analysis=None) -> StartupRunResult:
    return StartupRunResult(
        run_index=run_index, sample=sample, frame_analysis=analysis, failures=list(failures or [])
    )


def analysis_with(light_frames: int, splash_milliseconds: float | None) -> FrameAnalysis:
    splash = None if splash_milliseconds is None else SPAWN_NANOSECONDS + int(splash_milliseconds * 1_000_000)
    return FrameAnalysis(
        window_found=True,
        window_first_frame_nanoseconds=SPAWN_NANOSECONDS + 130_000_000,
        splash_first_frame_nanoseconds=splash,
        window_rectangle=Rectangle(left=0, top=0, width=10, height=10),
        examined_frame_count=30,
        light_frame_count=light_frames,
        maximum_light_share=0.5 if light_frames else 0.004,
    )


class StartupEvaluationTest(unittest.TestCase):
    def test_a_metric_is_within_budget_when_median_and_ninetieth_percentile_are_within_it(self):
        ds1 = STARTUP_METRICS[0]

        within = summarize_metric(ds1, [100.0] * 18 + [190.0, 200.0], "warm")
        slow_tail = summarize_metric(ds1, [100.0] * 17 + [201.0, 202.0, 203.0], "warm")

        self.assertTrue(within.within_budget)
        self.assertFalse(slow_tail.within_budget)

    def test_a_slow_median_is_over_budget(self):
        ds1 = STARTUP_METRICS[0]

        self.assertFalse(summarize_metric(ds1, [300.0] * 5, "warm").within_budget)

    def test_cold_budgets_are_larger_than_warm_budgets(self):
        ds1 = STARTUP_METRICS[0]

        self.assertEqual(summarize_metric(ds1, [250.0], "warm").budget_milliseconds, 200)
        self.assertEqual(summarize_metric(ds1, [250.0], "cold").budget_milliseconds, 600)
        self.assertTrue(summarize_metric(ds1, [250.0], "cold").within_budget)

    def test_a_metric_without_samples_is_not_within_budget(self):
        self.assertFalse(summarize_metric(STARTUP_METRICS[0], [], "warm").within_budget)

    def test_runs_inside_every_budget_pass(self):
        results = [run_with(index, sample_with(250.0)) for index in range(1, 6)]

        evaluation = evaluate_startup(results, "warm", False, 100)

        self.assertTrue(evaluation.passed)
        self.assertEqual(evaluation.failures, ())

    def test_a_delayed_window_fails_the_first_metric(self):
        results = [run_with(index, sample_with(250.0, DS1=420.0)) for index in range(1, 4)]

        evaluation = evaluate_startup(results, "warm", False, 100)

        self.assertFalse(evaluation.passed)
        self.assertTrue(any(failure.startswith("DS1 ") for failure in evaluation.failures))

    def test_a_failing_run_fails_the_evaluation_even_when_its_times_are_good(self):
        results = [run_with(1, sample_with(250.0), failures=["content security policy violation: style-src-attr"])]

        evaluation = evaluate_startup(results, "warm", False, 100)

        self.assertFalse(evaluation.passed)
        self.assertIn("run 1: content security policy violation: style-src-attr", evaluation.failures)

    def test_light_frames_fail_the_frame_check(self):
        check = check_frames(3, analysis_with(2, 262.0), 250.0, SPAWN_NANOSECONDS, 100)

        self.assertEqual(len(check.failures), 1)
        self.assertIn("DS5", check.failures[0])

    def test_a_first_non_canvas_frame_close_to_the_paint_passes(self):
        check = check_frames(1, analysis_with(0, 262.0), 250.0, SPAWN_NANOSECONDS, 100)

        self.assertEqual(check.failures, ())
        self.assertAlmostEqual(check.splash_difference_milliseconds, 12.0, places=3)

    def test_a_first_non_canvas_frame_far_from_the_paint_fails(self):
        check = check_frames(1, analysis_with(0, 600.0), 250.0, SPAWN_NANOSECONDS, 100)

        self.assertEqual(len(check.failures), 1)
        self.assertIn("DS2", check.failures[0])

    def test_a_recording_without_a_splash_frame_fails(self):
        check = check_frames(1, analysis_with(0, None), 250.0, SPAWN_NANOSECONDS, 100)

        self.assertEqual(len(check.failures), 1)

    def test_a_recorded_run_without_analysis_fails(self):
        results = [run_with(1, sample_with(250.0))]

        evaluation = evaluate_startup(results, "warm", True, 100)

        self.assertFalse(evaluation.passed)

    def test_frame_checks_are_skipped_when_nothing_was_recorded(self):
        results = [run_with(1, sample_with(250.0), analysis=analysis_with(9, 900.0))]

        evaluation = evaluate_startup(results, "warm", False, 100)

        self.assertEqual(evaluation.frame_checks, ())
        self.assertTrue(evaluation.passed)


if __name__ == "__main__":
    unittest.main()
