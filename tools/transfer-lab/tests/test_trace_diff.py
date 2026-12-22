import io
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import trace_diff
from lab_scenarios import load_schema
from lab_schema import validate
from lab_trace_alignment import DEFAULT_IGNORED_FIELDS, TraceFormatError, describe_divergence, find_first_divergence, read_trace

FIXTURES = Path(__file__).resolve().parent / "fixtures"
LAB_DIRECTORY = FIXTURES.parent.parent
RUST_TRACE = FIXTURES / "rust-two-streams.jsonl"


def fixture(name):
    return read_trace(FIXTURES / name)


class FixtureTraceTest(unittest.TestCase):
    def test_every_fixture_line_follows_the_trace_schema(self):
        schema = load_schema("trace.schema.json")
        for path in FIXTURES.glob("*.jsonl"):
            if path.name == "not-json.jsonl":
                continue
            for line in read_trace(path):
                self.assertEqual(validate(line.content, schema), [], f"{path.name} line {line.line_number}")


class DivergenceTest(unittest.TestCase):
    def test_traces_that_differ_only_in_timing_and_implementation_agree(self):
        self.assertIsNone(find_first_divergence(fixture("rust-two-streams.jsonl"), fixture("kotlin-two-streams-other-interleaving.jsonl")))

    def test_a_different_event_name_is_reported_with_its_lane_and_lines(self):
        divergence = find_first_divergence(fixture("rust-two-streams.jsonl"), fixture("kotlin-different-event.jsonl"))

        self.assertEqual((divergence.lane, divergence.position), ("stream 1", 3))
        self.assertEqual(divergence.differing_fields, ["event"])
        self.assertEqual((divergence.left.line_number, divergence.right.line_number), (8, 8))

    def test_a_different_field_value_names_the_field(self):
        divergence = find_first_divergence(fixture("rust-two-streams.jsonl"), fixture("kotlin-different-chunk-index.jsonl"))

        self.assertEqual(divergence.differing_fields, ["chunkIndex"])
        self.assertEqual(divergence.lane, "stream 1")

    def test_a_trace_that_ends_early_diverges_where_it_stops(self):
        divergence = find_first_divergence(fixture("rust-two-streams.jsonl"), fixture("kotlin-truncated.jsonl"))

        self.assertIsNone(divergence.right)
        self.assertEqual(divergence.left.content["event"], "sessionClosed")

    def test_the_divergence_that_comes_first_in_the_left_trace_wins(self):
        divergence = find_first_divergence(fixture("rust-two-streams.jsonl"), fixture("kotlin-two-divergences.jsonl"))

        self.assertEqual((divergence.lane, divergence.position), ("stream 1", 1))

    def test_the_preceding_equal_events_are_listed(self):
        divergence = find_first_divergence(fixture("rust-two-streams.jsonl"), fixture("kotlin-different-event.jsonl"))

        self.assertEqual([line.content["event"] for line in divergence.preceding], ["sessionOpened", "handshakeCompleted", "chunkSent"])

    def test_an_ignored_field_no_longer_counts(self):
        left = fixture("rust-two-streams.jsonl")
        right = fixture("kotlin-different-chunk-index.jsonl")

        self.assertIsNone(find_first_divergence(left, right, (*DEFAULT_IGNORED_FIELDS, "chunkIndex")))

    def test_an_ignored_event_is_dropped_before_comparing(self):
        left = read_trace(RUST_TRACE, ignored_events=("sessionClosed", "transferCompleted"))
        right = read_trace(FIXTURES / "kotlin-truncated.jsonl", ignored_events=("sessionClosed", "transferCompleted"))

        self.assertIsNone(find_first_divergence(left, right))

    def test_the_description_names_both_sides_and_the_lane(self):
        text = describe_divergence(find_first_divergence(fixture("rust-two-streams.jsonl"), fixture("kotlin-different-event.jsonl")))

        self.assertIn("lane stream 1", text)
        self.assertIn("chunkAcknowledged", text)
        self.assertIn("chunkRejected", text)


class ReadTraceTest(unittest.TestCase):
    def test_a_line_that_is_not_json_names_its_number(self):
        with self.assertRaises(TraceFormatError) as raised:
            read_trace(FIXTURES / "not-json.jsonl")

        self.assertIn("line 2", str(raised.exception))


class CommandLineTest(unittest.TestCase):
    def run_main(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = trace_diff.main(trace_diff.build_parser().parse_args([str(argument) for argument in arguments]))
        return code, output.getvalue(), errors.getvalue()

    def test_identical_traces_exit_zero(self):
        code, output, _ = self.run_main(RUST_TRACE, FIXTURES / "kotlin-two-streams-other-interleaving.jsonl")

        self.assertEqual(code, trace_diff.IDENTICAL)
        self.assertIn("agree on 11 events", output)

    def test_diverging_traces_exit_one_and_print_the_divergence(self):
        code, output, _ = self.run_main(RUST_TRACE, FIXTURES / "kotlin-different-event.jsonl")

        self.assertEqual(code, trace_diff.DIVERGED)
        self.assertIn("first divergence in lane stream 1", output)

    def test_an_unreadable_trace_exits_two(self):
        code, _, errors = self.run_main(RUST_TRACE, FIXTURES / "not-json.jsonl")

        self.assertEqual(code, trace_diff.UNUSABLE)
        self.assertIn("line 2", errors)

    def test_a_missing_file_exits_two(self):
        code, _, _ = self.run_main(RUST_TRACE, FIXTURES / "absent.jsonl")

        self.assertEqual(code, trace_diff.UNUSABLE)

    def test_ignoring_a_field_on_the_command_line_makes_the_traces_agree(self):
        code, _, _ = self.run_main(RUST_TRACE, FIXTURES / "kotlin-different-chunk-index.jsonl", "--ignore-field", "chunkIndex")

        self.assertEqual(code, trace_diff.IDENTICAL)

    def test_the_script_runs_as_a_program(self):
        completed = subprocess.run([sys.executable, "-B", str(LAB_DIRECTORY / "trace_diff.py"), str(RUST_TRACE), str(RUST_TRACE)], capture_output=True, text=True)

        self.assertEqual(completed.returncode, 0)
