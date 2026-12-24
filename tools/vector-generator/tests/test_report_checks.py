import unittest
from pathlib import Path

from report_check_cases import JOURNAL, page, partial, report_check_document
from report_check_reference import ACCEPTED, MALFORMED, broken_rules, check_report
from reliability_builder import record
from reliability_catalog import all_builders
from reliability_documents import walk_sequence
from reliability_report_cases import acknowledged, hash_chunk, start_chunk
from schema_validator import SchemaLibrary
from transition_tables import load_tables
from transition_walker import WalkViolation

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
FIVE_HASHES = "sender-five-reported-chunks-without-a-digest-are-hashed-four-at-a-time"
FAILED_HASHES = "sender-failed-hash-asks-for-the-next-chunk-until-the-control-session-ends"
STALE_HASH = "sender-hash-asked-for-before-a-reconnect-is-ignored"
KNOWN_OUTCOME = "sender-known-outcome-outlasts-a-partial-report"
LOWER_COUNT = "sender-report-with-a-lower-restart-count-acknowledges-nothing"
UNTOLD_ENTRY = "sender-resume-lists-the-manifest-from-the-lowest-entry-without-an-outcome"
UNCOMMITTED_RESTART = "receiver-restart-whose-commit-failed-is-reported-with-the-count-before"


def builder_of(identifier):
    return next(builder for builder in all_builders() if builder.identifier == identifier)


def positions_of(builder, kind):
    return [position for position, step in enumerate(builder.steps) if step["input"]["kind"] == kind]


def last_page_position(builder):
    return next(position for position, step in enumerate(builder.steps) if step["input"].get("message", {}).get("type") == "resumeState" and step["input"]["message"]["resumeStateComplete"])


class ReportCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = SchemaLibrary(SCHEMAS)

    def test_the_report_falls_at_the_first_page_that_breaks_a_rule(self):
        pages = [page(False, completed=[(0, 0)]), page(False, partial=[partial(1, 0, (3, 3))]), page(count=5)]

        self.assertEqual((MALFORMED, 1), check_report(JOURNAL, pages))

    def test_the_ranges_of_a_lower_restart_count_are_not_read(self):
        self.assertEqual((ACCEPTED, None), check_report(JOURNAL, [page(partial=[partial(4, 0, (0, 1000))])]))
        self.assertEqual(["chunk_range_past_the_entry"], broken_rules(JOURNAL, [], page(partial=[partial(4, 2, (0, 1000))])))

    def test_the_vector_file_holds_both_verdicts_with_the_failing_page(self):
        cases = report_check_document(self.library)["cases"]

        self.assertEqual({ACCEPTED, MALFORMED}, {case["expected"] for case in cases})
        for case in cases:
            with self.subTest(case=case["name"]):
                self.assertEqual(case["expected"] == MALFORMED, "malformedPageIndex" in case)


class ReportSequenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def assert_refused(self, builder, message):
        with self.assertRaisesRegex(WalkViolation, message):
            walk_sequence(self.library, self.tables, builder)

    def change_outputs(self, builder, position, change):
        step = builder.steps[position]
        builder.steps[position] = {**step, "expectedOutputs": change(list(step["expectedOutputs"]))}
        return builder

    def test_a_fifth_outstanding_hash_is_refused(self):
        builder = builder_of(FIVE_HASHES)
        position = last_page_position(builder)
        self.change_outputs(builder, position, lambda outputs: outputs[:5] + [hash_chunk(1, 1)] + outputs[5:])

        self.assert_refused(builder, "0 table branches")

    def test_the_next_reported_chunk_is_asked_for_after_a_result(self):
        builder = builder_of(FIVE_HASHES)
        self.change_outputs(builder, positions_of(builder, "chunkHashed")[0], lambda outputs: outputs[:1])

        self.assert_refused(builder, "hashChunk names")

    def test_no_hash_is_asked_for_once_the_control_session_ended(self):
        builder = builder_of(FAILED_HASHES)
        self.change_outputs(builder, positions_of(builder, "chunkHashed")[1], lambda outputs: outputs + [hash_chunk(0, 5)])

        self.assert_refused(builder, "hashChunk names|table branches")

    def test_a_result_that_is_not_outstanding_commits_nothing(self):
        builder = builder_of(STALE_HASH)
        position = positions_of(builder, "chunkHashed")[-1]
        self.change_outputs(builder, position, lambda outputs: [acknowledged(builder, 0, 0)])

        self.assert_refused(builder, "table branches")

    def test_an_entry_with_a_known_outcome_is_not_hashed(self):
        builder = builder_of(KNOWN_OUTCOME)
        self.change_outputs(builder, last_page_position(builder), lambda outputs: outputs[:1] + [hash_chunk(0, 0)] + outputs[1:])

        self.assert_refused(builder, "hashChunk names")

    def test_a_report_with_a_lower_restart_count_confirms_nothing(self):
        builder = builder_of(LOWER_COUNT)
        confirmation = builder.commit(record("entryRestartConfirmed", entryIndex=0, restartCount=1))
        self.change_outputs(builder, last_page_position(builder), lambda outputs: outputs[:1] + [confirmation] + outputs[1:])

        self.assert_refused(builder, "entryRestartConfirmed is")

    def test_a_report_with_a_lower_restart_count_hashes_nothing(self):
        builder = builder_of(LOWER_COUNT)
        self.change_outputs(builder, last_page_position(builder), lambda outputs: outputs[:1] + [hash_chunk(0, 0)] + outputs[1:])

        self.assert_refused(builder, "hashChunk names")

    def test_no_chunk_starts_before_the_receiver_has_been_told_of_its_entry(self):
        builder = builder_of(UNTOLD_ENTRY)
        self.change_outputs(builder, last_page_position(builder), lambda outputs: outputs + [start_chunk(1, 0)])

        self.assert_refused(builder, "has not been told")

    def test_a_page_that_fails_the_driver_check_is_no_message_of_the_machine(self):
        builder = builder_of(KNOWN_OUTCOME)
        position = last_page_position(builder)
        builder.steps[position]["input"]["message"]["partialEntries"][0]["verifiedChunkIndexRanges"] = [[0, 1]]

        self.assert_refused(builder, "the driver refuses this resumeState page")

    def test_a_restart_count_that_is_not_committed_is_not_reported(self):
        builder = builder_of(UNCOMMITTED_RESTART)
        position = positions_of(builder, "partialEntriesChecked")[0]
        builder.steps[position]["expectedOutputs"][1]["message"]["partialEntries"][0]["restartCount"] = 2

        self.assert_refused(builder, "the committed count is 1")


if __name__ == "__main__":
    unittest.main()
