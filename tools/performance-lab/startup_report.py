import json
from pathlib import Path

from startup_evaluation import StartupEvaluation
from startup_metrics import NANOSECONDS_PER_MILLISECOND
from startup_runner import StartupRunResult

SCHEMA_VERSION = 1


def round_milliseconds(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def build_report(
    *,
    started_at: str,
    binary_description: dict,
    run_settings: dict,
    host: dict,
    results: list[StartupRunResult],
    evaluation: StartupEvaluation,
) -> dict:
    metrics = {}
    for summary in evaluation.summaries:
        metrics[summary.metric.identifier] = {
            "description": summary.metric.description,
            "endMark": _end_mark(summary.metric, results),
            "budgetMilliseconds": summary.budget_milliseconds,
            "medianMilliseconds": round_milliseconds(summary.median_milliseconds),
            "ninetiethPercentileMilliseconds": round_milliseconds(summary.ninetieth_percentile_milliseconds),
            "minimumMilliseconds": round_milliseconds(min(summary.samples)) if summary.samples else None,
            "maximumMilliseconds": round_milliseconds(max(summary.samples)) if summary.samples else None,
            "sampleCount": len(summary.samples),
            "withinBudget": summary.within_budget,
        }
    checks_by_run = {check.run_index: check for check in evaluation.frame_checks}
    runs = []
    for result in results:
        run = {
            "runIndex": result.run_index,
            "failures": list(result.failures),
            "metricMilliseconds": {
                identifier: round_milliseconds(value)
                for identifier, value in (result.sample.metric_milliseconds if result.sample else {}).items()
            },
            "windowRevealedBy": result.sample.window_revealed_by if result.sample else None,
            "markMilliseconds": {
                mark: round_milliseconds(value)
                for mark, value in (result.sample.mark_milliseconds if result.sample else {}).items()
            },
        }
        if result.frame_analysis is not None:
            analysis = result.frame_analysis
            spawn = result.sample.spawn_nanoseconds if result.sample else 0
            run["recording"] = {
                "windowFound": analysis.window_found,
                "windowFirstFrameMilliseconds": _after_spawn(analysis.window_first_frame_nanoseconds, spawn),
                "firstNonCanvasFrameMilliseconds": _after_spawn(analysis.splash_first_frame_nanoseconds, spawn),
                "firstNonCanvasFrameMinusDS2Milliseconds": round_milliseconds(
                    checks_by_run[result.run_index].splash_difference_milliseconds
                )
                if result.run_index in checks_by_run
                else None,
                "examinedFrameCount": analysis.examined_frame_count,
                "lightFrameCount": analysis.light_frame_count,
                "largestLightSharePercent": round(analysis.maximum_light_share * 100, 2),
            }
        runs.append(run)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "measurement": "desktopStartup",
        "startedAt": started_at,
        "startKind": evaluation.start_kind,
        "verdict": "pass" if evaluation.passed else "fail",
        "failures": list(evaluation.failures),
        "binary": binary_description,
        "settings": run_settings,
        "host": host,
        "platform": _platform(results),
        "metrics": metrics,
        "runs": runs,
    }


def _first_sample(results: list[StartupRunResult]):
    return next((result.sample for result in results if result.sample is not None), None)


def _end_mark(metric, results: list[StartupRunResult]) -> str:
    sample = _first_sample(results)
    if sample is None:
        return metric.mark
    return sample.end_marks.get(metric.identifier, metric.mark)


def _platform(results: list[StartupRunResult]) -> str | None:
    sample = _first_sample(results)
    return None if sample is None else sample.platform


def _after_spawn(nanoseconds: int | None, spawn_nanoseconds: int) -> float | None:
    if nanoseconds is None:
        return None
    return round_milliseconds((nanoseconds - spawn_nanoseconds) / NANOSECONDS_PER_MILLISECOND)


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines


def _format(value: float | None) -> str:
    return "none" if value is None else f"{value:.0f}"


def _build_section(report: dict) -> list[str]:
    settings = report["settings"]
    extra_environment = "`" + " ".join(settings["extraEnvironment"]) + "`" if settings["extraEnvironment"] else "none"
    return ["## Build and settings", ""] + _table(
        ["Item", "Value"],
        [
            ["Build", report["binary"]["description"]],
            ["Binary", f"`{report['binary']['path']}`"],
            ["Binary size", f"{report['binary']['sizeBytes']} bytes"],
            ["Binary SHA-256", f"`{report['binary']['sha256']}`"],
            ["Platform", _platform_text(report)],
            ["DS1 end mark", f"`{report['metrics']['DS1']['endMark']}`"],
            ["Runs", str(settings["runs"])],
            ["Recording", "yes" if settings["recording"] else "no"],
            ["Extra environment", extra_environment],
        ],
    )


def _platform_text(report: dict) -> str:
    return report["platform"] or "unknown"


def _host_section(report: dict) -> list[str]:
    host = report["host"]
    display = ", ".join(f"{name} {value}" for name, value in host["displayServer"].items())
    return ["## Host", ""] + _table(
        ["Item", "Value"],
        [
            ["CPU", f"{host['cpuModel']}, {host['logicalCoreCount']} logical cores"],
            ["Memory", f"{host['memoryMebibytes']} MiB"],
            ["Operating system", f"{host['operatingSystem']}, kernel {host['kernel']}"],
            ["Display server", display],
            ["WebView", host["webView"]],
        ],
    )


def _results_section(report: dict) -> list[str]:
    rows = [
        [
            identifier,
            metric["description"],
            str(metric["budgetMilliseconds"]),
            _format(metric["medianMilliseconds"]),
            _format(metric["ninetiethPercentileMilliseconds"]),
            _format(metric["minimumMilliseconds"]),
            _format(metric["maximumMilliseconds"]),
            "within" if metric["withinBudget"] else "over",
        ]
        for identifier, metric in report["metrics"].items()
    ]
    headers = ["Id", "Metric", "Budget", "Median", "90th percentile", "Minimum", "Maximum", "Budget check"]
    return ["## Results in milliseconds", ""] + _table(headers, rows)


def _runs_section(report: dict) -> list[str]:
    rows = [
        [str(run["runIndex"])]
        + [_format(run["metricMilliseconds"].get(identifier)) for identifier in report["metrics"]]
        + ["; ".join(run["failures"]) or "none"]
        for run in report["runs"]
    ]
    return ["## Runs", ""] + _table(["Run"] + list(report["metrics"]) + ["Failures"], rows)


def _recording_section(report: dict) -> list[str]:
    recorded_runs = [run for run in report["runs"] if "recording" in run]
    if not recorded_runs:
        return []
    rows = []
    for run in recorded_runs:
        recording = run["recording"]
        rows.append(
            [
                str(run["runIndex"]),
                _format(recording["windowFirstFrameMilliseconds"]),
                _format(recording["firstNonCanvasFrameMilliseconds"]),
                _format(recording["firstNonCanvasFrameMinusDS2Milliseconds"]),
                str(recording["examinedFrameCount"]),
                str(recording["lightFrameCount"]),
                str(recording["largestLightSharePercent"]),
            ]
        )
    headers = [
        "Run",
        "First window frame",
        "First non-canvas frame",
        "Frame minus DS2",
        "Frames examined",
        "Light frames",
        "Largest light share %",
    ]
    return ["## Recording (DS5 and the DS2 cross-check)", ""] + _table(headers, rows)


def _failures_section(report: dict) -> list[str]:
    return ["## Failures", ""] + ([f"- {failure}" for failure in report["failures"]] or ["None."])


def render_markdown(report: dict) -> str:
    lines = [
        f"# Desktop startup: {report['startKind']} start, {report['verdict']}",
        "",
        f"Started at {report['startedAt']}. Times run from a CLOCK_MONOTONIC reading just before the process is spawned.",
    ]
    sections = [
        _build_section(report),
        _host_section(report),
        _results_section(report),
        _runs_section(report),
        _recording_section(report),
        _failures_section(report),
    ]
    for section in sections:
        if section:
            lines.extend([""] + section)
    lines.append("")
    return "\n".join(lines)


def write_report(report: dict, output_directory: Path, report_name: str) -> tuple[Path, Path]:
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path = output_directory / f"{report_name}.json"
    markdown_path = output_directory / f"{report_name}.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, markdown_path
