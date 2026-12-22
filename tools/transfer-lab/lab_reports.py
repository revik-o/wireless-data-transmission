import json
from pathlib import Path

PASSED, FAILED, SKIPPED, ERROR = "passed", "failed", "skipped", "error"


def decide_result(invariants, trace_problems):
    failed = [name for name, outcome in invariants.items() if outcome["status"] == "failed"]
    return FAILED if failed or trace_problems else PASSED


def scenario_report(scenario, pairing, seed, result, invariants=None, **details):
    return {
        "scenarioIdentifier": scenario["scenarioIdentifier"],
        "pairing": pairing,
        "seed": seed,
        "result": result,
        "invariants": invariants or {},
        **details,
    }


def skipped_report(scenario, pairing, seed, reason):
    return scenario_report(scenario, pairing, seed, SKIPPED, reason=reason)


def invariant_cell(report):
    cells = [f"{name} {outcome['status']}" + (f" ({outcome['scope']})" if "scope" in outcome else "") for name, outcome in report["invariants"].items()]
    return ", ".join(cells) or report.get("reason", "")


def markdown_summary(run_identifier, reports):
    lines = [f"# Reliability run {run_identifier}", "", "| Scenario | Pairing | Seed | Result | Invariants or reason | Seconds |", "|---|---|---|---|---|---|"]
    for report in reports:
        seconds = report.get("timings", {}).get("totalSeconds", "")
        lines.append(f"| {report['scenarioIdentifier']} | {report['pairing']} | {report['seed']} | {report['result']} | {invariant_cell(report)} | {seconds} |")
    for report in reports:
        problems = [f"{name}: {outcome['detail']}" for name, outcome in report["invariants"].items() if outcome["status"] == "failed"]
        problems += report.get("traceProblems", [])
        if problems:
            lines += ["", f"## {report['scenarioIdentifier']} {report['pairing']} seed {report['seed']}", *[f"- {problem}" for problem in problems]]
            lines.append(f"- traces: {', '.join(report.get('tracePaths', []))}")
    return "\n".join(lines) + "\n"


def write_run(run_directory, run_identifier, reports):
    directory = Path(run_directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "report.json").write_text(json.dumps({"runIdentifier": run_identifier, "scenarios": reports}, indent=2) + "\n")
    (directory / "summary.md").write_text(markdown_summary(run_identifier, reports))
    return directory


def exit_code(reports):
    return 1 if any(report["result"] in (FAILED, ERROR) for report in reports) else 0
