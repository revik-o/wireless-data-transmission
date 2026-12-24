import unittest
from types import SimpleNamespace

from ledger_entry_limits import EntryLimits
from ledger_listing import Listing
from ledger_part import LedgerViolation
from reliability_builder import CONTROL, open_session, plain, record, send, start_timer, trace
from reliability_documents import walk_sequence
from reliability_entry_chunk_cases import entry_chunk_builders
from reliability_entry_directory_cases import entry_directory_builders
from reliability_entry_receiver_cases import FIRST_ENTRY, SECOND_ENTRY, chunk_started, disposition, entry_created, entry_receiver_builders, full_storage_pause, manifest_received, publishing, publish_entry
from reliability_entry_sender_cases import compute_digest, entry_sender_builders
from reliability_messages import resume_page, simple
from reliability_receiver_cases import RESERVE_BYTES
from reliability_report_cases import list_from, lose_control_with_a_data_stream, partial, start_chunk
from reliability_sender_flow_cases import reconnect_after_accept, sending_all_acknowledged
from schema_validator import SchemaLibrary
from tests.entry_defects import PLANTED_ENTRY_DEFECTS
from tests.test_report_checks import SCHEMAS, builder_of
from transition_tables import load_tables
from transition_walker import WalkViolation


def entry_builders():
    return [*entry_sender_builders(), *entry_receiver_builders(), *entry_directory_builders(), *entry_chunk_builders()]


def limits_with(listed, committed_count, restarted=()):
    manifest = SimpleNamespace(sizes={index: 1 for index in range(listed)}, kinds={})
    outcomes = SimpleNamespace(committed={index: "verified" for index in range(committed_count)})
    limits = EntryLimits("receiver", manifest, outcomes)
    limits.restarted = set(restarted)
    return limits


def listing_at(without_outcome, finished=()):
    listing = Listing("sender", SimpleNamespace(outcomes=lambda: set(finished)), SimpleNamespace(), SimpleNamespace(kinds={index: "file" for index in range(without_outcome)}))
    listing.next_index = without_outcome
    return listing


def rejected_write(builder, attempt_outputs):
    chunk_started(builder, 0, [disposition(0, "write")])
    return builder.step("chunkFailed", "receiving", attempt_outputs, sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="writeFailed", via="writeFailed, count 1 or 2")


def chunk_failed(builder, entry_index, reason, outputs, state="paused", via=None):
    return builder.step("chunkFailed", state, outputs, via, sessionIdentifier=CONTROL, entryIndex=entry_index, chunkIndex=0, reason=reason)


def two_entries(identifier, created=True):
    builder = manifest_received(identifier, identifier, [FIRST_ENTRY, SECOND_ENTRY])
    if created:
        entry_created(builder, 0)
        entry_created(builder, 1)
    return builder


def second_stopped_creation():
    builder = two_entries("second-stopped-creation", created=False)
    entry_created(builder, 0, "paused", full_storage_pause(builder), "insufficientStorage or", "insufficientStorage")
    entry_created(builder, 1, "paused", via=None, result="insufficientStorage")
    return builder


def second_failed_chunk():
    builder = two_entries("second-failed-chunk")
    chunk_started(builder, 0, [disposition(0, "write")])
    chunk_started(builder, 1, [disposition(1, "write")])
    chunk_failed(builder, 0, "insufficientStorage", full_storage_pause(builder), via="insufficientStorage or")
    return chunk_failed(builder, 1, "insufficientStorage", [])


def third_write_failure_during_a_pause():
    builder = two_entries("third-write-failure-during-a-pause")
    for _ in range(2):
        rejection = [send(simple("chunkRejection", entryIndex=0, chunkIndex=0, reason="writeFailed")), trace("chunkRejected", entryIndex=0, chunkIndex=0, streamIndex=0, reason="writeFailed")]
        rejected_write(builder, rejection)
    chunk_started(builder, 0, [disposition(0, "write")])
    chunk_started(builder, 1, [disposition(1, "write")])
    chunk_failed(builder, 1, "storageUnavailable", full_storage_pause(builder, "storageUnavailable"), via="insufficientStorage or")
    return chunk_failed(builder, 0, "writeFailed", [])


def second_stopped_publication():
    builder = publishing("second-stopped-publication", "second-stopped-publication")
    chunk_started(builder, 1, [disposition(1, "write")])
    chunk_failed(builder, 1, "storageUnavailable", full_storage_pause(builder, "storageUnavailable"), via="insufficientStorage or")
    return builder.step("entryPublished", "paused", [], entryIndex=0, errorCode="storageUnavailable")


def commit_stopped_during_a_pause():
    builder = two_entries("commit-stopped-during-a-pause", created=False)
    failure = [plain("deletePartFiles", entryIndexes=[0]), builder.commit(record("entryOutcomeRecorded", entryIndex=0, outcome="failed", errorCode="pathRejected")), trace("entryFailed", entryIndex=0, errorCode="pathRejected")]
    outcome_commit = builder.commits
    entry_created(builder, 0, outputs=failure, result="pathRejected", via="pathRejected")
    entry_created(builder, 1, "paused", full_storage_pause(builder), "insufficientStorage or", "insufficientStorage")
    return builder.step("journalCommitted", "paused", [], commitIdentifier=outcome_commit, result="insufficientStorage")


def publication_during_a_lift():
    builder = publishing("publication-during-a-lift", "publication-during-a-lift")
    chunk_started(builder, 1, [disposition(1, "write")])
    chunk_failed(builder, 1, "insufficientStorage", full_storage_pause(builder), via="insufficientStorage or")
    builder.step("timerFired", "paused", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    available = 6144 + RESERVE_BYTES
    outputs = [trace("storageChecked", availableBytes=available), builder.commit(record("pauseChanged", pausedBy="receiver", reasons=[])), send(simple("transferContinue")), trace("transferContinued", pausedBy="receiver")]
    return builder.step("freeSpaceChecked", "receiving", outputs, availableBytes=available, bytesStillToAllocate=6144, via="at least")


def digest_from_before_lost_progress():
    builder = sending_all_acknowledged("digest-from-before-lost-progress", "digest-from-before-lost-progress")
    lose_control_with_a_data_stream(builder)
    reconnect_after_accept(builder, first_session=False)
    builder.message(resume_page(True, partial=[partial(1, 0, (0, 0))]), "sending", [trace("transferResumed"), list_from(0), open_session(1), start_chunk(0, 0)], via="no pause")
    return builder.step("entryDigestComputed", "sending", [], via="overtaken", entryIndex=0, entryDigest="0" * 64)


class EntryRuleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def walk(self, builder):
        walk_sequence(self.library, self.tables, builder)

    def assert_refused(self, builder, message):
        with self.assertRaisesRegex(WalkViolation, message):
            self.walk(builder)

    def test_every_planted_defect_is_refused_by_its_rule(self):
        for identifier, name, plant, message in PLANTED_ENTRY_DEFECTS:
            with self.subTest(identifier=identifier, defect=name):
                builder = builder_of(identifier)
                unchanged = list(builder.steps)
                plant(builder)
                builder.steps = [step if step in unchanged else {**step, "via": None} for step in builder.steps]

                self.assert_refused(builder, message)

    def test_every_sequence_of_the_entries_has_a_planted_defect(self):
        builders = entry_builders()

        self.assertEqual({builder.identifier for builder in builders}, {identifier for identifier, _, _, _ in PLANTED_ENTRY_DEFECTS})

    def test_every_sequence_of_the_entries_walks(self):
        for builder in entry_builders():
            with self.subTest(identifier=builder.identifier):
                self.walk(builder)

    def test_a_chunk_of_a_restarted_entry_is_not_written_before_its_file_exists(self):
        builder = builder_of("receiver-entry-digest-mismatch-restart-then-failure")
        position = next(position for position, step in enumerate(builder.steps) if step["input"]["kind"] == "entryCreated" and step["expectedOutputs"])
        started = builder.steps[position - 1]
        builder.steps[position - 1] = {**started, "expectedOutputs": [{**started["expectedOutputs"][0], "disposition": "write"}]}
        del builder.steps[position:]

        self.assert_refused(builder, r"gets write and its file is not created since the entry last started over")

    def test_a_second_storage_result_while_its_reason_is_in_force_gives_no_output(self):
        for builder_case in (second_stopped_creation, second_failed_chunk, third_write_failure_during_a_pause, second_stopped_publication, commit_stopped_during_a_pause):
            with self.subTest(case=builder_case.__name__):
                self.walk(builder_case())

    def test_a_second_storage_result_does_not_pause_again(self):
        for builder_case in (second_stopped_creation, second_failed_chunk, third_write_failure_during_a_pause, second_stopped_publication, commit_stopped_during_a_pause):
            with self.subTest(case=builder_case.__name__):
                builder = builder_case()
                reason = "storageUnavailable" if builder.steps[-1]["input"].get("reason", builder.steps[-1]["input"].get("errorCode")) in ("writeFailed", "storageUnavailable") else "insufficientStorage"
                builder.steps[-1] = {**builder.steps[-1], "expectedOutputs": full_storage_pause(builder, reason), "via": None}

                self.assert_refused(builder, r"0 table branches fit")

    def test_a_lift_publishes_no_entry_whose_publication_is_unanswered(self):
        builder = publication_during_a_lift()
        self.walk(builder)
        lift = builder.steps[-1]
        builder.steps[-1] = {**lift, "expectedOutputs": [*lift["expectedOutputs"], publish_entry(0)]}

        self.assert_refused(builder, r"publishEntry of entry 0 is written while an earlier one is unanswered")

    def test_a_digest_from_before_lost_progress_counts_for_nothing(self):
        builder = digest_from_before_lost_progress()
        self.walk(builder)
        answer = builder.steps[-1]
        builder.steps[-1] = {**answer, "expectedOutputs": [start_timer("entryBatch", 250)]}

        self.assert_refused(builder, r"input entryDigestComputed.*0 table branches fit")

        builder.steps[-1] = {**answer, "expectedOutputs": [compute_digest(0)]}

        self.assert_refused(builder, r"computeEntryDigest of entry 0 is not due")

    def test_the_counts_of_a_completed_transfer_agree_with_the_outcomes(self):
        for identifier, member, value in (("receiver-happy-path", "verifiedEntryCount", 1), ("receiver-happy-path", "receivedBytes", 2048), ("sender-happy-path", "failedEntryCount", 1)):
            with self.subTest(identifier=identifier, member=member):
                builder = builder_of(identifier)
                for step in builder.steps:
                    for output in step["expectedOutputs"]:
                        for entry in output.get("records", []):
                            if entry["kind"] == "transferEnded":
                                entry[member] = value

                self.assert_refused(builder, r"transferEnded records the counts")

    def test_the_answer_to_the_sender_carries_the_recorded_counts(self):
        builder = builder_of("receiver-happy-path")
        for step in builder.steps:
            for output in step["expectedOutputs"]:
                if output.get("message", {}).get("type") == "transferCompleted":
                    output["message"] = {**output["message"], "failedEntryCount": 1}

        self.assert_refused(builder, r"transferCompleted carries the counts")

    def test_the_sender_lists_only_below_768_entries_without_an_outcome(self):
        self.assertFalse(listing_at(768).is_due("sending"))
        self.assertTrue(listing_at(767).is_due("sending"))
        self.assertTrue(listing_at(768, finished=[0]).is_due("sending"))

    def test_a_listing_has_at_most_200_entries(self):
        limits = limits_with(0, 0)
        limits.check_input({"kind": "manifestEntriesListed", "entries": [{}] * 200})

        with self.assertRaisesRegex(LedgerViolation, r"a listing has 201 entries"):
            limits.check_input({"kind": "manifestEntriesListed", "entries": [{}] * 201})

    def test_the_receiver_goes_on_with_at_most_1024_unfinished_entries(self):
        limits_with(1024, 0).end_step({}, [], "receiving", True)
        limits_with(1025, 1).end_step({}, [], "receiving", True)
        limits_with(1025, 0).end_step({}, [], "ending", True)

        for limits in (limits_with(1025, 0), limits_with(1024, 0, restarted=[5000])):
            with self.assertRaisesRegex(LedgerViolation, r"goes on with 1025 unfinished entries"):
                limits.end_step({}, [], "receiving", True)


if __name__ == "__main__":
    unittest.main()
