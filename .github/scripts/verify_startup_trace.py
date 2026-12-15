import argparse
import os
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

PERFORMANCE_LAB_DIRECTORY = Path(__file__).resolve().parents[2] / "tools" / "performance-lab"
sys.path.insert(0, str(PERFORMANCE_LAB_DIRECTORY))

from startup_trace import StartupTrace, StartupTraceError

TRACE_VARIABLE = "WDT_STARTUP_TRACE"
FIRST_CONTENTFUL_PAINT_MARK = "firstContentfulPaint"
POLL_INTERVAL_SECONDS = 0.1
EXIT_CODE_SUCCESS = 0
EXIT_CODE_FAILURE = 1


@dataclass(frozen=True, kw_only=True)
class VerificationSettings:
    application_command: tuple[str, ...]
    trace_path: Path
    timeout_seconds: float
    settle_seconds: float
    exit_timeout_seconds: float = 20.0


def read_trace(trace_path: Path) -> StartupTrace | None:
    try:
        return StartupTrace.parse(trace_path.read_text(encoding="utf-8"))
    except (OSError, StartupTraceError):
        return None


def judge_trace(trace: StartupTrace | None) -> list[str]:
    if trace is None:
        return ["the application wrote no readable startup trace"]
    failures = []
    if not trace.has_mark(FIRST_CONTENTFUL_PAINT_MARK):
        failures.append(f"the trace has no {FIRST_CONTENTFUL_PAINT_MARK} mark; marks seen: {', '.join(trace.mark_names())}")
    for violation in trace.violations():
        failures.append(
            f"content security policy violation: directive {violation.violated_directive}, resource {violation.blocked_resource}"
        )
    return failures


def wait_until(condition, timeout_seconds: float) -> bool:
    never_set = threading.Event()
    remaining_seconds = timeout_seconds
    while True:
        if condition():
            return True
        if remaining_seconds <= 0:
            return False
        step_seconds = min(POLL_INTERVAL_SECONDS, remaining_seconds)
        never_set.wait(step_seconds)
        remaining_seconds -= step_seconds


def stop_process_tree(process: subprocess.Popen, exit_timeout_seconds: float) -> None:
    if process.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, capture_output=True)
        else:
            process.terminate()
    try:
        process.wait(timeout=exit_timeout_seconds)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def run_and_verify(settings: VerificationSettings) -> list[str]:
    settings.trace_path.unlink(missing_ok=True)
    environment = dict(os.environ)
    environment[TRACE_VARIABLE] = str(settings.trace_path)
    process = subprocess.Popen(
        list(settings.application_command),
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        paint_reached = wait_until(
            lambda: _has_first_contentful_paint(settings.trace_path) or process.poll() is not None,
            settings.timeout_seconds,
        )
        if paint_reached and process.poll() is None:
            wait_until(lambda: process.poll() is not None, settings.settle_seconds)
    finally:
        stop_process_tree(process, settings.exit_timeout_seconds)
    return judge_trace(read_trace(settings.trace_path))


def _has_first_contentful_paint(trace_path: Path) -> bool:
    trace = read_trace(trace_path)
    return trace is not None and trace.has_mark(FIRST_CONTENTFUL_PAINT_MARK)


def parse_arguments(arguments: list[str]) -> VerificationSettings:
    parser = argparse.ArgumentParser(description="Start the desktop application once and verify its startup trace.")
    parser.add_argument("--timeout-seconds", type=float, default=120.0)
    parser.add_argument("--settle-seconds", type=float, default=3.0)
    parser.add_argument("--trace-path", type=Path, default=None)
    parser.add_argument("application_command", nargs=argparse.REMAINDER)
    parsed = parser.parse_args(arguments)
    command = parsed.application_command
    if command[:1] == ["--"]:
        command = command[1:]
    if not command:
        parser.error("the application command is missing")
    trace_path = parsed.trace_path or Path(tempfile.mkdtemp(prefix="wdt-startup-verification-")) / "startup-trace.jsonl"
    return VerificationSettings(
        application_command=tuple(command),
        trace_path=trace_path,
        timeout_seconds=parsed.timeout_seconds,
        settle_seconds=parsed.settle_seconds,
    )


def main(arguments: list[str]) -> int:
    settings = parse_arguments(arguments)
    failures = run_and_verify(settings)
    trace = read_trace(settings.trace_path)
    if trace is not None:
        print(f"startup trace marks: {', '.join(trace.mark_names())}")
    if not failures:
        print("startup verification passed: first contentful paint reported, no policy violation")
        return EXIT_CODE_SUCCESS
    for failure in failures:
        print(f"startup verification failed: {failure}", file=sys.stderr)
    return EXIT_CODE_FAILURE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
