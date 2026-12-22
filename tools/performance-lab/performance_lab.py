import argparse
import datetime
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "python-support"))

from frame_recorder import FrameRecorder, RecordingSettings
from host_description import describe_host
from startup_evaluation import evaluate_startup
from startup_report import build_report, write_report
from startup_runner import StartupRunner, StartupRunSettings
from x11_display import DisplayQueryError, describe_display

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BINARY = REPOSITORY_ROOT / "desktop" / "target" / "release" / "wdt-desktop"
EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_USAGE = 2


def parse_environment_assignment(text: str) -> tuple[str, str]:
    name, separator, value = text.partition("=")
    if not separator or not name:
        raise argparse.ArgumentTypeError(f"{text} is not NAME=VALUE")
    return name, value


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="performance_lab.py")
    commands = parser.add_subparsers(dest="command", required=True)
    startup = commands.add_parser("desktop-startup", help="measure desktop start against the DS budgets")
    startup.add_argument("--binary", type=Path, default=DEFAULT_BINARY)
    startup.add_argument("--build-description", default="not described")
    startup.add_argument("--runs", type=int, default=20)
    startup.add_argument("--start-kind", choices=["warm", "cold"], default="warm")
    startup.add_argument("--display", required=True)
    startup.add_argument("--environment", type=parse_environment_assignment, action="append", default=[])
    startup.add_argument("--interactive-timeout-seconds", type=float, default=20)
    startup.add_argument("--exit-timeout-seconds", type=float, default=10)
    startup.add_argument("--output-directory", type=Path, required=True)
    startup.add_argument("--report-name", default="desktop-startup")
    startup.add_argument("--trace-directory", type=Path)
    startup.add_argument("--record", action="store_true")
    startup.add_argument("--ffmpeg", default="ffmpeg")
    startup.add_argument("--recording-frames-per-second", type=int, default=60)
    startup.add_argument("--recording-scale-divisor", type=int, default=2)
    startup.add_argument("--splash-tolerance-milliseconds", type=float, default=100)
    return parser


def display_without_screen(display: str) -> str:
    host_and_number, _, _screen = display.partition(".")
    return host_and_number


def is_session_display(display: str, session_display: str | None) -> bool:
    if not session_display:
        return False
    return display_without_screen(display) == display_without_screen(session_display)


def describe_binary(binary: Path, build_description: str) -> dict:
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    return {
        "path": str(binary),
        "description": build_description,
        "sizeBytes": binary.stat().st_size,
        "sha256": digest,
    }


def run_desktop_startup(arguments: argparse.Namespace) -> int:
    if arguments.runs < 1:
        print("--runs must be at least 1", file=sys.stderr)
        return EXIT_USAGE
    if not arguments.binary.is_file():
        print(f"the binary {arguments.binary} does not exist", file=sys.stderr)
        return EXIT_USAGE
    if is_session_display(arguments.display, os.environ.get("DISPLAY")):
        print(
            f"the display {arguments.display} is this session's own display: start a spare X server such as "
            "Xephyr and pass it, so the window never opens on a desktop in use",
            file=sys.stderr,
        )
        return EXIT_USAGE
    extra_environment = dict(arguments.environment)
    if arguments.record:
        extra_environment["GDK_BACKEND"] = "x11"
    recorder_factory = None
    if arguments.record:
        try:
            screen = describe_display(arguments.display)
        except DisplayQueryError as failure:
            print(f"the display cannot be recorded: {failure}", file=sys.stderr)
            return EXIT_USAGE
        recording_settings = RecordingSettings(
            ffmpeg_path=arguments.ffmpeg,
            display=arguments.display,
            screen_width=screen.width,
            screen_height=screen.height,
            frames_per_second=arguments.recording_frames_per_second,
            scale_divisor=arguments.recording_scale_divisor,
        )
        recorder_factory = lambda: FrameRecorder(recording_settings)
    run_settings = StartupRunSettings(
        binary_path=arguments.binary,
        display=arguments.display,
        extra_environment=extra_environment,
        interactive_timeout_seconds=arguments.interactive_timeout_seconds,
        exit_timeout_seconds=arguments.exit_timeout_seconds,
        trace_directory=arguments.trace_directory,
    )
    runner = StartupRunner(run_settings, recorder_factory)
    started_at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    results = []
    for run_index in range(1, arguments.runs + 1):
        result = runner.run_once(run_index)
        results.append(result)
        print(f"run {run_index}/{arguments.runs}: {'failed: ' + '; '.join(result.failures) if result.failures else 'ok'}")
    evaluation = evaluate_startup(
        results, arguments.start_kind, arguments.record, arguments.splash_tolerance_milliseconds
    )
    report = build_report(
        started_at=started_at,
        binary_description=describe_binary(arguments.binary, arguments.build_description),
        run_settings={
            "runs": arguments.runs,
            "recording": arguments.record,
            "recordingFramesPerSecond": arguments.recording_frames_per_second if arguments.record else None,
            "splashToleranceMilliseconds": arguments.splash_tolerance_milliseconds if arguments.record else None,
            "extraEnvironment": [f"{name}={value}" for name, value in sorted(extra_environment.items())],
        },
        host=describe_host(arguments.display, extra_environment.get("GDK_BACKEND")),
        results=results,
        evaluation=evaluation,
    )
    json_path, markdown_path = write_report(report, arguments.output_directory, arguments.report_name)
    print(f"report: {json_path} and {markdown_path}")
    for failure in evaluation.failures:
        print(f"FAIL {failure}")
    print("verdict:", report["verdict"])
    return EXIT_PASSED if evaluation.passed else EXIT_FAILED


def main(argument_list: list[str] | None = None) -> int:
    arguments = build_argument_parser().parse_args(argument_list)
    if arguments.command == "desktop-startup":
        return run_desktop_startup(arguments)
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
