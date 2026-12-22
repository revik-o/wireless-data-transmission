import os
import stat
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from frame_recorder import RecordingError
from startup_metrics import STARTUP_METRICS
from startup_platform import current_platform
from startup_runner import StartupRunner, StartupRunSettings

STUB_SOURCE = """#!{interpreter}
import os, pathlib, time
pathlib.Path(os.environ["STUB_PROCESS_FILE"]).write_text(str(os.getpid()))
pathlib.Path(os.environ["WDT_STARTUP_TRACE"]).write_text(
    '{{"mark":"mainInterfaceInteractive","monotonicNanoseconds":1}}\\n'
)
time.sleep(60)
"""


class RaisingRecorder:
    frame_width = 10
    frame_height = 10

    def __init__(self, raises_in: str):
        self.raises_in = raises_in
        self.stop_calls = 0

    def start(self, first_frame_timeout_seconds: float) -> None:
        pass

    def wait_until_recorded(self, monotonic_nanoseconds: int, timeout_seconds: float) -> bool:
        if self.raises_in == "wait_until_recorded":
            raise KeyboardInterrupt()
        return True

    def stop(self) -> list:
        self.stop_calls += 1
        if self.raises_in == "stop":
            raise RuntimeError("stop failed")
        return []


def process_is_alive(process_identifier: int) -> bool:
    try:
        os.kill(process_identifier, 0)
    except ProcessLookupError:
        return False
    return True


class StartupRunnerTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.stub = self.root / "stub-application"
        self.stub.write_text(STUB_SOURCE.format(interpreter=sys.executable), encoding="utf-8")
        self.stub.chmod(self.stub.stat().st_mode | stat.S_IXUSR)
        self.process_file = self.root / "process-identifier"

    def runner_with(self, recorder, binary: Path | None = None) -> StartupRunner:
        settings = StartupRunSettings(
            binary_path=binary or self.stub,
            display=":99",
            extra_environment={"STUB_PROCESS_FILE": str(self.process_file)},
            interactive_timeout_seconds=10,
            exit_timeout_seconds=5,
            trace_directory=None,
        )
        return StartupRunner(settings, (lambda: recorder) if recorder is not None else None)

    def test_an_unsupported_platform_fails_before_the_application_is_started(self):
        with mock.patch("sys.platform", "darwin"):
            with self.assertRaisesRegex(ValueError, "darwin"):
                self.runner_with(None)

        self.assertFalse(self.process_file.exists())

    def test_the_application_is_stopped_when_waiting_for_the_recording_raises(self):
        recorder = RaisingRecorder("wait_until_recorded")

        with self.assertRaises(KeyboardInterrupt):
            self.runner_with(recorder).run_once(1)

        self.assertFalse(process_is_alive(int(self.process_file.read_text())))
        self.assertGreaterEqual(recorder.stop_calls, 1)

    def test_the_application_is_stopped_when_stopping_the_recorder_raises(self):
        recorder = RaisingRecorder("stop")

        with self.assertRaises(RuntimeError):
            self.runner_with(recorder).run_once(1)

        self.assertFalse(process_is_alive(int(self.process_file.read_text())))

    def test_a_recording_that_cannot_be_paired_fails_the_run_and_stops_the_application(self):
        class MismatchedRecorder(RaisingRecorder):
            def stop(self) -> list:
                self.stop_calls += 1
                if self.stop_calls == 1:
                    raise RecordingError("the recording has 60 frames but 50 timestamps")
                return []

        result = self.runner_with(MismatchedRecorder("none")).run_once(1)

        self.assertTrue(any("60 frames but 50 timestamps" in failure for failure in result.failures))
        self.assertFalse(process_is_alive(int(self.process_file.read_text())))

    def test_the_recorder_is_stopped_when_the_application_cannot_be_started(self):
        recorder = RaisingRecorder("none")

        result = self.runner_with(recorder, binary=self.root / "missing-binary").run_once(1)

        self.assertEqual(recorder.stop_calls, 1)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("could not be started", result.failures[0])

    def test_a_run_without_recording_reads_the_trace_and_stops_the_application(self):
        result = self.runner_with(None).run_once(1)

        self.assertIsNotNone(result.sample)
        self.assertFalse(process_is_alive(int(self.process_file.read_text())))
        self.assertTrue(any(STARTUP_METRICS[0].end_mark(current_platform()) in failure for failure in result.failures))


if __name__ == "__main__":
    unittest.main()
