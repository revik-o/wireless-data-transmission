from dataclasses import dataclass

from host_platform import LINUX_PLATFORM
from startup_metrics import NANOSECONDS_PER_MILLISECOND, STARTUP_METRICS, WINDOW_SHOWN_MARK
from startup_trace import StartupTrace


@dataclass(frozen=True, kw_only=True)
class StartupSample:
    spawn_nanoseconds: int
    mark_milliseconds: dict[str, float]
    metric_milliseconds: dict[str, float]
    violation_descriptions: tuple[str, ...]
    missing_marks: tuple[str, ...]
    platform: str
    end_marks: dict[str, str]
    window_revealed_by: str | None = None
    window_shown_without_reason: bool = False

    @staticmethod
    def from_trace(trace: StartupTrace, spawn_nanoseconds: int, platform: str) -> "StartupSample":
        mark_milliseconds = {}
        for mark in trace.mark_names():
            first = trace.first_nanoseconds(mark)
            mark_milliseconds[mark] = (first - spawn_nanoseconds) / NANOSECONDS_PER_MILLISECOND
        metric_milliseconds = {}
        end_marks = {}
        missing_marks = []
        for metric in STARTUP_METRICS:
            end_mark = metric.end_mark(platform)
            end_marks[metric.identifier] = end_mark
            if end_mark in mark_milliseconds:
                metric_milliseconds[metric.identifier] = mark_milliseconds[end_mark]
            else:
                missing_marks.append(end_mark)
        shown_entry = trace.first_entry(WINDOW_SHOWN_MARK)
        window_revealed_by = shown_entry.revealed_by if shown_entry is not None else None
        window_shown_without_reason = (
            platform == LINUX_PLATFORM and shown_entry is not None and window_revealed_by is None
        )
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
            platform=platform,
            end_marks=end_marks,
            window_revealed_by=window_revealed_by,
            window_shown_without_reason=window_shown_without_reason,
        )

    def failure_reasons(self) -> tuple[str, ...]:
        reasons = [f"the trace has no {mark} mark" for mark in self.missing_marks]
        if self.window_shown_without_reason:
            reasons.append(f"the {WINDOW_SHOWN_MARK} mark has no revealedBy field")
        reasons.extend(f"content security policy violation: {description}" for description in self.violation_descriptions)
        return tuple(reasons)
