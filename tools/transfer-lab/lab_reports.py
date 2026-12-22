import json
from pathlib import Path

PASSED, FAILED, SKIPPED, ERROR = "passed", "failed", "skipped", "error"
EXPECTED_FAILURE, UNEXPECTED_PASS, LOCAL_ONLY = "expectedFailure", "unexpectedPass", "localOnly"
FAILING_RESULTS = (FAILED, ERROR, UNEXPECTED_PASS)


def held_pending_invariants(invariants, pending_invariants):
    return [name for name in pending_invariants if invariants.get(name, {}).get("status") != "failed"]


def decide_result(invariants, trace_problems, pending_invariants=(), run_problems=()):
    failed = {name for name, outcome in invariants.items() if outcome["status"] == "failed"}
    pending = set(pending_invariants)
    if trace_problems or run_problems or failed - pending:
        return FAILED
    if failed:
        return EXPECTED_FAILURE
    return UNEXPECTED_PASS if pending else PASSED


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


def pending_cell(report):
    return "; ".join(f"{pending['invariant']} pending: {pending['reason']}" for pending in report.get("pendingProductionEngine", []))


def local_only_report(scenario, pairing, seed, reason):
    return scenario_report(scenario, pairing, seed, LOCAL_ONLY, reason=reason)


def invariant_cell(report):
    cells = [f"{name} {outcome['status']}" + (f" ({outcome['scope']})" if "scope" in outcome else "") for name, outcome in report["invariants"].items()]
    text = ", ".join(cells) or report.get("reason", "")
    return f"{text}; {pending_cell(report)}" if report.get("pendingProductionEngine") else text


def markdown_summary(run_identifier, reports):
    lines = [f"# Reliability run {run_identifier}", "", "| Scenario | Pairing | Seed | Result | Invariants or reason | Seconds |", "|---|---|---|---|---|---|"]
    for report in reports:
        seconds = report.get("timings", {}).get("totalSeconds", "")
        lines.append(f"| {report['scenarioIdentifier']} | {report['pairing']} | {report['seed']} | {report['result']} | {invariant_cell(report)} | {seconds} |")
    for report in reports:
        problems = [f"{name}: {outcome['detail']}" for name, outcome in report["invariants"].items() if outcome["status"] == "failed"]
        problems += report.get("traceProblems", [])
        problems += report.get("runProblems", [])
        problems += [f"pending marker for {name} now holds: remove it" for name in report.get("pendingHeld", []) if report["result"] == EXPECTED_FAILURE]
        if report["result"] == UNEXPECTED_PASS:
            problems.append("every pendingProductionEngine invariant held: remove the marker from the scenario")
        if problems:
            lines += ["", f"## {report['scenarioIdentifier']} {report['pairing']} seed {report['seed']}", *[f"- {problem}" for problem in problems]]
            lines.append(f"- traces: {', '.join(report.get('tracePaths', []))}")
    unseeded = [report for report in reports if report.get("netemSeeded") is False]
    if unseeded:
        lines += ["", "## Netem without a seed", *[f"- {report['scenarioIdentifier']} {report['pairing']} seed {report['seed']}: {report['netemSeedReason']}" for report in unseeded]]
    return "\n".join(lines) + "\n"


def write_run(run_directory, run_identifier, reports):
    directory = Path(run_directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "report.json").write_text(json.dumps({"runIdentifier": run_identifier, "scenarios": reports}, indent=2) + "\n")
    (directory / "summary.md").write_text(markdown_summary(run_identifier, reports))
    return directory


def exit_code(reports):
    return 1 if any(report["result"] in FAILING_RESULTS for report in reports) else 0
