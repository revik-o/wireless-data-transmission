import unittest

from ledger_commit_order import CommitOrder
from ledger_part import LedgerViolation
from reliability_documents import walk_sequence
from schema_validator import SchemaLibrary
from tests.test_report_checks import SCHEMAS, builder_of, positions_of
from transition_tables import load_tables
from transition_walker import WalkViolation

MANIFEST_FAILURE = "receiver-manifest-commit-that-fails-for-storage-stops-the-commits-behind-it"
STOPPED_DURING_PAUSE = "receiver-start-during-a-storage-pause-runs-the-free-space-check"
PUBLISHED_IN_RESUME = "receiver-entry-published-while-a-resume-check-runs-is-not-lost"
PUBLISHED_AFTER_STORAGE = "receiver-entry-published-while-the-storage-check-runs-is-not-lost"
RESTART_PAST_LIMIT = "receiver-entry-restart-past-the-size-limit"
LATE_OPEN_FAILURE = "sender-data-stream-that-fails-while-reconnecting-is-not-taken-for-the-control-stream"

LISTING = {"kind": "manifestEntriesReceived", "entries": [], "manifestComplete": False}
OUTCOME = {"kind": "entryOutcomeRecorded", "entryIndex": 0, "outcome": "verified"}
CHUNKS = {"kind": "chunksVerified", "chunks": []}
CONSUMED = {"kind": "retentionConsumed", "retentionMilliseconds": 1}


def pause(*reasons):
    return {"kind": "pauseChanged", "pausedBy": "receiver", "reasons": list(reasons)}


class Driver:
    def __init__(self, role_name="receiver"):
        self.ledger = CommitOrder(role_name)
        self.commits = 0

    def issue(self, *records):
        outputs = []
        for record in records:
            self.commits += 1
            outputs.append({"kind": "commitJournal", "commitIdentifier": self.commits, "records": [record]})
        self.ledger.observe_outputs({"kind": "timerFired"}, outputs, {})

    def answer(self, commit_identifier, result="committed"):
        self.ledger.observe_input({"kind": "journalCommitted", "commitIdentifier": commit_identifier, "result": result}, "receiving", None)


class CommitOrderTest(unittest.TestCase):
    def setUp(self):
        self.driver = Driver()

    def assert_refused(self, message, commit_identifier, result="committed"):
        with self.assertRaisesRegex(LedgerViolation, message):
            self.driver.answer(commit_identifier, result)

    def assert_issue_refused(self, *records):
        with self.assertRaisesRegex(LedgerViolation, "the lifted storage pause commits"):
            self.driver.issue(*records)

    def fail_the_listing(self):
        self.driver.issue(LISTING)
        self.driver.answer(1, "insufficientStorage")
        self.driver.issue(pause("insufficientStorage"))

    def test_an_entry_commit_does_not_pass_an_open_entry_commit(self):
        self.driver.issue(LISTING, OUTCOME)

        self.assert_refused("that of commit 1", 2)

    def test_a_commit_without_an_entry_record_does_not_pass_an_open_entry_commit(self):
        self.driver.issue(LISTING, CONSUMED)

        self.assert_refused("that of commit 1", 2)

    def test_a_commit_without_an_entry_record_is_not_passed_either(self):
        self.driver.issue(CONSUMED, CONSUMED)

        self.assert_refused("that of commit 1", 2)

    def test_a_sender_commit_does_not_pass_an_open_one(self):
        self.driver = Driver("sender")
        self.driver.issue(CONSUMED, CONSUMED)

        self.assert_refused("that of commit 1", 2)

    def test_the_end_of_a_transfer_drops_the_held_commits(self):
        self.driver.issue(LISTING, OUTCOME)
        self.driver.answer(1, "insufficientStorage")
        self.driver.issue(pause("insufficientStorage"), {"kind": "transferEnded", "outcome": "cancelled"})
        self.driver.answer(3)

        self.assert_refused("gets no answer", 2)

    def test_a_chunk_commit_behind_a_failed_entry_commit_has_its_result(self):
        self.driver.issue(LISTING, CHUNKS)
        self.driver.answer(1, "insufficientStorage")

        self.assert_refused("ends with that storage result", 2)

    def test_a_chunk_commit_issued_behind_a_failed_entry_commit_has_its_result(self):
        self.fail_the_listing()
        self.driver.issue(CHUNKS)
        self.driver.answer(2)

        self.assert_refused("ends with that storage result", 3)

    def test_an_entry_commit_is_held_until_the_failed_one_is_repeated(self):
        self.fail_the_listing()
        self.driver.issue(OUTCOME)
        self.driver.answer(2)

        self.assert_refused("have been committed again", 3)

    def test_a_commit_without_an_entry_record_never_waits(self):
        self.driver.issue(LISTING, OUTCOME)
        self.driver.answer(1, "insufficientStorage")
        self.driver.issue(pause("insufficientStorage"))

        self.driver.answer(3)

    def test_the_repeated_commit_is_written_before_the_held_one(self):
        self.driver.issue(LISTING, OUTCOME)
        self.driver.answer(1, "insufficientStorage")
        self.driver.issue(pause("insufficientStorage"), pause(), LISTING)

        self.driver.answer(3)
        self.driver.answer(4)

        self.assert_refused("that of commit 5", 2)
        self.driver.answer(5)
        self.driver.answer(2)

    def test_nothing_about_an_entry_is_written_after_a_failed_entry_commit(self):
        self.driver.issue(LISTING, OUTCOME)
        self.driver.answer(1, "failed")

        self.assert_refused("gets no answer", 2)

    def test_the_transfer_still_ends_after_a_failed_entry_commit(self):
        self.driver.issue(LISTING, OUTCOME)
        self.driver.answer(1, "failed")
        self.driver.issue({"kind": "transferEnded", "outcome": "failed"})

        self.driver.answer(3)

    def test_a_failed_chunk_commit_stops_nothing(self):
        self.driver.issue(CHUNKS, OUTCOME)
        self.driver.answer(1, "insufficientStorage")

        self.driver.answer(2)

    def test_the_lifted_pause_commits_the_failed_records_again(self):
        self.fail_the_listing()

        self.assert_issue_refused(pause())

    def test_the_lifted_pause_does_not_repeat_a_pause_record(self):
        self.driver.issue(pause("insufficientStorage"))
        self.driver.answer(1, "insufficientStorage")

        self.assert_issue_refused(pause(), pause("insufficientStorage"))

    def test_nothing_is_repeated_without_a_failed_commit(self):
        self.driver.issue(pause("insufficientStorage"))

        self.assert_issue_refused(pause(), LISTING)

    def test_only_the_pause_that_stopped_the_commit_repeats_it(self):
        self.fail_the_listing()
        self.driver.issue(pause("insufficientStorage", "storageUnavailable"))

        self.driver.issue(pause("insufficientStorage"))
        self.driver.issue(pause(), LISTING)


class CommitOrderSequenceTest(unittest.TestCase):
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

    def test_a_chunk_commit_behind_the_failed_manifest_commit_is_not_committed(self):
        builder = builder_of(MANIFEST_FAILURE)
        position = next(position for position in positions_of(builder, "journalCommitted") if position > positions_of(builder, "filesFlushed")[-1])
        builder.steps[position]["input"]["result"] = "committed"
        builder.steps[position]["via"] = None

        self.assert_refused(builder, "ends with that storage result")

    def test_the_manifest_commit_is_repeated_when_the_pause_lifts(self):
        builder = builder_of(MANIFEST_FAILURE)
        self.change_outputs(builder, positions_of(builder, "freeSpaceChecked")[0], lambda outputs: outputs[:-1])

        self.assert_refused(builder, "the lifted storage pause commits")

    def test_a_start_during_an_insufficient_storage_pause_checks_the_space(self):
        builder = builder_of(STOPPED_DURING_PAUSE)
        self.change_outputs(builder, 0, lambda outputs: outputs[:-1])

        self.assert_refused(builder, "does not start freeSpaceCheck")

    def test_an_entry_published_during_the_check_is_not_lost(self):
        for identifier in (PUBLISHED_IN_RESUME, PUBLISHED_AFTER_STORAGE):
            with self.subTest(identifier):
                builder = builder_of(identifier)
                lost = {"kind": "commitJournal", "commitIdentifier": 100, "records": [{"kind": "entryProgressLost", "entryIndex": 0}]}
                self.change_outputs(builder, positions_of(builder, "partialEntriesChecked")[-1], lambda outputs: [lost, *outputs])

                self.assert_refused(builder, "lost entries without an outcome|0 table branches")

    def test_the_end_of_a_transfer_waits_for_the_open_restart(self):
        builder = builder_of(RESTART_PAST_LIMIT)
        del builder.steps[positions_of(builder, "journalCommitted")[1]]

        self.assert_refused(builder, "that of commit 2")

    def test_a_late_failure_of_a_data_stream_schedules_no_second_backoff(self):
        builder = builder_of(LATE_OPEN_FAILURE)
        position = positions_of(builder, "connectFailed")[0]
        builder.steps[position]["via"] = None
        self.change_outputs(builder, position, lambda outputs: [{"kind": "startTimer", "timerName": "reconnect", "clock": "monotonic", "delayMilliseconds": 1600}])

        self.assert_refused(builder, "0 table branches")


if __name__ == "__main__":
    unittest.main()
