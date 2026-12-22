import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from frame_analysis import FrameAnalysis, analyse_frames
from frame_recorder import RecordingError
from startup_metrics import FADE_MILLISECONDS, MAIN_INTERFACE_INTERACTIVE_MARK, NANOSECONDS_PER_MILLISECOND
from startup_platform import current_platform
from startup_sample import StartupSample
from startup_trace import StartupTrace, StartupTraceError

STATE_POLL_SECONDS = 0.01


@dataclass(frozen=True, kw_only=True)
class StartupRunSettings:
    binary_path: Path
    display: str
    extra_environment: dict[str, str]
    interactive_timeout_seconds: float
    exit_timeout_seconds: float
    trace_directory: Path | None


@dataclass(kw_only=True)
class StartupRunResult:
    run_index: int
    sample: StartupSample | None
    frame_analysis: FrameAnalysis | None
    failures: list[str] = field(default_factory=list)


def wait_for_state(condition, timeout_seconds: float) -> bool:
    deadline = time.monotonic() + timeout_seconds
    never_set = threading.Event()
    while True:
        if condition():
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        never_set.wait(min(STATE_POLL_SECONDS, remaining))


def read_trace(path: Path) -> StartupTrace | None:
    try:
        return StartupTrace.parse(path.read_text(encoding="utf-8"))
    except (OSError, StartupTraceError):
        return None


class StartupRunner:
    def __init__(self, settings: StartupRunSettings, recorder_factory=None):
        self._settings = settings
        self._platform = current_platform()
        self._recorder_factory = recorder_factory

    def run_once(self, run_index: int) -> StartupRunResult:
        working_directory = Path(tempfile.mkdtemp(prefix="wdt-performance-lab-"))
        try:
            return self._run_in(working_directory, run_index)
        finally:
            shutil.rmtree(working_directory, ignore_errors=True)

    def _run_in(self, working_directory: Path, run_index: int) -> StartupRunResult:
        trace_path = working_directory / "startup-trace.jsonl"
        result = StartupRunResult(run_index=run_index, sample=None, frame_analysis=None)
        recorder = self._start_recorder(result)
        if self._recorder_factory is not None and recorder is None:
            return result
        spawn_nanoseconds = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        try:
            process = self._spawn(working_directory, trace_path)
        except OSError as failure:
            self._release_recorder(recorder)
            result.failures.append(f"the application could not be started: {failure}")
            return result
        frames = None
        interactive = False
        try:
            try:
                interactive = wait_for_state(
                    lambda: self._interactive_reached(trace_path, process), self._settings.interactive_timeout_seconds
                )
                frames = self._finish_recording(recorder, trace_path)
            except RecordingError as failure:
                result.failures.append(f"the recording failed: {failure}")
            finally:
                self._release_recorder(recorder)
        finally:
            self._stop_process(process)
        trace = read_trace(trace_path)
        if trace is None:
            result.failures.append("the application wrote no readable startup trace")
            return result
        if not interactive:
            result.failures.append(f"{MAIN_INTERFACE_INTERACTIVE_MARK} was not reached before the timeout")
        result.sample = StartupSample.from_trace(trace, spawn_nanoseconds, self._platform)
        result.failures.extend(result.sample.failure_reasons())
        self._keep_trace(trace_path, run_index)
        interactive_nanoseconds = trace.first_nanoseconds(MAIN_INTERFACE_INTERACTIVE_MARK)
        if frames is not None and interactive_nanoseconds is not None:
            result.frame_analysis = analyse_frames(
                frames, recorder.frame_width, recorder.frame_height, interactive_nanoseconds
            )
        return result

    def _start_recorder(self, result: StartupRunResult):
        if self._recorder_factory is None:
            return None
        recorder = self._recorder_factory()
        try:
            recorder.start(first_frame_timeout_seconds=10)
        except RecordingError as failure:
            result.failures.append(f"recording failed to start: {failure}")
            return None
        return recorder

    def _spawn(self, working_directory: Path, trace_path: Path) -> subprocess.Popen:
        configuration_home = working_directory / "configuration-home"
        configuration_home.mkdir()
        environment = dict(os.environ)
        environment.update(self._settings.extra_environment)
        environment["DISPLAY"] = self._settings.display
        environment["XDG_CONFIG_HOME"] = str(configuration_home)
        environment["WDT_STARTUP_TRACE"] = str(trace_path)
        return subprocess.Popen(
            [str(self._settings.binary_path)],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def _release_recorder(self, recorder) -> None:
        if recorder is None:
            return
        try:
            recorder.stop()
        except Exception:
            pass

    def _interactive_reached(self, trace_path: Path, process: subprocess.Popen) -> bool:
        trace = read_trace(trace_path)
        if trace is not None and trace.has_mark(MAIN_INTERFACE_INTERACTIVE_MARK):
            return True
        return process.poll() is not None

    def _finish_recording(self, recorder, trace_path: Path):
        if recorder is None:
            return None
        trace = read_trace(trace_path)
        interactive_nanoseconds = trace.first_nanoseconds(MAIN_INTERFACE_INTERACTIVE_MARK) if trace else None
        if interactive_nanoseconds is not None:
            recorder.wait_until_recorded(
                interactive_nanoseconds + (FADE_MILLISECONDS + 100) * NANOSECONDS_PER_MILLISECOND,
                timeout_seconds=5,
            )
        return recorder.stop()

    def _stop_process(self, process: subprocess.Popen) -> None:
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
        try:
            process.wait(timeout=self._settings.exit_timeout_seconds)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    def _keep_trace(self, trace_path: Path, run_index: int) -> None:
        directory = self._settings.trace_directory
        if directory is None:
            return
        directory.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(trace_path, directory / f"run-{run_index:02d}.jsonl")
