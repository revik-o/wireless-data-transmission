import subprocess
import sys
import unittest
from unittest import mock

from process_stopping import stop_process

CHILD_THAT_WAITS = "import time; print('ready', flush=True); time.sleep(60)"
CHILD_THAT_IGNORES_TERMINATION = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(60)"


def start_child(source: str) -> subprocess.Popen:
    process = subprocess.Popen([sys.executable, "-c", source], stdout=subprocess.PIPE, text=True)
    process.stdout.readline()
    return process


@unittest.skipIf(sys.platform == "win32", "the child ignores SIGTERM, which Windows cannot send")
class StopProcessTest(unittest.TestCase):
    def test_terminates_a_running_process(self):
        process = start_child(CHILD_THAT_WAITS)
        self.addCleanup(process.stdout.close)

        stop_process(process, exit_timeout_seconds=10)

        self.assertIsNotNone(process.poll())

    def test_kills_a_process_that_ignores_termination_after_the_timeout(self):
        process = start_child(CHILD_THAT_IGNORES_TERMINATION)
        self.addCleanup(process.stdout.close)

        stop_process(process, exit_timeout_seconds=0.2)

        self.assertIsNotNone(process.poll())

    def test_accepts_a_process_that_has_already_exited(self):
        process = subprocess.Popen([sys.executable, "-c", "pass"])
        process.wait()

        stop_process(process, exit_timeout_seconds=1)

        self.assertEqual(process.returncode, 0)


class StopProcessOnWindowsTest(unittest.TestCase):
    def test_asks_taskkill_to_end_the_whole_process_tree(self):
        process = mock.Mock(pid=4242)
        process.poll.return_value = None

        with mock.patch("sys.platform", "win32"), mock.patch("subprocess.run") as run:
            stop_process(process, exit_timeout_seconds=1)

        run.assert_called_once_with(["taskkill", "/PID", "4242", "/T", "/F"], check=False, capture_output=True)
        process.terminate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
