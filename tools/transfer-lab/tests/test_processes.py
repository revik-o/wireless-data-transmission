import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from condition_waiting import wait_until
from lab_parent_death import command_killed_with_parent
from lab_processes import ProcessRegistry, TraceReader

LAB_DIRECTORY = Path(__file__).resolve().parent.parent
PYTHON_SUPPORT_DIRECTORY = LAB_DIRECTORY.parent / "python-support"
TERMINATION_SCRIPT = """
import sys
sys.path[:0] = sys.argv[1:3]
from lab_processes import ProcessRegistry, raise_on_termination
raise_on_termination()
registry = ProcessRegistry()
try:
    child = registry.start(["sleep", "60"])
    print(child.pid, flush=True)
    sys.stdin.read()
finally:
    registry.stop_all()
"""


class TraceReaderTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.events = []
        self.reader = TraceReader(str(self.root / "trace.fifo"), str(self.root / "trace.jsonl"), self.events.append)

    def test_reads_lines_from_the_fifo_and_keeps_a_copy(self):
        with open(self.root / "trace.fifo", "w") as writer:
            writer.write(json.dumps({"event": "chunkSent"}) + "\n")
        self.reader.finish()

        self.assertEqual(self.events, [{"event": "chunkSent"}])
        self.assertEqual((self.root / "trace.jsonl").read_text(), '{"event": "chunkSent"}\n')

    def test_collects_a_line_that_is_not_json_without_stopping(self):
        with open(self.root / "trace.fifo", "w") as writer:
            writer.write("not json\n" + json.dumps({"event": "chunkSent"}) + "\n")
        self.reader.finish()

        self.assertEqual(self.reader.malformed_lines, ["not json\n"])
        self.assertEqual(len(self.events), 1)

    def test_finish_returns_when_no_writer_ever_opened_the_fifo(self):
        self.reader.finish()

        self.assertEqual(self.events, [])

    def test_finish_removes_the_fifo(self):
        self.reader.finish()

        self.assertFalse((self.root / "trace.fifo").exists())


class ProcessRegistryTest(unittest.TestCase):
    def test_stop_all_stops_every_started_process_by_pid(self):
        registry = ProcessRegistry()
        processes = [registry.start(["sleep", "60"]) for _ in range(2)]

        registry.stop_all()

        self.assertTrue(all(process.poll() is not None for process in processes))
        self.assertEqual(registry.started, [])

    def test_kill_ends_a_process_that_ignores_termination(self):
        registry = ProcessRegistry()
        process = registry.start([sys.executable, "-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(60)"], stdout=subprocess.PIPE, text=True)
        process.stdout.readline()

        registry.stop(process)

        self.assertIsNotNone(process.poll())


class TerminationTest(unittest.TestCase):
    def assert_child_stopped_by(self, signal_number):
        lab = subprocess.Popen([sys.executable, "-c", TERMINATION_SCRIPT, str(LAB_DIRECTORY), str(PYTHON_SUPPORT_DIRECTORY)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        child_pid = int(lab.stdout.readline())
        lab.send_signal(signal_number)
        lab.wait(timeout=30)
        lab.stdin.close()
        lab.stdout.close()

        with self.assertRaises(ProcessLookupError):
            os.kill(child_pid, 0)

    def test_sigterm_stops_the_processes_the_lab_started(self):
        self.assert_child_stopped_by(signal.SIGTERM)

    def test_sighup_stops_the_processes_the_lab_started(self):
        self.assert_child_stopped_by(signal.SIGHUP)


def is_running(process_identifier):
    try:
        status = Path(f"/proc/{process_identifier}/stat").read_text()
    except FileNotFoundError:
        return False
    return status.rsplit(")", 1)[1].split()[0] != "Z"


class ParentDeathTest(unittest.TestCase):
    def start_lab(self):
        lab = subprocess.Popen([sys.executable, "-c", TERMINATION_SCRIPT, str(LAB_DIRECTORY), str(PYTHON_SUPPORT_DIRECTORY)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(lab.stdout.close)
        self.addCleanup(lab.stdin.close)
        return lab, int(lab.stdout.readline())

    def test_a_killed_lab_does_not_leave_its_child_running(self):
        lab, child_pid = self.start_lab()
        self.assertTrue(is_running(child_pid))

        lab.kill()
        lab.wait(timeout=30)

        self.assertTrue(wait_until(lambda: not is_running(child_pid), 10))

    def test_the_child_keeps_the_pid_of_the_process_the_registry_started(self):
        registry = ProcessRegistry()
        process = registry.start(["sleep", "60"])
        self.addCleanup(registry.stop_all)

        def runs_the_command():
            return Path(f"/proc/{process.pid}/cmdline").read_bytes().split(b"\0")[0] == b"sleep"

        self.assertTrue(wait_until(runs_the_command, 10))

    def test_the_launcher_refuses_to_run_when_the_parent_is_not_the_expected_one(self):
        command = command_killed_with_parent(["true"])
        command[command.index(str(os.getpid()))] = "1"

        self.assertEqual(subprocess.run(command).returncode, 126)
