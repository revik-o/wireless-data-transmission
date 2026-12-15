import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from verify_startup_trace import (
    FIRST_CONTENTFUL_PAINT_MARK,
    VerificationSettings,
    judge_trace,
    main,
    parse_arguments,
    run_and_verify,
)
from startup_trace import StartupTrace


def trace_text(*entries: dict) -> str:
    return "\n".join(json.dumps(entry) for entry in entries) + "\n"


def plain_mark(name: str, nanoseconds: int = 1) -> dict:
    return {"mark": name, "monotonicNanoseconds": nanoseconds}


def violation(directive: str = "style-src-attr", resource: str = "inline") -> dict:
    return {
        "mark": "contentSecurityPolicyViolation",
        "monotonicNanoseconds": 3,
        "violatedDirective": directive,
        "blockedResource": resource,
    }


class JudgeTraceTest(unittest.TestCase):
    def test_a_trace_with_the_paint_mark_and_no_violation_passes(self):
        trace = StartupTrace.parse(trace_text(plain_mark("processEntered"), plain_mark(FIRST_CONTENTFUL_PAINT_MARK)))

        self.assertEqual(judge_trace(trace), [])

    def test_a_missing_trace_fails(self):
        self.assertEqual(judge_trace(None), ["the application wrote no readable startup trace"])

    def test_a_trace_without_the_paint_mark_fails_and_lists_the_marks_seen(self):
        trace = StartupTrace.parse(trace_text(plain_mark("processEntered"), plain_mark("windowCreated")))

        failures = judge_trace(trace)

        self.assertEqual(len(failures), 1)
        self.assertIn("processEntered, windowCreated", failures[0])

    def test_every_violation_fails_even_when_the_paint_mark_is_present(self):
        trace = StartupTrace.parse(
            trace_text(plain_mark(FIRST_CONTENTFUL_PAINT_MARK), violation("script-src", "eval"), violation())
        )

        failures = judge_trace(trace)

        self.assertEqual(len(failures), 2)
        self.assertIn("script-src", failures[0])
        self.assertIn("eval", failures[0])


class FakeApplication:
    def __init__(self, directory: Path, body: str):
        self.script_path = directory / "fake_application.py"
        self.script_path.write_text(
            textwrap.dedent(
                """
                import os
                import sys
                import time

                trace_path = os.environ["WDT_STARTUP_TRACE"]
                """
            )
            + textwrap.dedent(body)
        )

    def command(self) -> tuple[str, ...]:
        return (sys.executable, str(self.script_path))


class RunAndVerifyTest(unittest.TestCase):
    def setUp(self):
        self.directory_handle = tempfile.TemporaryDirectory()
        self.directory = Path(self.directory_handle.name)
        self.addCleanup(self.directory_handle.cleanup)

    def settings_for(self, body: str, timeout_seconds: float = 20.0) -> VerificationSettings:
        return VerificationSettings(
            application_command=FakeApplication(self.directory, body).command(),
            trace_path=self.directory / "trace.jsonl",
            timeout_seconds=timeout_seconds,
            settle_seconds=0.3,
            exit_timeout_seconds=10.0,
        )

    def test_an_application_that_paints_and_keeps_running_passes_and_is_stopped(self):
        settings = self.settings_for(
            """
            with open(trace_path, "w") as trace:
                trace.write('{"mark": "firstContentfulPaint", "monotonicNanoseconds": 5}\\n')
                trace.flush()
                time.sleep(300)
            """
        )

        self.assertEqual(run_and_verify(settings), [])

    def test_an_application_that_reports_a_violation_after_painting_fails(self):
        settings = self.settings_for(
            """
            with open(trace_path, "w") as trace:
                trace.write('{"mark": "firstContentfulPaint", "monotonicNanoseconds": 5}\\n')
                trace.write('{"mark": "contentSecurityPolicyViolation", "monotonicNanoseconds": 6, '
                            '"violatedDirective": "img-src", "blockedResource": "http://example.invalid"}\\n')
                trace.flush()
                time.sleep(300)
            """
        )

        failures = run_and_verify(settings)

        self.assertEqual(len(failures), 1)
        self.assertIn("img-src", failures[0])

    def test_an_application_that_exits_without_painting_fails_without_waiting_for_the_timeout(self):
        settings = self.settings_for(
            """
            with open(trace_path, "w") as trace:
                trace.write('{"mark": "processEntered", "monotonicNanoseconds": 1}\\n')
            """,
            timeout_seconds=60.0,
        )

        failures = run_and_verify(settings)

        self.assertEqual(len(failures), 1)
        self.assertIn("processEntered", failures[0])

    def test_an_application_that_never_paints_fails_at_the_timeout_and_is_stopped(self):
        settings = self.settings_for(
            """
            with open(trace_path, "w") as trace:
                trace.write('{"mark": "processEntered", "monotonicNanoseconds": 1}\\n')
                trace.flush()
                time.sleep(300)
            """,
            timeout_seconds=1.0,
        )

        failures = run_and_verify(settings)

        self.assertEqual(len(failures), 1)
        self.assertIn("no firstContentfulPaint mark", failures[0])

    def test_a_stale_trace_from_an_earlier_run_is_not_believed(self):
        settings = self.settings_for("pass\n")
        settings.trace_path.write_text(trace_text(plain_mark(FIRST_CONTENTFUL_PAINT_MARK)))

        failures = run_and_verify(settings)

        self.assertEqual(failures, ["the application wrote no readable startup trace"])

    def test_the_command_line_entry_point_returns_the_exit_code(self):
        application = FakeApplication(
            self.directory,
            """
            with open(trace_path, "w") as trace:
                trace.write('{"mark": "firstContentfulPaint", "monotonicNanoseconds": 5}\\n')
            """,
        )

        exit_code = main(["--settle-seconds", "0.1", "--trace-path", str(self.directory / "t.jsonl"), "--", *application.command()])

        self.assertEqual(exit_code, 0)

    def test_only_the_first_separator_is_removed_from_the_application_command(self):
        settings = parse_arguments(["--trace-path", str(self.directory / "t.jsonl"), "--", "application", "--", "argument"])

        self.assertEqual(settings.application_command, ("application", "--", "argument"))

    def test_a_command_without_a_separator_is_kept_whole(self):
        settings = parse_arguments(["--trace-path", str(self.directory / "t.jsonl"), "application", "argument"])

        self.assertEqual(settings.application_command, ("application", "argument"))


if __name__ == "__main__":
    unittest.main()
