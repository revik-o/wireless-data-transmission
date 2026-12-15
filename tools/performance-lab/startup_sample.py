from dataclasses import dataclass

from startup_metrics import NANOSECONDS_PER_MILLISECOND, STARTUP_METRICS
from startup_trace import StartupTrace


@dataclass(frozen=True, kw_only=True)
class StartupSample:
    spawn_nanoseconds: int
    mark_milliseconds: dict[str, float]
    metric_milliseconds: dict[str, float]
    violation_descriptions: tuple[str, ...]
    missing_marks: tuple[str, ...]

    @staticmethod
    def from_trace(trace: StartupTrace, spawn_nanoseconds: int) -> "StartupSample":
        mark_milliseconds = {}
        for mark in trace.mark_names():
            first = trace.first_nanoseconds(mark)
            mark_milliseconds[mark] = (first - spawn_nanoseconds) / NANOSECONDS_PER_MILLISECOND
        metric_milliseconds = {}
        missing_marks = []
        for metric in STARTUP_METRICS:
            if metric.mark in mark_milliseconds:
                metric_milliseconds[metric.identifier] = mark_milliseconds[metric.mark]
            else:
                missing_marks.append(metric.mark)
        violation_descriptions = tuple(
            f"{entry.violated_directive or 'unknown directive'} blocked {entry.blocked_resource or 'unknown resource'}"
            for entry in trace.violations()
        )
        return StartupSample(
            spawn_nanoseconds=spawn_nanoseconds,
            mark_milliseconds=mark_milliseconds,
            metric_milliseconds=metric_milliseconds,
            violation_descriptions=violation_descriptions,
            missing_marks=tuple(missing_marks),
        )

    def failure_reasons(self) -> tuple[str, ...]:
        reasons = [f"the trace has no {mark} mark" for mark in self.missing_marks]
        reasons.extend(f"content security policy violation: {description}" for description in self.violation_descriptions)
        return tuple(reasons)
