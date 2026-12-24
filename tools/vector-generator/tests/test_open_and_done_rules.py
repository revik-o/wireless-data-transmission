import unittest

from reliability_builder import close_session, open_session, record, start_timer, trace
from reliability_done_entry_cases import outcome_record
from reliability_report_cases import acknowledged, hash_chunk, start_chunk
from reliability_sender_cases import DATA_ONE
from schema_validator import SchemaLibrary
from transition_tables import load_tables
from reliability_documents import walk_sequence
from tests.test_report_checks import SCHEMAS, builder_of, last_page_position, positions_of
from transition_walker import WalkViolation

LATE_RESULTS = "sender-late-results-for-an-unavailable-entry-give-only-the-next-hash"
CONNECT_ATTEMPT = "sender-sees-the-device-while-a-connect-attempt-runs"
UNANSWERED_OPEN = "sender-unanswered-data-stream-is-not-opened-twice"
FAILED_OPEN = "sender-data-stream-that-fails-after-the-control-session-is-lost-opens-again"
UNAVAILABLE_AGAIN = "receiver-repeated-entry-unavailable-is-ignored"
OPEN_OUTCOME = "receiver-outcome-with-an-open-commit-is-reported-as-partial"
OPEN_RESTARTS = "receiver-restarts-with-open-commits-are-reported-with-the-counts-before"
EARLIER_BATCH = "sender-batch-of-an-earlier-session-is-sent-again-before-its-chunks-start"
CAPPED_DECISION = "receiver-free-space-at-the-safe-integer-maximum-covers-the-largest-offer"


class OpenAndDoneRuleTest(unittest.TestCase):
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

    def test_a_second_connect_attempt_is_refused_while_one_runs(self):
        builder = builder_of(CONNECT_ATTEMPT)
        position = positions_of(builder, "peerSeen")[0]
        builder.steps[position]["via"] = None
        self.change_outputs(builder, position, lambda outputs: outputs + [open_session(0)])

        self.assert_refused(builder, "0 table branches")

    def test_a_data_stream_is_not_opened_while_its_open_is_unanswered(self):
        builder = builder_of(UNANSWERED_OPEN)
        self.change_outputs(builder, len(builder.steps) - 2, lambda outputs: outputs[:2] + [open_session(1)] + outputs[2:])

        self.assert_refused(builder, "while an openSession of that stream is unanswered")

    def test_an_answer_without_an_open_is_refused(self):
        builder = builder_of("sender-network-change-and-commands-before-a-decision")
        step = {"input": {"kind": "sessionOpened", "monotonicMilliseconds": 1006, "sessionIdentifier": "data-1", "streamIndex": 1}, "expectedOutputs": [close_session("data-1")], "state": "offering", "via": None}
        builder.steps.insert(6, step)

        self.assert_refused(builder, "answers no openSession of stream 1")

    def test_a_stream_whose_open_was_answered_is_opened_again(self):
        builder = builder_of(FAILED_OPEN)
        self.change_outputs(builder, len(builder.steps) - 1, lambda outputs: [output for output in outputs if output["kind"] != "openSession"])

        self.assert_refused(builder, "does not open stream 1")

    def test_a_chunk_of_a_done_entry_is_not_hashed(self):
        builder = builder_of(LATE_RESULTS)
        position = positions_of(builder, "chunkHashed")[0]
        self.change_outputs(builder, position, lambda outputs: outputs[:-1] + [hash_chunk(0, 4)])

        self.assert_refused(builder, "which is done|hashChunk names")

    def test_a_late_result_journals_nothing(self):
        builder = builder_of(LATE_RESULTS)
        position = positions_of(builder, "chunkHashed")[1]
        self.change_outputs(builder, position, lambda outputs: [acknowledged(builder, 0, 1), *outputs])

        self.assert_refused(builder, "0 table branches")

    def test_a_late_read_failure_starts_no_retry(self):
        builder = builder_of(LATE_RESULTS)
        position = positions_of(builder, "chunkReadFailed")[0]
        builder.steps[position]["via"] = None
        self.change_outputs(builder, position, lambda outputs: [start_timer("sourceReadRetry0", 1000), *outputs])

        self.assert_refused(builder, "0 table branches")

    def test_a_completion_is_journaled_for_an_entry_that_was_only_reported_unavailable(self):
        builder = builder_of(LATE_RESULTS)
        self.change_outputs(builder, len(builder.steps) - 1, lambda outputs: [builder.commit(outcome_record(1, "sourceDeleted")), *outputs[1:]])

        self.assert_refused(builder, "journals the outcomes")

    def test_a_second_outcome_of_one_entry_is_refused(self):
        builder = builder_of(LATE_RESULTS)
        step = builder.steps[-1]
        repeated = builder.commit(outcome_record(0, "sourceDeleted"))
        builder.steps.append({**step, "expectedOutputs": [repeated, trace("entryFailed", entryIndex=0, errorCode="sourceDeleted")]})

        self.assert_refused(builder, r"input entryCompletionBatch, via None: 0 table branches fit the outputs \[\('commitJournal', 'entryOutcomeReceived'\), \('emitTrace', 'entryFailed'\)\]")

    def test_a_repeated_entry_unavailable_changes_nothing_on_the_receiver(self):
        builder = builder_of(UNAVAILABLE_AGAIN)
        position = len(builder.steps) - 1
        builder.steps[position]["via"] = None
        self.change_outputs(builder, position, lambda outputs: [trace("entryUnavailable", entryIndex=0, reason="sourceDeleted")])

        self.assert_refused(builder, "0 table branches")

    def test_an_outcome_with_an_open_commit_is_not_reported_as_completed(self):
        builder = builder_of(OPEN_OUTCOME)
        position = positions_of(builder, "partialEntriesChecked")[0]
        message = builder.steps[position]["expectedOutputs"][0]["message"]
        message.update(completedEntryIndexRanges=[[0, 0]], partialEntries=[])

        self.assert_refused(builder, "committed outcomes")

    def test_a_restart_with_an_open_commit_is_reported_without_chunks(self):
        builder = builder_of(OPEN_RESTARTS)
        position = positions_of(builder, "partialEntriesChecked")[0]
        builder.steps[position]["expectedOutputs"][0]["message"]["partialEntries"][0]["verifiedChunkIndexRanges"] = [[0, 0]]

        self.assert_refused(builder, "the committed chunks are")

    def test_a_batch_of_an_earlier_session_does_not_tell_the_receiver_of_its_entry(self):
        builder = builder_of(EARLIER_BATCH)
        position = positions_of(builder, "sessionOpened")[-1]
        self.change_outputs(builder, position, lambda outputs: outputs + [start_chunk(1, 0, DATA_ONE)])

        self.assert_refused(builder, "has not been told")

    def test_free_space_at_the_cap_is_not_below_the_required_bytes(self):
        builder = builder_of(CAPPED_DECISION)
        position = positions_of(builder, "freeSpaceChecked")[0]
        builder.steps[position] = {**builder.steps[position], "via": "below", "expectedOutputs": [builder.commit(record("decisionSent", decision={"type": "transferDecision", "transferIdentifier": builder.configuration["transferIdentifier"], "decision": "insufficientStorage", "maximumParallelStreams": 1, "trustSender": False, "requiredBytes": 2**53 - 1, "availableBytes": 2**53 - 1}), record("transferEnded", outcome="failed", errorCode="insufficientStorage", decision="insufficientStorage"))]}

        self.assert_refused(builder, "0 table branches")


if __name__ == "__main__":
    unittest.main()
