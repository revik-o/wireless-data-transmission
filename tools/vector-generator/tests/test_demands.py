import unittest
from types import SimpleNamespace

from ledger_batch_members import Batch, BatchMembers
from ledger_part import LedgerViolation
from reliability_builder import close_session, plain
from reliability_documents import walk_sequence
from reliability_durability import DurabilityLog
from schema_validator import SchemaLibrary
from tests.demand_defects import CHANGED_STEPS, OMITTED_OUTPUTS, omit
from tests.test_report_checks import SCHEMAS, builder_of
from transition_tables import load_tables
from transition_walker import WalkViolation

DIGEST = "0" * 64


def batch_members(paused_by=(), streams=None, open_streams=(0,)):
    reasons = SimpleNamespace(of=lambda side: list(paused_by) if side == "receiver" else [])
    ledger = BatchMembers("receiver", SimpleNamespace(at_input=streams or {}, streams={}), SimpleNamespace(), SimpleNamespace(), reasons)
    ledger.open = {stream: Batch(stream, f"data-{stream}") for stream in open_streams}
    ledger.input_stream = None
    return ledger


def acknowledgement_of(*entries):
    message = {"type": "chunkAcknowledgementBatch", "acknowledgements": [{"entryIndex": entry, "chunkIndexRanges": ranges} for entry, ranges in entries]}
    return {"kind": "sendControlMessage", "sessionIdentifier": "control-1", "message": message}


def chunk_record(kind, *chunks):
    return {"kind": kind, "chunks": [{"entryIndex": entry, "chunkIndex": chunk, "chunkDigest": DIGEST} for entry, chunk in chunks]}


def received(kind, entry_index, chunk_index=0):
    return {"kind": kind, "entryIndex": entry_index, "chunkIndex": chunk_index, "sessionIdentifier": "control-1"}


class DemandTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def assert_refused(self, builder, message):
        with self.assertRaisesRegex(WalkViolation, message):
            walk_sequence(self.library, self.tables, builder)

    def test_each_omitted_output_is_refused(self):
        for identifier, kind_of_input, occurrence, label, message in OMITTED_OUTPUTS:
            with self.subTest(identifier=identifier, omitted=label):
                builder = builder_of(identifier)
                omit(builder, kind_of_input, occurrence, label)

                self.assert_refused(builder, message)

    def test_each_changed_step_is_refused(self):
        for identifier, name, plant, message in CHANGED_STEPS:
            with self.subTest(identifier=identifier, defect=name):
                builder = builder_of(identifier)
                plant(builder)

                self.assert_refused(builder, message)


class BatchCloseTest(unittest.TestCase):
    def test_a_first_pause_that_leaves_a_batch_open_is_refused(self):
        ledger = batch_members(paused_by=("userRequested",))

        with self.assertRaisesRegex(LedgerViolation, "a first pause closes the batches"):
            ledger.check_batches_that_must_close({"kind": "userCommand"}, [])

    def test_a_start_in_a_pause_has_no_batch_to_close(self):
        batch_members(paused_by=("userRequested",), open_streams=()).check_batches_that_must_close({"kind": "started"}, [])

    def test_an_ended_session_that_leaves_its_batch_open_is_refused(self):
        ledger = batch_members(streams={"data-1": 1}, open_streams=(1,))

        with self.assertRaisesRegex(LedgerViolation, "ends and closes their batches"):
            ledger.check_batches_that_must_close({"kind": "chunkStarted"}, [close_session("data-1"), plain("flushFiles")])


class DurabilityEdgeTest(unittest.TestCase):
    def test_a_batch_that_a_chunk_of_a_finished_entry_fills_is_acknowledged_in_the_same_step(self):
        log = DurabilityLog()
        outcome = {"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": "entryOutcomeRecorded", "entryIndex": 0, "outcome": "failed"}]}
        log.check_step(received("chunkVerified", 0), [outcome, acknowledgement_of((0, [[0, 0]]))])

    def test_a_chunk_that_failed_without_a_rejection_is_acknowledged_in_the_same_step(self):
        DurabilityLog().check_step(received("chunkFailed", 3), [acknowledgement_of((3, [[0, 0]]))])

    def test_a_restart_in_the_records_of_a_start_takes_the_chunks_of_the_entry_away(self):
        for kind in ("entryRestartApplied", "entryProgressLost"):
            with self.subTest(kind=kind):
                log = DurabilityLog()
                records = [chunk_record("chunksVerified", (0, 0)), {"kind": kind, "entryIndex": 0}]
                log.check_step({"kind": "started", "records": records}, [])

                with self.assertRaises(WalkViolation):
                    log.check_step({"kind": "timerFired"}, [acknowledgement_of((0, [[0, 0]]))])

    def test_a_restart_in_the_records_of_a_start_keeps_the_chunks_of_another_entry(self):
        log = DurabilityLog()
        records = [chunk_record("chunksVerified", (0, 0), (1, 0)), {"kind": "entryProgressLost", "entryIndex": 0}]
        log.check_step({"kind": "started", "records": records}, [])

        log.check_step({"kind": "timerFired"}, [acknowledgement_of((1, [[0, 0]]))])
