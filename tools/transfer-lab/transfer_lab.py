import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

LAB_DIRECTORY = Path(__file__).resolve().parent
REPOSITORY = LAB_DIRECTORY.parents[1]
INSIDE_VARIABLE = "WDT_TRANSFER_LAB_INSIDE"
DEFAULT_PEER = REPOSITORY / "spikes" / "S3" / "desktop" / "target" / "release" / "s3-peer"
SELFTEST_VIOLATION = "I3"

sys.path.insert(0, str(REPOSITORY / "tools" / "python-support"))
sys.path.insert(0, str(LAB_DIRECTORY))

import lab_capabilities
import lab_processes
import lab_reports
import lab_runner
import lab_scenarios
import lab_toolchain


def foreign_interfaces(network_device_text):
    names = [line.split(":")[0].strip() for line in network_device_text.splitlines()[2:]]
    return [name for name in names if name and name != "lo"]


def refuse_outside_fresh_namespace():
    foreign = foreign_interfaces(Path("/proc/self/net/dev").read_text())
    if foreign:
        raise SystemExit(f"refusing to run: the network namespace is not a fresh one, it holds {foreign}")


def enter_laboratory():
    if os.environ.get(INSIDE_VARIABLE) == "1":
        refuse_outside_fresh_namespace()
        subprocess.run(["mount", "--make-rprivate", "/"], check=True)
        lab_processes.raise_on_termination()
        return
    isolation = ["--net", "--mount"] if os.geteuid() == 0 else ["--user", "--map-root-user", "--net", "--mount"]
    os.environ[INSIDE_VARIABLE] = "1"
    os.execvp("unshare", ["unshare", *isolation, sys.executable, *sys.argv])


def select_scenarios(suite, environment, scenario_identifier=None):
    scenarios = lab_scenarios.load_suite(LAB_DIRECTORY / "scenarios", suite)
    if environment == lab_runner.CI_ENVIRONMENT and suite == "ci":
        scenarios += lab_scenarios.load_suite(LAB_DIRECTORY / "scenarios", "netem")
    if scenario_identifier:
        scenarios = [scenario for scenario in scenarios if scenario["scenarioIdentifier"] == scenario_identifier]
    return scenarios


def run_suite(suite, arguments):
    scenarios = select_scenarios(suite, arguments.environment, arguments.scenario)
    run_identifier = f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}-{os.getpid()}"
    run_directory = Path(arguments.output_directory) / run_identifier
    tools = {"peer": Path(arguments.peer_binary), "toxiproxy": lab_toolchain.fetch_toxiproxy()}
    reports = lab_runner.run_scenarios(scenarios, run_directory, tools, arguments.seed, arguments.pairing, lab_capabilities.HostCapabilities(), arguments.environment)
    lab_reports.write_run(run_directory, run_identifier, reports)
    print((run_directory / "summary.md").read_text())
    print(f"reports: {run_directory}")
    return reports


def command_run(arguments):
    enter_laboratory()
    return lab_reports.exit_code(run_suite(arguments.suite, arguments))


def selftest_outcome(reports):
    problems = [
        f"{report['scenarioIdentifier']} must fail naming {SELFTEST_VIOLATION}, got {report['result']}"
        for report in reports
        if report["result"] != "failed" or report["invariants"].get(SELFTEST_VIOLATION, {}).get("status") != "failed"
    ]
    return problems or (["no selftest scenario ran"] if not reports else [])


def command_selftest(arguments):
    enter_laboratory()
    problems = selftest_outcome(run_suite("selftest", arguments))
    print("selftest failed: " + "; ".join(problems) if problems else f"selftest passed: the disabled-resume run failed and named {SELFTEST_VIOLATION}")
    return 1 if problems else 0


def command_list(arguments):
    for scenario in [item for suite in ("ci", "netem", "selftest") for item in lab_scenarios.load_suite(LAB_DIRECTORY / "scenarios", suite)]:
        print(scenario["scenarioIdentifier"], ",".join(scenario["suites"]))
    return 0


def command_fetch(arguments):
    print(lab_toolchain.fetch_toxiproxy())
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="transfer_lab.py")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("run", command_run), ("selftest", command_selftest)):
        command = commands.add_parser(name)
        command.set_defaults(handler=handler)
        if name == "run":
            command.add_argument("--suite", default="ci")
        command.add_argument("--environment", choices=lab_runner.ENVIRONMENTS, default=lab_runner.LOCAL_ENVIRONMENT)
        command.add_argument("--scenario")
        command.add_argument("--pairing")
        command.add_argument("--seed", type=int)
        command.add_argument("--output-directory", default=str(REPOSITORY / "lab-reports"))
        command.add_argument("--peer-binary", default=str(DEFAULT_PEER))
    commands.add_parser("list").set_defaults(handler=command_list)
    commands.add_parser("fetch-toxiproxy").set_defaults(handler=command_fetch)
    return parser


if __name__ == "__main__":
    arguments = build_parser().parse_args()
    sys.exit(arguments.handler(arguments))
