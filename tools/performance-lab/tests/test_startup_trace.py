import tempfile
import unittest
from pathlib import Path

from startup_trace import StartupTrace, StartupTraceError

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> StartupTrace:
    return StartupTrace.parse((FIXTURES / name).read_text(encoding="utf-8"))


class StartupTraceTest(unittest.TestCase):
    def test_a_file_that_does_not_exist_reads_as_no_trace(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(StartupTrace.read(Path(directory) / "missing.jsonl"))

    def test_a_malformed_file_reads_as_no_trace(self):
        self.assertIsNone(StartupTrace.read(FIXTURES / "trace-malformed.jsonl"))

    def test_a_readable_file_reads_as_its_trace(self):
        trace = StartupTrace.read(FIXTURES / "trace-normal.jsonl")

        self.assertEqual(trace.first_nanoseconds("windowCreated"), 1_100_000_000)

    def test_a_normal_trace_lists_every_mark_in_order(self):
        trace = load("trace-normal.jsonl")

        self.assertEqual(trace.mark_names()[0], "processEntered")
        self.assertEqual(len(trace.mark_names()), 11)
        self.assertEqual(trace.first_nanoseconds("windowCreated"), 1_100_000_000)

    def test_a_mark_that_is_absent_has_no_time(self):
        trace = load("trace-without-interactive.jsonl")

        self.assertIsNone(trace.first_nanoseconds("mainInterfaceInteractive"))
        self.assertFalse(trace.has_mark("mainInterfaceInteractive"))

    def test_the_first_occurrence_of_a_repeated_mark_wins(self):
        trace = StartupTrace.parse(
            '{"mark":"windowCreated","monotonicNanoseconds":5}\n{"mark":"windowCreated","monotonicNanoseconds":9}\n'
        )

        self.assertEqual(trace.first_nanoseconds("windowCreated"), 5)
        self.assertEqual(trace.mark_names(), ("windowCreated",))

    def test_violations_keep_their_directive_and_blocked_resource(self):
        violations = load("trace-with-violation.jsonl").violations()

        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].violated_directive, "style-src-attr")
        self.assertEqual(violations[0].blocked_resource, "inline")

    def test_the_reveal_reason_is_read_and_an_absent_mark_has_no_entry(self):
        trace = StartupTrace.parse('{"mark":"windowShown","monotonicNanoseconds":2,"revealedBy":"fallbackTimer"}\n')

        self.assertEqual(trace.first_entry("windowShown").revealed_by, "fallbackTimer")
        self.assertIsNone(trace.first_entry("absentMark"))

    def test_a_trace_without_violations_has_none(self):
        self.assertEqual(load("trace-normal.jsonl").violations(), ())

    def test_a_line_that_is_not_json_is_refused_with_its_number(self):
        with self.assertRaisesRegex(StartupTraceError, "line 2"):
            load("trace-malformed.jsonl")

    def test_an_entry_without_a_time_is_refused(self):
        with self.assertRaisesRegex(StartupTraceError, "monotonicNanoseconds"):
            StartupTrace.parse('{"mark":"windowCreated"}\n')

    def test_blank_lines_are_ignored(self):
        trace = StartupTrace.parse('\n{"mark":"windowCreated","monotonicNanoseconds":5}\n\n')

        self.assertEqual(len(trace.entries), 1)


if __name__ == "__main__":
    unittest.main()
