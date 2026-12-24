import unittest

from ledger_part import LedgerViolation
from ledger_restart_backoff import RestartBackoff
from reliability_builder import CONTROL, plain, record, send, start_timer, trace
from reliability_documents import walk_sequence
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, completion, decision, entry_ends, error_message, simple
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, receiver_builder
from reliability_retention_end_cases import retention_end_builders
from reliability_sender_cases import DATA_ONE, connect_and_offer, sender_builder
from reliability_wait_receiver_cases import wait_receiver_builders
from reliability_wait_sender_cases import THIRD_ENTRY, chunk_sent, listed, start_chunk, storage_pause_with_a_chunk_in_progress, wait_sender_builders
from schema_validator import SchemaLibrary
from tests.test_report_checks import SCHEMAS, builder_of
from tests.wait_defects import PLANTED_DEFECTS, REVIEW_DEFECTS
from transition_tables import load_tables
from transition_walker import WalkViolation
from walk_ledger import WalkLedger

CONFIGURATION = {"maximumParallelStreams": 4}


class WaitSequenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def test_every_planted_defect_is_refused_by_its_rule(self):
        for identifier, name, plant, message in [*PLANTED_DEFECTS, *REVIEW_DEFECTS]:
            with self.subTest(identifier=identifier, defect=name):
                builder = builder_of(identifier)
                plant(builder)

                with self.assertRaisesRegex(WalkViolation, message):
                    walk_sequence(self.library, self.tables, builder)

    def test_every_sequence_of_the_waits_has_a_planted_defect(self):
        builders = [*wait_sender_builders(), *wait_receiver_builders(), *retention_end_builders()]

        self.assertEqual({builder.identifier for builder in builders}, {identifier for identifier, _, _, _ in PLANTED_DEFECTS})

    def test_a_read_that_fails_after_a_storage_continue_leaves_the_next_chunk_alone(self):
        builder = storage_pause_with_a_chunk_in_progress()[0]
        del builder.steps[next(position for position, step in enumerate(builder.steps) if step["input"].get("message", {}).get("type") == "transferContinue") + 1:]
        builder.step("chunkReadFailed", "sending", [start_timer("sourceReadRetry2", 1000), start_chunk(CONTROL, 0)], sessionIdentifier=CONTROL, entryIndex=2, chunkIndex=0, reason="sourceUnreadable", via="retries 1 to 3")
        chunk_sent(builder, DATA_ONE, 1, 1, 4096, "sending", [start_chunk(DATA_ONE, 1)])
        chunk_sent(builder, CONTROL, 0, 0, 2048, "sending")

        walk_sequence(self.library, self.tables, builder)

    def test_a_listing_stays_open_while_its_chunks_are_held_for_a_read_retry(self):
        builder = two_listings_of_unreadable_files()
        walk_sequence(self.library, self.tables, builder)
        third = builder.steps[-1]
        builder.steps[-1] = {**third, "expectedOutputs": [*third["expectedOutputs"], plain("listManifestEntries", fromEntryIndex=3)]}

        with self.assertRaisesRegex(WalkViolation, r"listManifestEntries asks from \[3\] and the open listings give \[\]"):
            walk_sequence(self.library, self.tables, builder)

        builder.steps[-1] = third
        builder.step("timerFired", "sending", [plain("listManifestEntries", fromEntryIndex=3)], timerName="sourceReadRetry0")
        walk_sequence(self.library, self.tables, builder)

    def test_a_cancel_that_is_sent_has_the_pending_reason(self):
        builder = builder_of("sender-cancel-without-a-session-then-connects")
        for step in builder.steps:
            for output in step["expectedOutputs"]:
                if output.get("message", {}).get("type") == "transferCancel":
                    output["message"] = {**output["message"], "reason": "superseded"}

        with self.assertRaisesRegex(WalkViolation, "the pending cancel has userRequested"):
            walk_sequence(self.library, self.tables, builder)


def two_listings_of_unreadable_files():
    builder = connect_and_offer(sender_builder("unreadable-listings", "Two listings whose files cannot be read"))
    accepted = decision("accepted", 1)
    builder.message(accepted, "sending", [builder.commit(record("decisionReceived", decision=accepted)), trace("decisionReceived", decision="accepted"), plain("listManifestEntries", fromEntryIndex=0)])
    for entry_index, entry in enumerate((FIRST_ENTRY, SECOND_ENTRY)):
        listed(builder, [entry], False, following=[start_chunk(CONTROL, entry_index), plain("listManifestEntries", fromEntryIndex=entry_index + 1)])
        builder.step("chunkReadFailed", "sending", [start_timer(f"sourceReadRetry{entry_index}", 1000)], sessionIdentifier=CONTROL, entryIndex=entry_index, chunkIndex=0, reason="sourceUnreadable", via="retries 1 to 3")
    listed(builder, [THIRD_ENTRY], False, following=[start_chunk(CONTROL, 2)])
    return builder


class NamesBeforeTheDecisionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def offering_sender(self, message, outputs):
        builder = connect_and_offer(sender_builder("offering-sender", "A sender without a decision"))
        builder.message(message, "offering", outputs)
        return builder

    def deciding_receiver(self, message, outputs):
        builder = receiver_builder("deciding-receiver", "A receiver without a decision", automaticAccept=False)
        offer = builder.commit({"kind": "offerReceived", "offer": OFFER_WITHOUT_TOTAL})
        builder.step("started", "deciding", [offer, {"kind": "emitTrace", "transferIdentifier": OFFER_WITHOUT_TOTAL["transferIdentifier"], "event": "offerReceived"}, {"kind": "requestDecision"}], via="without", records=[], offer=OFFER_WITHOUT_TOTAL, sessionIdentifier=CONTROL)
        builder.message(message, "deciding", outputs)
        return builder

    def test_a_name_that_counts_for_nothing_is_still_refused_with_an_error(self):
        cases = (
            (self.offering_sender, completion((7, "verified"))),
            (self.offering_sender, simple("entryRestartRequest", entryIndex=7, reason="sourceChanged", restartCount=0)),
            (self.deciding_receiver, entry_ends((7, 1))),
            (self.deciding_receiver, simple("entryUnavailable", entryIndex=7, reason="sourceDeleted")),
        )
        for builder_with, message in cases:
            with self.subTest(message["type"]):
                walk_sequence(self.library, self.tables, builder_with(message, [send(error_message("unexpectedMessage", False))]))
                with self.assertRaisesRegex(WalkViolation, "0 table branches fit the outputs \\[\\]"):
                    walk_sequence(self.library, self.tables, builder_with(message, []))


class RestartBackoffTest(unittest.TestCase):
    def test_only_a_retry_a_peer_or_a_network_change_reset_the_backoff_of_a_waiting_sender(self):
        inputs = (({"kind": "userCommand", "command": "pause"}, True), ({"kind": "userCommand", "command": "continue"}, True), ({"kind": "userCommand", "command": "cancel"}, True),
                  ({"kind": "userCommand", "command": "retry"}, False), ({"kind": "peerSeen"}, False), ({"kind": "networkChanged"}, False))
        for step_input, is_kept in inputs:
            with self.subTest(step_input.get("command", step_input["kind"])):
                backoff = RestartBackoff("sender")
                backoff.attempt, backoff.reconnected_for_the_receiver = 2, True

                backoff.observe_input(step_input, "waitingForDevice", {})

                self.assertEqual((2, True) if is_kept else (0, False), (backoff.attempt, backoff.reconnected_for_the_receiver))


class OpenWaitTest(unittest.TestCase):
    def assert_open(self, ledger, state, running, wait):
        waits = ledger.sender_waits if ledger.sender_waits.role_name == "sender" else ledger.receiver_waits
        with self.assertRaisesRegex(LedgerViolation, f"a wait stays open: {wait}"):
            waits.end_step({}, [], state, running)

    def test_connecting_has_the_timed_window(self):
        self.assert_open(WalkLedger("sender", CONFIGURATION), "connecting", {"reconnect"}, "connecting without the timed window")

    def test_connecting_has_an_attempt_or_the_reconnect_timer(self):
        self.assert_open(WalkLedger("sender", CONFIGURATION), "connecting", {"timedWindow"}, "connecting without a connect attempt")

    def test_cancelling_has_the_timed_window(self):
        self.assert_open(WalkLedger("sender", CONFIGURATION), "cancelling", set(), "cancelling without the timed window")

    def test_a_held_chunk_has_the_retry_timer_of_its_entry(self):
        ledger = WalkLedger("sender", CONFIGURATION)
        ledger.chunks.held = {3: {(3, 0)}}

        self.assert_open(ledger, "sending", {"sourceReadRetry2"}, "chunks of entry 3 are held")

    def test_an_unacknowledged_chunk_of_a_data_stream_has_its_progress_timer(self):
        ledger = WalkLedger("sender", CONFIGURATION)
        ledger.chunks.sessions = {1: "data-1"}
        ledger.chunks.unacknowledged = {1: {(0, 0): 1}}

        self.assert_open(ledger, "paused", set(), "stream 1 has unacknowledged chunks")

    def test_resuming_waits_for_the_check_of_the_partial_entries(self):
        self.assert_open(WalkLedger("receiver", CONFIGURATION), "resuming", set(), "resuming without an unanswered")

    def test_ending_has_an_open_commit_or_its_retry_timer(self):
        self.assert_open(WalkLedger("receiver", CONFIGURATION), "ending", set(), "ending without an open commit")

    def test_a_full_storage_is_checked_again(self):
        ledger = WalkLedger("receiver", CONFIGURATION)
        ledger.commits.reasons = ["insufficientStorage"]

        self.assert_open(ledger, "waitingForSender", set(), "a full storage without the free space check")

    def test_an_open_batch_has_its_timer(self):
        ledger = WalkLedger("receiver", CONFIGURATION)
        ledger.batches.open_batches = {2: [(0, 0)]}

        self.assert_open(ledger, "receiving", {"acknowledgementBatch1"}, "the open batch of stream 2 has no timer")

    def test_pending_completions_have_the_entry_batch_timer(self):
        ledger = WalkLedger("receiver", CONFIGURATION)
        ledger.receiver_waits.unannounced = {4}

        self.assert_open(ledger, "paused", set(), r"the completions of the entries \[4\]")

    def test_a_transfer_with_every_outcome_committed_ends(self):
        ledger = WalkLedger("receiver", CONFIGURATION)
        ledger.manifest.complete = True

        self.assert_open(ledger, "receiving", set(), "every entry has a committed outcome")

    def test_a_chunk_that_waited_for_the_creation_of_its_entry_gets_its_disposition(self):
        ledger = WalkLedger("receiver", CONFIGURATION)
        ledger.receiver_waits.awaiting_creation = {0: {"data-1"}}

        with self.assertRaisesRegex(LedgerViolation, r"entryCreated leaves the chunks of \['data-1'\] waiting"):
            ledger.receiver_waits.observe_outputs({"kind": "entryCreated", "entryIndex": 0, "result": "created"}, [], {})

    def test_work_that_a_storage_reason_stopped_is_done_again_when_it_lifts(self):
        for input_kind, member, work in (("entryPublished", "errorCode", "publishEntry"), ("entryCreated", "result", "createEntry")):
            with self.subTest(work):
                ledger = WalkLedger("receiver", CONFIGURATION)
                ledger.repeats.storage_reasons = {"insufficientStorage"}
                ledger.commits.reasons = ["insufficientStorage"]
                ledger.repeats.observe_input({"kind": input_kind, "entryIndex": 0, member: "insufficientStorage"}, "paused", None)
                ledger.commits.reasons = []

                with self.assertRaisesRegex(LedgerViolation, f"the {work} of entry 0 that insufficientStorage stopped"):
                    ledger.repeats.observe_outputs({"kind": "freeSpaceChecked"}, [], {})

    def test_a_resume_check_keeps_the_pause_of_a_storage_that_is_not_usable(self):
        ledger = WalkLedger("receiver", CONFIGURATION)
        ledger.repeats.storage_reasons = {"storageUnavailable"}
        ledger.repeats.observe_input({"kind": "partialEntriesChecked"}, "resuming", None)

        with self.assertRaisesRegex(LedgerViolation, "lifts storageUnavailable and the latest look found the storage not usable"):
            ledger.repeats.observe_outputs({"kind": "partialEntriesChecked"}, [], {})


class DigestRequestTest(unittest.TestCase):
    def test_a_batch_that_completes_an_ended_entry_asks_for_its_digest(self):
        ledger = WalkLedger("receiver", CONFIGURATION)
        ledger.manifest.kinds, ledger.manifest.sizes = {0: "file"}, {0: 1}
        ledger.batches.committed, ledger.owed.ends = {(0, 0)}, {0}

        with self.assertRaisesRegex(LedgerViolation, "entry 0 has every chunk and its end"):
            ledger.digests.end_step({}, [], "waitingForSender", set())


if __name__ == "__main__":
    unittest.main()
