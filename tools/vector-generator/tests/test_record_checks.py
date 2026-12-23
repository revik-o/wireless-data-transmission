import unittest
from pathlib import Path

from ledger_manifest import ManifestSizes
from message_bases import manifest_entry
from reliability_builder import CONTROL, DATA_SESSIONS, SECOND_DATA, cancel_timer, close_session, plain
from reliability_catalog import all_builders
from reliability_documents import walk_sequence
from reliability_messages import FIRST_ENTRY, manifest_batch
from schema_validator import SchemaLibrary
from transition_tables import load_tables
from transition_walker import WalkViolation
from walk_ledger import LedgerViolation, WalkLedger

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
BEFORE_ANY_BATCH = "receiver-chunk-before-the-decision-closes-its-session"
AFTER_A_REFUSED_BATCH = "receiver-chunk-after-a-refused-batch-before-the-decision-closes-its-session"
ONE_WAITING_STREAM = "receiver-manifest-completes-without-a-waited-entry"
TWO_WAITING_STREAMS = "receiver-manifest-completes-with-two-waiting-streams"
ACCEPTED_AFTER_WAITING = "receiver-chunk-waits-for-an-unlisted-entry"
DATA_ONE = DATA_SESSIONS[1]
SESSIONS = {CONTROL: 0, DATA_ONE: 1, SECOND_DATA: 2}
CHUNK_BYTES = 8388608


def builder_of(identifier):
    return next(builder for builder in all_builders() if builder.identifier == identifier)


def positions_of(builder, kind):
    return [position for position, step in enumerate(builder.steps) if step["input"]["kind"] == kind]


def completing_position(builder):
    return next(position for position in positions_of(builder, "controlMessageReceived") if builder.steps[position]["input"]["message"]["manifestComplete"])


class RecordRefusalSequenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def walk(self, builder):
        return walk_sequence(self.library, self.tables, builder)

    def assert_refused(self, builder, message):
        with self.assertRaisesRegex(WalkViolation, message):
            self.walk(builder)

    def with_outputs(self, builder, position, change):
        step = builder.steps[position]
        builder.steps[position] = {**step, "expectedOutputs": change(list(step["expectedOutputs"]))}
        return builder

    def test_the_machine_gets_no_chunk_before_the_decision(self):
        for identifier in (BEFORE_ANY_BATCH, AFTER_A_REFUSED_BATCH):
            with self.subTest(case=identifier):
                builder = builder_of(identifier)
                position = positions_of(builder, "sessionClosed")[0]
                chunk = {"kind": "chunkStarted", "sessionIdentifier": CONTROL, "entryIndex": 0, "chunkIndex": 0, "monotonicMilliseconds": 2000, "uptimeMilliseconds": 502000}
                builder.steps[position] = {"input": chunk, "expectedOutputs": [], "state": "deciding", "via": None}

                self.assert_refused(builder, "the driver refuses the chunk")

    def test_the_machine_gets_no_unlisted_chunk_on_the_control_session(self):
        builder = builder_of(ACCEPTED_AFTER_WAITING)
        position = positions_of(builder, "chunkStarted")[0]
        builder.steps[position]["input"]["sessionIdentifier"] = CONTROL
        builder.steps[position]["expectedOutputs"][0]["sessionIdentifier"] = CONTROL

        self.assert_refused(builder, "the driver refuses the chunk")

    def test_the_step_of_the_completing_batch_closes_no_session(self):
        builder = builder_of(ONE_WAITING_STREAM)
        self.with_outputs(builder, completing_position(builder), lambda outputs: outputs + [close_session(DATA_ONE, "abort", "protocolViolation"), cancel_timer("acknowledgementBatch1"), plain("flushFiles", flushIdentifier=1, entryIndexes=[0])])

        self.assert_refused(builder, "0 table branches")

    def test_the_refused_stream_is_the_next_input_after_the_batch(self):
        builder = builder_of(ONE_WAITING_STREAM)
        del builder.steps[positions_of(builder, "sessionClosed")[0]]

        self.assert_refused(builder, "the driver refuses the waiting record of data-1 first")

    def test_a_sequence_may_not_end_before_the_refused_stream_is_closed(self):
        builder = builder_of(ONE_WAITING_STREAM)
        builder.steps = builder.steps[:completing_position(builder) + 1]

        self.assert_refused(builder, "the sequence ends before")

    def test_the_session_of_a_refused_record_ends_with_protocol_violation(self):
        builder = builder_of(ONE_WAITING_STREAM)
        position = positions_of(builder, "sessionClosed")[0]
        builder.steps[position]["input"]["reason"] = "peerClosed"
        builder.steps[position]["expectedOutputs"][0]["reason"] = "peerClosed"

        self.assert_refused(builder, "the driver refuses the waiting record of data-1 first")

    def test_waiting_streams_are_closed_in_ascending_stream_index_and_not_in_the_order_they_began_to_wait(self):
        builder = builder_of(TWO_WAITING_STREAMS)
        first, second = positions_of(builder, "sessionClosed")
        builder.steps[first], builder.steps[second] = builder.steps[second], builder.steps[first]

        self.assert_refused(builder, "the driver refuses the waiting record of data-1 first")

    def test_one_stream_is_finished_before_the_next(self):
        builder = builder_of(TWO_WAITING_STREAMS)
        del builder.steps[positions_of(builder, "sessionClosed")[1]]

        self.assert_refused(builder, "the driver refuses the waiting record of data-2 first")

    def test_the_batch_of_an_ended_stream_is_flushed_when_its_timer_is_cancelled(self):
        builder = builder_of(ONE_WAITING_STREAM)
        self.with_outputs(builder, positions_of(builder, "sessionClosed")[0], lambda outputs: [output for output in outputs if output["kind"] != "flushFiles"])

        self.assert_refused(builder, "needs one flushFiles")

    def test_an_ended_stream_leaves_no_batch_open(self):
        builder = builder_of(ONE_WAITING_STREAM)
        self.with_outputs(builder, positions_of(builder, "sessionClosed")[0], lambda outputs: outputs[:1])

        self.assert_refused(builder, "0 table branches")

    def test_the_machine_gets_one_chunk_started_for_a_waiting_record(self):
        builder = builder_of(ACCEPTED_AFTER_WAITING)
        chunk = builder.steps[positions_of(builder, "chunkStarted")[0]]
        builder.step("chunkStarted", "receiving", chunk["expectedOutputs"], sessionIdentifier=DATA_ONE, entryIndex=1, chunkIndex=0)

        self.assert_refused(builder, "gets no other one")

    def test_the_driver_takes_no_later_record_of_a_waiting_session(self):
        builder = builder_of(ACCEPTED_AFTER_WAITING)
        position = positions_of(builder, "chunkStarted")[0]
        builder.steps = builder.steps[:position + 1]
        builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=0, disposition="wait")], sessionIdentifier=DATA_ONE, entryIndex=0, chunkIndex=0)

        self.assert_refused(builder, "takes no later record")


class RecordRefusalTableTest(unittest.TestCase):
    def setUp(self):
        self.rows = load_tables()["receiver"]["rows"]

    def test_the_machine_has_a_chunk_row_only_before_the_resume(self):
        closing = [row for row in self.rows if "chunkStarted" in row["inputs"] and any(action.startswith("closeSession") for action in row.get("actions", []))]

        self.assertEqual([(23, ["waitingForSender", "resuming"], ["closeSession:abort/protocolViolation", "loseControl"])], [(row["sourceRow"], row["states"], row["actions"]) for row in closing])

    def test_a_manifest_batch_closes_no_session(self):
        branches = next(row for row in self.rows if row["sourceRow"] == 24)["branches"]

        self.assertEqual([], [action for branch in branches for action in branch["actions"] if action.startswith(("closeSession", "closeBatch"))])


def chunk_input(session, entry_index, chunk_index=0):
    return {"kind": "chunkStarted", "sessionIdentifier": session, "entryIndex": entry_index, "chunkIndex": chunk_index, "monotonicMilliseconds": 1}


def listing_outputs(entries, complete):
    return [{"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": "manifestEntriesReceived", "entries": entries, "manifestComplete": complete}]}]


class ListingAndRefusalLedgerTest(unittest.TestCase):
    def ledger_with(self, entries, complete=True):
        ledger = WalkLedger("receiver", {"maximumParallelStreams": 4})
        ledger.observe_outputs({"kind": "controlMessageReceived"}, listing_outputs(entries, complete), {})
        return ledger

    def assert_refused(self, ledger, step_input):
        with self.assertRaisesRegex(LedgerViolation, "the driver refuses the chunk"):
            ledger.observe_input(step_input, "receiving", SESSIONS)

    def test_a_batch_without_its_commit_lists_nothing(self):
        ledger = WalkLedger("receiver", {"maximumParallelStreams": 4})
        ledger.observe_input({"kind": "controlMessageReceived", "message": manifest_batch([FIRST_ENTRY]), "sessionIdentifier": CONTROL, "monotonicMilliseconds": 1}, "deciding", SESSIONS)

        self.assertEqual({}, ledger.manifest.sizes)
        self.assertEqual({"manifestBatch": "new"}, ledger.required({"kind": "controlMessageReceived", "message": manifest_batch([FIRST_ENTRY])}, "receiving"))

    def test_the_commit_of_the_batch_lists_its_entries(self):
        ledger = self.ledger_with([FIRST_ENTRY])

        ledger.observe_input(chunk_input(CONTROL, 0), "receiving", SESSIONS)

    def test_a_chunk_index_at_the_chunk_count_is_refused_and_the_one_below_it_is_not(self):
        entry = manifest_entry(0, 0, "a.bin", "file", CHUNK_BYTES + 1)

        self.ledger_with([entry]).observe_input(chunk_input(CONTROL, 0, 1), "receiving", SESSIONS)
        self.assert_refused(self.ledger_with([entry]), chunk_input(CONTROL, 0, 2))

    def test_a_chunk_of_a_directory_is_refused(self):
        self.assert_refused(self.ledger_with([manifest_entry(0, 0, "folder", "directory", 0)]), chunk_input(CONTROL, 0))

    def test_a_chunk_of_an_entry_that_a_complete_manifest_does_not_list_is_refused_on_a_data_stream(self):
        self.assert_refused(self.ledger_with([FIRST_ENTRY]), chunk_input(DATA_ONE, 9))

    def test_a_waiting_record_that_the_entry_refuses_is_closed_after_the_batch(self):
        ledger = self.ledger_with([FIRST_ENTRY], False)
        ledger.observe_input(chunk_input(DATA_ONE, 1, 1), "receiving", SESSIONS)
        ledger.observe_outputs({"kind": "controlMessageReceived"}, listing_outputs([manifest_entry(1, 1, "b.jpg", "file", 10)], False), {})

        self.assertEqual([DATA_ONE], ledger.records.owed_closes)

    def test_a_waiting_record_is_dropped_with_its_session(self):
        ledger = self.ledger_with([FIRST_ENTRY], False)
        ledger.observe_input(chunk_input(DATA_ONE, 1), "receiving", SESSIONS)
        ledger.observe_input({"kind": "sessionClosed", "sessionIdentifier": DATA_ONE, "monotonicMilliseconds": 2}, "receiving", SESSIONS)
        ledger.observe_outputs({"kind": "controlMessageReceived"}, listing_outputs([], True), {})

        self.assertEqual([], ledger.records.owed_closes)


class ChunkOutputCheckTest(unittest.TestCase):
    def ledger_with_entries(self):
        sizes = ManifestSizes("sender")
        sizes.add_entries([manifest_entry(0, 0, "a.bin", "file", CHUNK_BYTES + 1), manifest_entry(1, 0, "b", "directory")], True)
        return sizes

    def observe(self, sizes, kind, entry_index, chunk_index):
        sizes.observe_outputs({"kind": "timerFired"}, [plain(kind, entryIndex=entry_index, chunkIndex=chunk_index)], {})

    def test_a_chunk_below_the_count_of_a_listed_file_is_accepted(self):
        for kind in ("startChunk", "hashChunk"):
            with self.subTest(kind=kind):
                self.observe(self.ledger_with_entries(), kind, 0, 1)

    def test_a_chunk_that_is_no_chunk_of_a_listed_file_is_a_violation(self):
        for kind in ("startChunk", "hashChunk"):
            for name, entry_index, chunk_index in (("chunk at the count", 0, 2), ("directory", 1, 0), ("unlisted entry", 2, 0)):
                with self.subTest(kind=kind, case=name), self.assertRaisesRegex(LedgerViolation, "no chunk of a listed file"):
                    self.observe(self.ledger_with_entries(), kind, entry_index, chunk_index)

    def test_the_count_is_the_one_after_a_restart(self):
        for kind in ("startChunk", "hashChunk"):
            with self.subTest(kind=kind), self.assertRaisesRegex(LedgerViolation, "after restarts"):
                sizes = self.ledger_with_entries()
                sizes.apply_restart({"entryIndex": 0, "restartCount": 1, "sizeBytes": 5000})
                self.observe(sizes, kind, 0, 1)


if __name__ == "__main__":
    unittest.main()
