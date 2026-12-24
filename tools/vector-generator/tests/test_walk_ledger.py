import unittest
from pathlib import Path

from blake3_reference import blake3
from generated_file_data import generated_bytes
from reliability_catalog import all_builders, build_reliability
from reliability_documents import walk_sequence
from resume_journal_digest_cases import SMALL_BYTES, journal_digest_cases
from schema_validator import SchemaLibrary
from transition_tables import load_tables
from transition_walker import WalkViolation
from reliability_durability import DurabilityLog
from walk_ledger import LedgerViolation, WalkLedger

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
SESSIONS = {"control-1": 0, "data-1": 1}


def pause_input(time):
    return {"kind": "controlMessageReceived", "message": {"type": "transferPause", "reason": "userRequested"}, "monotonicMilliseconds": time, "sessionIdentifier": "control-1"}


def acknowledgement_input(time, session="control-1"):
    return {"kind": "controlMessageReceived", "message": {"type": "chunkAcknowledgementBatch", "acknowledgements": [{"entryIndex": 0, "chunkIndexRanges": [[0, 0]]}]}, "monotonicMilliseconds": time, "sessionIdentifier": session}


def progress_input(time, stream=1):
    return {"kind": "timerFired", "timerName": f"streamProgress{stream}", "monotonicMilliseconds": time}


class PauseRateTest(unittest.TestCase):
    def ledger_with_pauses(self, count):
        ledger = WalkLedger("sender", {"maximumParallelStreams": 4})
        for number in range(count):
            ledger.observe_input(pause_input(number), "sending", SESSIONS)
        return ledger

    def test_the_61st_message_inside_60000_ms_is_past_the_rate(self):
        ledger = self.ledger_with_pauses(60)

        self.assertEqual({"pauseRate": "past"}, ledger.required(pause_input(59999), "sending"))

    def test_the_61st_message_exactly_60000_ms_after_the_first_is_within_the_rate(self):
        ledger = self.ledger_with_pauses(60)

        self.assertEqual({"pauseRate": "within"}, ledger.required(pause_input(60000), "sending"))

    def test_the_60th_message_is_within_the_rate(self):
        ledger = self.ledger_with_pauses(59)

        self.assertEqual({"pauseRate": "within"}, ledger.required(pause_input(59), "sending"))

    def test_a_pause_in_a_state_without_the_rate_rule_is_not_counted(self):
        ledger = WalkLedger("sender", {"maximumParallelStreams": 4})
        for number in range(70):
            ledger.observe_input(pause_input(number), "connecting", SESSIONS)

        self.assertEqual({}, ledger.required(pause_input(80), "connecting"))


class StallTest(unittest.TestCase):
    def ledger_with_other_progress(self):
        ledger = WalkLedger("sender", {"maximumParallelStreams": 4})
        ledger.observe_input(acknowledgement_input(1000), "sending", SESSIONS)
        return ledger

    def test_a_stall_while_another_stream_progresses_counts(self):
        self.assertEqual({"stall": "another"}, self.ledger_with_other_progress().required(progress_input(31000), "sending"))

    def test_a_stall_without_other_progress_is_not_counted(self):
        self.assertEqual({"stall": "none"}, self.ledger_with_other_progress().required(progress_input(31001), "sending"))

    def test_the_third_stall_in_a_row_retires_the_stream(self):
        ledger = self.ledger_with_other_progress()
        for time in (31000, 31000):
            required = ledger.required(progress_input(time), "sending")
            ledger.observe_timer(progress_input(time), required)

        self.assertEqual({"stall": "third"}, ledger.required(progress_input(31000), "sending"))

    def test_an_acknowledgement_on_the_stream_resets_its_count(self):
        ledger = self.ledger_with_other_progress()
        for time in (31000, 31000):
            required = ledger.required(progress_input(time), "sending")
            ledger.observe_timer(progress_input(time), required)
        ledger.observe_input(acknowledgement_input(31000, "data-1"), "sending", SESSIONS)

        self.assertEqual({"stall": "another"}, ledger.required(progress_input(31000), "sending"))


class GrowthTest(unittest.TestCase):
    def trial_ledger(self, window_bytes):
        ledger = WalkLedger("sender", {"maximumParallelStreams": 4})
        ledger.streams.window_counts, ledger.streams.rate, ledger.streams.trial, ledger.streams.window_bytes = True, 1000, 1, window_bytes
        return ledger

    def test_exactly_115_percent_of_the_rate_is_kept(self):
        self.assertEqual("opens", self.trial_ledger(1150).streams.growth_outcome())

    def test_one_byte_below_115_percent_is_rejected(self):
        self.assertEqual("rejected", self.trial_ledger(1149).streams.growth_outcome())

    def test_a_window_that_does_not_count_changes_nothing(self):
        ledger = self.trial_ledger(1)
        ledger.streams.window_counts = False

        self.assertEqual("notCounted", ledger.streams.growth_outcome())

    def test_growth_that_opens_another_stream_than_the_lowest_free_one_is_rejected(self):
        ledger = self.trial_ledger(1150)

        with self.assertRaises(LedgerViolation):
            ledger.observe_outputs({"kind": "timerFired", "timerName": "growthWindow", "monotonicMilliseconds": 1}, [{"kind": "openSession", "streamIndex": 2}], {"growth": "opens"})

    def test_a_stream_that_the_decision_does_not_allow_is_not_opened(self):
        ledger = self.trial_ledger(1150)
        ledger.streams.agreed = 2
        ledger.streams.open_streams.add(1)

        self.assertEqual("atMaximum", ledger.streams.growth_outcome())


def failed_input(chunk_index=0):
    return {"kind": "chunkFailed", "reason": "writeFailed", "entryIndex": 0, "chunkIndex": chunk_index, "monotonicMilliseconds": 1}


def write_failure(count):
    return {"writeCount": count, "entryState": "open", "failureReason": "writeFailed"}


class WriteFailureTest(unittest.TestCase):
    def failing_ledger(self, failures):
        ledger = WalkLedger("receiver", {"maximumParallelStreams": 4})
        for _ in range(failures):
            ledger.observe_outputs(failed_input(), [], ledger.required(failed_input(), "receiving"))
        return ledger

    def test_the_third_write_failure_of_one_chunk_is_the_third(self):
        self.assertEqual(write_failure("low"), self.failing_ledger(1).required(failed_input(), "receiving"))
        self.assertEqual(write_failure("third"), self.failing_ledger(2).required(failed_input(), "receiving"))

    def test_the_count_is_per_chunk(self):
        self.assertEqual(write_failure("low"), self.failing_ledger(2).required(failed_input(1), "receiving"))

    def test_a_verified_chunk_keeps_its_count(self):
        ledger = self.failing_ledger(2)
        ledger.batches.dispositions[("control-1", 0, 0)] = "write"
        ledger.observe_input({"kind": "chunkVerified", "entryIndex": 0, "chunkIndex": 0, "sessionIdentifier": "control-1", "monotonicMilliseconds": 2}, "receiving", SESSIONS)

        self.assertEqual(write_failure("third"), ledger.required(failed_input(), "receiving"))

    def test_the_commit_of_its_verification_clears_the_count(self):
        ledger = self.failing_ledger(2)
        ledger.batches.committing[1] = [(0, 0)]
        ledger.observe_input({"kind": "journalCommitted", "commitIdentifier": 1, "result": "committed", "monotonicMilliseconds": 3}, "receiving", SESSIONS)

        self.assertEqual(write_failure("low"), ledger.required(failed_input(), "receiving"))

    def test_an_entry_outcome_and_an_entry_restart_clear_the_counts_of_the_entry(self):
        for kind, expected in (("entryOutcomeRecorded", {"entryState": "settled"}), ("entryRestartApplied", write_failure("low"))):
            with self.subTest(kind=kind):
                ledger = self.failing_ledger(2)
                ledger.observe_outputs({"kind": "chunkVerified", "monotonicMilliseconds": 2}, [{"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": kind, "entryIndex": 0, "outcome": "failed", "restartCount": 1, "sizeBytes": 1}]}], {})

                self.assertEqual({}, ledger.writes.failures)
                self.assertEqual(expected, ledger.required(failed_input(), "receiving"))

    def test_a_lifted_receiver_pause_clears_the_counts_and_a_lifted_sender_pause_does_not(self):
        for paused_by, expected in (("receiver", "low"), ("sender", "third")):
            with self.subTest(paused_by=paused_by):
                ledger = self.failing_ledger(2)
                ledger.writes.reasons = ["storageUnavailable"]
                ledger.observe_outputs({"kind": "userCommand", "monotonicMilliseconds": 2}, [{"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": "pauseChanged", "pausedBy": paused_by, "reasons": []}]}], {})

                self.assertEqual(write_failure(expected), ledger.required(failed_input(), "receiving"))

    def test_a_failed_flush_counts_each_chunk_of_its_batch(self):
        ledger = self.failing_ledger(2)
        ledger.batches.flushing[1] = [(0, 0), (1, 0)]
        flushed = {"kind": "filesFlushed", "flushIdentifier": 1, "result": "writeFailed", "monotonicMilliseconds": 3}

        self.assertEqual({"writeCount": "third", "commitPause": "new"}, ledger.required(flushed, "receiving"))
        fresh = WalkLedger("receiver", {"maximumParallelStreams": 4})
        fresh.batches.flushing[1] = [(0, 0), (1, 0)]
        self.assertEqual({"writeCount": "low", "commitPause": "new"}, fresh.required(flushed, "receiving"))

    def test_the_sender_has_no_write_failure_count(self):
        self.assertEqual({}, WalkLedger("sender", {"maximumParallelStreams": 4}).required(failed_input(), "sending"))


class StaleSessionTest(unittest.TestCase):
    def test_an_input_of_a_closed_session_is_stale_until_the_identifier_is_reused(self):
        ledger = WalkLedger("receiver", {"maximumParallelStreams": 4})
        ledger.observe_input({"kind": "sessionClosed", "sessionIdentifier": "control-1", "monotonicMilliseconds": 1}, "receiving", SESSIONS)
        late = {"kind": "chunkVerified", "sessionIdentifier": "control-1", "monotonicMilliseconds": 2}

        self.assertTrue(ledger.is_stale(late))
        ledger.observe_input({"kind": "sessionOpened", "sessionIdentifier": "control-1", "streamIndex": 0, "monotonicMilliseconds": 3}, "waitingForSender", SESSIONS)
        self.assertFalse(ledger.is_stale(late))


class ChangedVectorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = SchemaLibrary(SCHEMAS)
        cls.tables = load_tables()

    def builder(self, identifier):
        return next(builder for builder in all_builders() if builder.identifier == identifier)

    def test_a_pause_past_the_rate_that_is_ignored_is_rejected(self):
        builder = self.builder("sender-pause-rate-past-60-in-60-seconds")
        last = builder.steps[-1]
        builder.steps[-1] = {**last, "expectedOutputs": [], "state": "resuming"}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)

    def test_the_60th_pause_that_fails_the_transfer_is_rejected(self):
        builder = self.builder("receiver-pause-rate-past-60-in-60-seconds")
        failing = builder.steps[-1]
        builder.steps[-2] = {**builder.steps[-2], "expectedOutputs": failing["expectedOutputs"], "state": failing["state"]}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)

    def test_a_rejected_growth_stream_that_is_kept_is_rejected(self):
        builder = self.builder("sender-growth-rejects-the-stream-below-115-percent")
        position = next(index for index, step in enumerate(builder.steps) if any(output["kind"] == "closeSession" and output["mode"] == "graceful" for output in step["expectedOutputs"]))
        step = builder.steps[position]
        builder.steps[position] = {**step, "expectedOutputs": [output for output in step["expectedOutputs"] if output["kind"] != "closeSession"]}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)


    def test_a_flush_rejection_without_its_trace_is_rejected(self):
        builder = self.builder("receiver-storage-that-fails-every-flush-pauses-at-the-third-failed-flush")
        position = next(index for index, step in enumerate(builder.steps) if step["input"]["kind"] == "filesFlushed")
        step = builder.steps[position]
        builder.steps[position] = {**step, "expectedOutputs": [output for output in step["expectedOutputs"] if output["kind"] != "emitTrace"]}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)

    def test_a_third_flush_failure_that_still_rejects_the_chunk_is_rejected(self):
        builder = self.builder("receiver-storage-that-fails-every-flush-pauses-at-the-third-failed-flush")
        position = max(index for index, step in enumerate(builder.steps) if step["input"]["kind"] == "filesFlushed")
        earlier = next(step for step in builder.steps if step["input"]["kind"] == "filesFlushed")
        builder.steps[position] = {**builder.steps[position], "expectedOutputs": earlier["expectedOutputs"], "state": "receiving"}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)

    def test_a_repeated_batch_that_gives_an_output_is_not_a_default_reaction(self):
        builder = self.builder("receiver-repeated-manifest-batches-act-on-new-entries-only")
        position = next(index for index, step in enumerate(builder.steps) if not step["expectedOutputs"] and step["input"]["kind"] == "controlMessageReceived")
        step = builder.steps[position]
        builder.steps[position] = {**step, "expectedOutputs": [{"kind": "emitTrace", "event": "journalCommitted", "chunkCount": 0}]}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)


    def chunk_disposition_steps(self, builder):
        return [position for position, step in enumerate(builder.steps) if any(output["kind"] == "setChunkDisposition" for output in step["expectedOutputs"])]

    def with_disposition(self, position, disposition):
        builder = self.builder("receiver-a-chunk-is-compared-only-after-its-commit")
        step = builder.steps[position]
        outputs = [{**output, "disposition": disposition} for output in step["expectedOutputs"]]
        builder.steps[position] = {**step, "expectedOutputs": outputs}
        return builder

    def test_a_chunk_that_is_not_committed_yet_is_not_compared(self):
        positions = self.chunk_disposition_steps(self.builder("receiver-a-chunk-is-compared-only-after-its-commit"))

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, self.with_disposition(positions[1], "compare"))

    def test_a_committed_chunk_is_not_written_again(self):
        positions = self.chunk_disposition_steps(self.builder("receiver-a-chunk-is-compared-only-after-its-commit"))

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, self.with_disposition(positions[-1], "write"))


    def test_a_waiting_chunk_that_gets_no_disposition_when_its_batch_finishes_is_rejected(self):
        builder = self.builder("receiver-a-chunk-is-compared-only-after-its-commit")
        position = self.chunk_disposition_steps(builder)[-1]
        step = builder.steps[position]
        builder.steps[position] = {**step, "expectedOutputs": [output for output in step["expectedOutputs"] if output["kind"] != "setChunkDisposition"]}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)

    def test_the_disposition_after_a_batch_result_follows_the_result(self):
        for identifier, wrong in (("receiver-a-waiting-chunk-is-written-after-a-failed-flush", "compare"), ("receiver-a-waiting-chunk-is-discarded-after-a-storage-result", "write")):
            with self.subTest(identifier=identifier):
                builder = self.builder(identifier)
                position = self.chunk_disposition_steps(builder)[-1]
                step = builder.steps[position]
                builder.steps[position] = {**step, "expectedOutputs": [{**output, "disposition": wrong} if output["kind"] == "setChunkDisposition" else output for output in step["expectedOutputs"]]}

                with self.assertRaises(WalkViolation):
                    walk_sequence(self.library, self.tables, builder)


class ManifestSizeTest(unittest.TestCase):
    def receiver_with_entries(self):
        ledger = WalkLedger("receiver", {"maximumParallelStreams": 4})
        self.list_entries(ledger, [{"entryIndex": 0, "sizeBytes": 10}, {"entryIndex": 1, "sizeBytes": 20}], False)
        return ledger

    def list_entries(self, ledger, entries, complete):
        outputs = [{"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": "manifestEntriesReceived", "entries": entries, "manifestComplete": complete}]}]
        ledger.observe_outputs({"kind": "controlMessageReceived", "monotonicMilliseconds": 1}, outputs, {})

    def batch(self, indexes, complete):
        return {"kind": "controlMessageReceived", "message": {"type": "manifestBatch", "entries": [{"entryIndex": index, "sizeBytes": 1} for index in indexes], "manifestComplete": complete}, "monotonicMilliseconds": 2}

    def test_a_batch_without_a_new_entry_and_a_new_completion_is_a_repeat(self):
        ledger = self.receiver_with_entries()

        self.assertEqual({"manifestBatch": "repeat"}, ledger.required(self.batch([0, 1], False), "receiving"))
        self.assertEqual({"manifestBatch": "repeat"}, ledger.required(self.batch([], False), "receiving"))
        self.assertEqual({"manifestBatch": "new"}, ledger.required(self.batch([1, 2], False), "receiving"))
        self.assertEqual({"manifestBatch": "new"}, ledger.required(self.batch([0, 1], True), "receiving"))

    def test_a_completion_that_is_known_already_is_a_repeat(self):
        ledger = self.receiver_with_entries()
        self.list_entries(ledger, [], True)

        self.assertEqual({"manifestBatch": "repeat"}, ledger.required(self.batch([], True), "receiving"))

    def restart(self, size_bytes, count=1):
        return {"kind": "controlMessageReceived", "message": {"type": "entryRestart", "entryIndex": 1, "restartCount": count, "sizeBytes": size_bytes}, "monotonicMilliseconds": 3}

    def test_an_entry_restart_is_stale_applied_or_past_the_size_sum_limit(self):
        ledger = self.receiver_with_entries()
        limit = 2**53 - 1

        self.assertEqual({"entryRestart": "applied"}, ledger.required(self.restart(limit - 10), "waitingForSender"))
        self.assertEqual({"entryRestart": "limit"}, ledger.required(self.restart(limit - 9), "waitingForSender"))
        ledger.manifest.restarts[1] = 1
        self.assertEqual({"entryRestart": "stale"}, ledger.required(self.restart(limit), "waitingForSender"))

    def sender_with_entries(self):
        ledger = WalkLedger("sender", {"maximumParallelStreams": 4})
        ledger.observe_input({"kind": "manifestEntriesListed", "entries": [{"entryIndex": 0, "sizeBytes": 10}, {"entryIndex": 1, "sizeBytes": 20}], "listingComplete": True, "monotonicMilliseconds": 1}, "sending", SESSIONS)
        return ledger

    def changed(self, size_bytes):
        return {"kind": "chunkReadFailed", "reason": "sourceChanged", "entryIndex": 1, "chunkIndex": 0, "sizeBytes": size_bytes, "monotonicMilliseconds": 4}

    def test_a_source_change_is_a_restart_a_size_sum_failure_or_unavailable_by_the_count_first(self):
        ledger = self.sender_with_entries()
        limit = 2**53 - 1

        self.assertEqual({"restart": "restarts", "entry": "open"}, ledger.required(self.changed(limit - 10), "sending"))
        self.assertEqual({"restart": "limit", "entry": "open"}, ledger.required(self.changed(limit - 9), "sending"))
        ledger.manifest.restarts[1] = 3
        self.assertEqual({"restart": "unavailable", "entry": "open"}, ledger.required(self.changed(limit), "sending"))

    def test_a_restart_that_the_size_sum_forbids_is_rejected_when_the_outputs_restart(self):
        ledger = self.sender_with_entries()
        outputs = [{"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": "entryRestarted", "entryIndex": 1, "restartCount": 1, "sizeBytes": 2**53}]}]

        with self.assertRaises(LedgerViolation):
            ledger.observe_outputs(self.changed(2**53), outputs, {"restart": "limit"})


class DurabilityLogTest(unittest.TestCase):
    ACKNOWLEDGEMENT = {"kind": "sendControlMessage", "sessionIdentifier": "control-1", "message": {"type": "chunkAcknowledgementBatch", "acknowledgements": [{"entryIndex": 0, "chunkIndexRanges": [[0, 0]]}]}}

    def committed_log(self):
        log = DurabilityLog()
        log.check_step({"kind": "timerFired"}, [{"kind": "flushFiles", "flushIdentifier": 1, "entryIndexes": [0]}])
        log.check_step({"kind": "filesFlushed", "flushIdentifier": 1}, [{"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": "chunksVerified", "chunks": [{"entryIndex": 0, "chunkIndex": 0, "chunkDigest": "d"}]}]}])
        log.check_step({"kind": "journalCommitted", "commitIdentifier": 1, "result": "committed"}, [self.ACKNOWLEDGEMENT])
        return log

    def test_a_committed_chunk_is_acknowledged_again_without_a_new_commit(self):
        self.committed_log().check_step({"kind": "timerFired"}, [self.ACKNOWLEDGEMENT])

    def test_a_chunk_whose_data_was_dropped_needs_a_new_commit_before_its_acknowledgement(self):
        drops = (
            [{"kind": "commitJournal", "commitIdentifier": 2, "records": [{"kind": kind, "entryIndex": 0}]}] for kind in ("entryRestartApplied", "entryRestarted", "entryProgressLost")
        )
        for outputs in (*drops, [{"kind": "deletePartFiles", "entryIndexes": [0]}], [{"kind": "deletePartFiles", "allWithoutOutcome": True}]):
            with self.subTest(outputs=outputs):
                log = self.committed_log()
                log.check_step({"kind": "userCommand"}, outputs)

                with self.assertRaises(WalkViolation):
                    log.check_step({"kind": "timerFired"}, [self.ACKNOWLEDGEMENT])


class JournalDigestTest(unittest.TestCase):
    def test_a_small_entry_is_lost_exactly_when_its_part_file_differs_from_the_record(self):
        for case in journal_digest_cases():
            for entry in case["entries"]:
                if entry["sizeBytes"] != SMALL_BYTES or not entry["verifiedChunks"] or entry["outcome"] is not None:
                    continue
                with self.subTest(case=case["name"], entry=entry["entryIndex"]):
                    part = entry["partFile"]
                    recorded = entry["verifiedChunks"][0]["chunkDigestHex"]
                    self.assertEqual(blake3(generated_bytes(0, SMALL_BYTES)).hex(), recorded)
                    lost = case["lostEntryIndexes"]
                    if part["state"] == "missing" or part["lengthBytes"] < SMALL_BYTES:
                        self.assertIn(entry["entryIndex"], lost)
                        continue
                    data = bytearray(generated_bytes(0, SMALL_BYTES))
                    for offset in part["flippedByteOffsets"]:
                        data[offset] ^= 0xFF
                    self.assertEqual(blake3(bytes(data)).hex() != recorded, entry["entryIndex"] in lost)

    def test_every_lost_entry_keeps_its_restart_count_in_the_expected_pages(self):
        for case in journal_digest_cases():
            listed = {partial["entryIndex"]: partial for page in case["expectedPages"] for partial in page["partialEntries"]}
            for entry in case["entries"]:
                if entry["entryIndex"] in case["lostEntryIndexes"] and entry["restartCount"] > 0:
                    with self.subTest(case=case["name"]):
                        self.assertEqual((entry["restartCount"], []), (listed[entry["entryIndex"]]["restartCount"], listed[entry["entryIndex"]]["verifiedChunkIndexRanges"]))


class NewVectorCountsTest(unittest.TestCase):
    def test_the_pause_rate_vectors_send_61_messages_to_the_machine(self):
        for identifier in ("sender-pause-rate-past-60-in-60-seconds", "receiver-pause-rate-past-60-in-60-seconds"):
            builder = next(builder for builder in all_builders() if builder.identifier == identifier)
            pauses = [step for step in builder.steps if step["input"]["kind"] == "controlMessageReceived" and step["input"]["message"]["type"] in ("transferPause", "transferContinue")]

            self.assertEqual(61, len(pauses), identifier)

    def test_every_table_row_is_covered_by_the_catalog(self):
        _, covered = build_reliability(SchemaLibrary(SCHEMAS), load_tables())

        self.assertTrue({"sender:24", "receiver:36", "sender:52"} <= covered)


if __name__ == "__main__":
    unittest.main()
