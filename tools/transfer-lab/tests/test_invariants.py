import hashlib
import tempfile
import unittest
from pathlib import Path

from lab_invariants import RunEvidence, check_i1, check_i2, check_i3, check_i4, check_i5, check_i6, check_invariants
from lab_payload import expected_bytes

TOTAL_BYTES = 3000
CHUNK_BYTES = 1000
EXPECTATIONS = {"terminalState": "completed", "invariants": ["I1", "I2", "I3", "I4", "I5", "I6"], "maximumResentBytes": 1000, "maximumSecondsToContinueAfterRecovery": 10}


def event(name, epoch=1000, **fields):
    return {"monotonicMilliseconds": 1, "epochMilliseconds": epoch, "implementation": "rust", "event": name, **fields}


def sent(chunk_index, epoch=1000):
    return event("chunkSent", epoch, chunkIndex=chunk_index, byteCount=CHUNK_BYTES)


def acknowledged(chunk_index):
    return event("chunkAcknowledged", chunkIndex=chunk_index, byteCount=CHUNK_BYTES)


def completed_events():
    return [sent(0), sent(1), sent(2), acknowledged(0), acknowledged(1), acknowledged(2), event("transferCompleted")]


def with_resume():
    return completed_events()[:3] + [event("reconnectSucceeded", 1100), event("transferResumed", 1100)] + completed_events()[3:]


class EvidenceCase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.destination = Path(self.directory.name)
        (self.destination / "received.bin").write_bytes(expected_bytes(0, TOTAL_BYTES))
        (self.destination / "canary.txt").write_text("keep")
        self.canaries = {"canary.txt": hashlib.sha256(b"keep").hexdigest()}

    def evidence(self, **changes):
        fields = dict(
            expectations=EXPECTATIONS, total_bytes=TOTAL_BYTES, chunk_bytes=CHUNK_BYTES, destination=self.destination, output_name="received.bin",
            canaries=self.canaries, sender_events=completed_events(), receiver_events=[event("transferCompleted")],
        )
        return RunEvidence(**{**fields, **changes})

    def corrupt_output(self):
        content = bytearray((self.destination / "received.bin").read_bytes())
        content[1500] ^= 0xFF
        (self.destination / "received.bin").write_bytes(bytes(content))


class InvariantTest(EvidenceCase):
    def test_i1_passes_when_the_output_equals_the_generated_payload(self):
        self.assertEqual(check_i1(self.evidence())["status"], "passed")

    def test_i1_fails_and_names_the_first_differing_offset(self):
        self.corrupt_output()

        outcome = check_i1(self.evidence())

        self.assertEqual(outcome["status"], "failed")
        self.assertIn("offset 1500", outcome["detail"])

    def test_i1_is_not_applicable_when_the_transfer_did_not_complete(self):
        outcome = check_i1(self.evidence(sender_events=[event("transferFailed", errorCode="connectionLost")]))

        self.assertEqual(outcome["status"], "notApplicable")

    def test_i2_is_not_applicable_without_a_crash_step(self):
        self.assertEqual(check_i2(self.evidence())["status"], "notApplicable")

    def test_i2_passes_when_acknowledged_chunks_are_intact_after_a_crash(self):
        crash = [{"kind": "killReceiver", "epochMilliseconds": 1}]

        self.assertEqual(check_i2(self.evidence(step_log=crash))["status"], "passed")

    def test_i2_fails_when_an_acknowledged_chunk_is_damaged_after_a_crash(self):
        self.corrupt_output()
        crash = [{"kind": "killReceiver", "epochMilliseconds": 1}]

        self.assertEqual(check_i2(self.evidence(step_log=crash))["status"], "failed")

    def test_i3_passes_for_a_completed_transfer_within_the_limits(self):
        self.assertEqual(check_i3(self.evidence())["status"], "passed")

    def test_i3_fails_when_the_transfer_failed_and_says_so(self):
        outcome = check_i3(self.evidence(sender_events=[sent(0), event("transferFailed", errorCode="connectionLost")]))

        self.assertEqual(outcome["status"], "failed")
        self.assertIn("expected terminal state completed, sender ended failed", outcome["detail"])

    def test_i3_fails_when_too_much_data_was_sent_again(self):
        resent = completed_events()[:-1] + [sent(0), sent(1), event("transferCompleted")]

        self.assertIn("re-sent", check_i3(self.evidence(sender_events=resent))["detail"])

    def test_i3_fails_when_continuing_after_recovery_took_too_long(self):
        recovery = [{"kind": "linkUp", "epochMilliseconds": 1000}]
        late = [sent(0, 1000 + 20000)] + completed_events()[1:]

        self.assertIn("after recovery", check_i3(self.evidence(sender_events=late, step_log=recovery))["detail"])

    def test_i3_fails_naming_steps_that_never_ran(self):
        outcome = check_i3(self.evidence(planned_actions=["linkDown", "linkUp"], step_log=[{"kind": "linkDown", "epochMilliseconds": 1}], sender_events=with_resume()))

        self.assertIn("steps that never ran: ['linkUp']", outcome["detail"])

    def test_i3_fails_when_a_fault_ran_but_the_sender_never_resumed(self):
        steps = [{"kind": "linkDown", "epochMilliseconds": 1}, {"kind": "linkUp", "epochMilliseconds": 2}]

        outcome = check_i3(self.evidence(planned_actions=["linkDown", "linkUp"], step_log=steps))

        self.assertIn("no resume or reconnect", outcome["detail"])

    def test_i3_passes_when_every_planned_step_ran_and_the_sender_resumed(self):
        steps = [{"kind": "linkDown", "epochMilliseconds": 1}, {"kind": "linkUp", "epochMilliseconds": 500}]

        outcome = check_i3(self.evidence(planned_actions=["linkDown", "linkUp"], step_log=steps, sender_events=with_resume()))

        self.assertEqual(outcome["status"], "passed", outcome["detail"])

    def test_i3_reports_an_exception_from_the_steps_thread(self):
        outcome = check_i3(self.evidence(step_errors=["FaultError: toxiproxy refused"]))

        self.assertIn("step failed: FaultError: toxiproxy refused", outcome["detail"])

    def test_i3_fails_when_a_completed_trace_shows_fewer_bytes_sent_than_the_file_size(self):
        outcome = check_i3(self.evidence(sender_events=[event("transferCompleted")]))

        self.assertEqual(outcome["status"], "failed")
        self.assertIn("only 0 of 3000 bytes sent", outcome["detail"])

    def test_i3_fails_when_the_deadline_was_exceeded(self):
        self.assertEqual(check_i3(self.evidence(deadline_exceeded=True))["status"], "failed")

    def test_i4_passes_without_stray_files_or_surviving_peers(self):
        self.assertEqual(check_i4(self.evidence())["status"], "passed")

    def test_i4_is_labelled_partial_because_no_resources_are_sampled(self):
        self.assertEqual(check_i4(self.evidence())["scope"], "partial")

    def test_i4_fails_with_a_stray_partial_file(self):
        (self.destination / "received.bin.wdtpart").write_text("x")

        self.assertEqual(check_i4(self.evidence())["status"], "failed")

    def test_i4_fails_when_a_peer_had_to_be_killed(self):
        self.assertEqual(check_i4(self.evidence(peers_killed=True))["status"], "failed")

    def test_i5_passes_when_canaries_are_unchanged(self):
        self.assertEqual(check_i5(self.evidence())["status"], "passed")

    def test_i5_fails_when_a_canary_changed(self):
        (self.destination / "canary.txt").write_text("overwritten")

        self.assertIn("canary canary.txt changed", check_i5(self.evidence())["detail"])

    def test_i5_fails_on_a_link_inside_the_destination(self):
        (self.destination / "link").symlink_to("/etc")

        self.assertEqual(check_i5(self.evidence())["status"], "failed")

    def test_i6_passes_when_both_sides_end_with_the_same_single_terminal_event(self):
        self.assertEqual(check_i6(self.evidence())["status"], "passed")

    def test_i6_fails_when_the_sides_disagree(self):
        outcome = check_i6(self.evidence(receiver_events=[event("transferFailed", errorCode="connectionLost")]))

        self.assertIn("sides disagree", outcome["detail"])

    def test_i6_fails_when_a_line_follows_the_terminal_event(self):
        trailing = [event("transferCompleted"), event("sessionClosed")]

        self.assertIn("after its terminal event", check_i6(self.evidence(receiver_events=trailing))["detail"])

    def test_i6_fails_when_a_side_has_no_terminal_event(self):
        self.assertEqual(check_i6(self.evidence(receiver_events=[]))["status"], "failed")

    def test_only_the_invariants_named_by_the_scenario_are_checked(self):
        evidence = self.evidence(expectations={**EXPECTATIONS, "invariants": ["I5"]})

        self.assertEqual(list(check_invariants(evidence)), ["I5"])


class StorageExpectationTest(EvidenceCase):
    def failed_events(self, error_code):
        return [sent(0), event("transferFailed", errorCode=error_code)]

    def test_i3_passes_when_the_sender_ends_with_the_expected_error_code(self):
        expectations = {**EXPECTATIONS, "terminalState": "failed", "terminalErrorCode": "fileTooLargeForDestination", "maximumResentBytes": None}

        outcome = check_i3(self.evidence(expectations=expectations, sender_events=self.failed_events("fileTooLargeForDestination")))

        self.assertEqual(outcome["status"], "passed")

    def test_i3_fails_when_the_sender_ends_with_another_error_code(self):
        expectations = {**EXPECTATIONS, "terminalState": "failed", "terminalErrorCode": "fileTooLargeForDestination", "maximumResentBytes": None}

        outcome = check_i3(self.evidence(expectations=expectations, sender_events=self.failed_events("storageFailure")))

        self.assertEqual(outcome["status"], "failed")
        self.assertIn("fileTooLargeForDestination", outcome["detail"])
        self.assertIn("storageFailure", outcome["detail"])

    def test_i6_fails_when_a_required_pause_event_is_missing(self):
        expectations = {**EXPECTATIONS, "requiredEvents": [{"role": "receiver", "event": "transferPaused", "reason": "insufficientStorage"}]}

        outcome = check_i6(self.evidence(expectations=expectations))

        self.assertEqual(outcome["status"], "failed")
        self.assertIn("transferPaused event with reason insufficientStorage", outcome["detail"])

    def test_i6_passes_when_the_required_pause_event_names_its_cause(self):
        expectations = {**EXPECTATIONS, "requiredEvents": [{"role": "receiver", "event": "transferPaused", "reason": "insufficientStorage"}]}
        receiver_events = [event("transferPaused", reason="insufficientStorage"), event("transferCompleted")]

        self.assertEqual(check_i6(self.evidence(expectations=expectations, receiver_events=receiver_events))["status"], "passed")

    def test_i6_fails_when_the_pause_names_another_cause(self):
        expectations = {**EXPECTATIONS, "requiredEvents": [{"role": "receiver", "event": "transferPaused", "reason": "insufficientStorage"}]}
        receiver_events = [event("transferPaused", reason="userRequested"), event("transferCompleted")]

        self.assertEqual(check_i6(self.evidence(expectations=expectations, receiver_events=receiver_events))["status"], "failed")

