from dataclasses import dataclass

from frame_analysis import FrameAnalysis
from sample_statistics import median, ninetieth_percentile
from startup_metrics import (
    FIRST_CONTENTFUL_PAINT_MARK,
    LIGHT_FRAME_BUDGET,
    NANOSECONDS_PER_MILLISECOND,
    STARTUP_METRICS,
    StartupMetric,
)
from startup_runner import StartupRunResult


@dataclass(frozen=True, kw_only=True)
class MetricSummary:
    metric: StartupMetric
    budget_milliseconds: int
    samples: tuple[float, ...]
    median_milliseconds: float | None
    ninetieth_percentile_milliseconds: float | None

    @property
    def within_budget(self) -> bool:
        if self.median_milliseconds is None:
            return False
        return (
            self.median_milliseconds <= self.budget_milliseconds
            and self.ninetieth_percentile_milliseconds <= self.budget_milliseconds
        )


@dataclass(frozen=True, kw_only=True)
class RunFrameCheck:
    run_index: int
    splash_difference_milliseconds: float | None
    failures: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class StartupEvaluation:
    start_kind: str
    summaries: tuple[MetricSummary, ...]
    frame_checks: tuple[RunFrameCheck, ...]
    run_failures: tuple[tuple[int, tuple[str, ...]], ...]

    @property
    def failures(self) -> tuple[str, ...]:
        messages = []
        for summary in self.summaries:
            if not summary.within_budget:
                messages.append(
                    f"{summary.metric.identifier} {summary.metric.description} is over its "
                    f"{summary.budget_milliseconds} ms {self.start_kind} budget or has no samples"
                )
        for run_index, reasons in self.run_failures:
            messages.extend(f"run {run_index}: {reason}" for reason in reasons)
        for check in self.frame_checks:
            messages.extend(f"run {check.run_index}: {reason}" for reason in check.failures)
        return tuple(messages)

    @property
    def passed(self) -> bool:
        return not self.failures


def summarize_metric(metric: StartupMetric, samples: list[float], start_kind: str) -> MetricSummary:
    return MetricSummary(
        metric=metric,
        budget_milliseconds=metric.budget_milliseconds(start_kind),
        samples=tuple(samples),
        median_milliseconds=median(samples) if samples else None,
        ninetieth_percentile_milliseconds=ninetieth_percentile(samples) if samples else None,
    )


def check_frames(
    run_index: int, analysis: FrameAnalysis, paint_milliseconds_after_spawn: float | None, spawn_nanoseconds: int,
    tolerance_milliseconds: float,
) -> RunFrameCheck:
    failures = []
    difference = None
    if not analysis.window_found:
        failures.append("the recording never shows the window")
        return RunFrameCheck(run_index=run_index, splash_difference_milliseconds=None, failures=tuple(failures))
    if analysis.light_frame_count > LIGHT_FRAME_BUDGET:
        failures.append(
            f"DS5: {analysis.light_frame_count} light frames, the largest light share is "
            f"{analysis.maximum_light_share * 100:.1f}%"
        )
    if analysis.splash_first_frame_nanoseconds is None:
        failures.append("the recording shows no frame after the canvas-only frame")
    elif paint_milliseconds_after_spawn is not None:
        splash_milliseconds = (analysis.splash_first_frame_nanoseconds - spawn_nanoseconds) / NANOSECONDS_PER_MILLISECOND
        difference = splash_milliseconds - paint_milliseconds_after_spawn
        if abs(difference) > tolerance_milliseconds:
            failures.append(
                f"DS2 differs from the first non-canvas frame by {difference:.0f} ms, "
                f"more than {tolerance_milliseconds:.0f} ms"
            )
    return RunFrameCheck(run_index=run_index, splash_difference_milliseconds=difference, failures=tuple(failures))


def evaluate_startup(
    results: list[StartupRunResult], start_kind: str, recorded: bool, tolerance_milliseconds: float
) -> StartupEvaluation:
    summaries = []
    for metric in STARTUP_METRICS:
        samples = [
            result.sample.metric_milliseconds[metric.identifier]
            for result in results
            if result.sample is not None and metric.identifier in result.sample.metric_milliseconds
        ]
        summaries.append(summarize_metric(metric, samples, start_kind))
    run_failures = tuple((result.run_index, tuple(result.failures)) for result in results if result.failures)
    frame_checks = []
    if recorded:
        for result in results:
            if result.sample is None:
                continue
            if result.frame_analysis is None:
                frame_checks.append(
                    RunFrameCheck(
                        run_index=result.run_index,
                        splash_difference_milliseconds=None,
                        failures=("the run has no frame analysis",),
                    )
                )
                continue
            frame_checks.append(
                check_frames(
                    result.run_index,
                    result.frame_analysis,
                    result.sample.mark_milliseconds.get(FIRST_CONTENTFUL_PAINT_MARK),
                    result.sample.spawn_nanoseconds,
                    tolerance_milliseconds,
                )
            )
    return StartupEvaluation(
        start_kind=start_kind,
        summaries=tuple(summaries),
        frame_checks=tuple(frame_checks),
        run_failures=run_failures,
    )
