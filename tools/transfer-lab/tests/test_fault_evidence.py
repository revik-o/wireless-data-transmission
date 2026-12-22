import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lab_fault_evidence
from lab_fault_evidence import check_fault_evidence, failed_evidence

STORAGE_FAILURE = {"kind": "traceEvent", "role": "receiver", "event": "sessionClosed", "reason": "storageFailure"}


def events(**by_role):
    return {"sender": [], "receiver": [], **by_role}


class TraceEventEvidenceTest(unittest.TestCase):
    def check(self, receiver_events, requirement=STORAGE_FAILURE):
        return check_fault_evidence([requirement], ".", "out.bin", events(receiver=receiver_events))[0]

    def test_holds_when_the_receiver_reports_the_storage_failure(self):
        self.assertEqual(self.check([{"event": "sessionClosed", "reason": "storageFailure"}])["status"], "passed")

    def test_fails_when_the_session_closed_for_another_reason(self):
        self.assertEqual(self.check([{"event": "sessionClosed", "reason": "completed"}])["status"], "failed")

    def test_fails_when_the_trace_is_empty(self):
        self.assertIn("no sessionClosed event with reason storageFailure", self.check([])["detail"])

    def test_an_event_without_a_required_reason_matches_by_name(self):
        requirement = {"kind": "traceEvent", "role": "sender", "event": "reconnectScheduled"}

        self.assertEqual(check_fault_evidence([requirement], ".", "out.bin", events(sender=[{"event": "reconnectScheduled"}]))[0]["status"], "passed")


class DestinationEvidenceTest(unittest.TestCase):
    REQUIREMENT = {"kind": "destinationFull", "maximumFreeBytes": 1000}

    def check(self, free_blocks):
        status = mock.Mock(f_bavail=free_blocks, f_frsize=100)
        with mock.patch.object(lab_fault_evidence.os, "statvfs", return_value=status):
            return check_fault_evidence([self.REQUIREMENT], ".", "out.bin", events())[0]

    def test_holds_when_the_destination_has_almost_no_free_space(self):
        self.assertEqual(self.check(10)["status"], "passed")

    def test_fails_when_the_destination_still_has_room(self):
        self.assertEqual(self.check(11)["status"], "failed")


class OutputSizeEvidenceTest(unittest.TestCase):
    REQUIREMENT = {"kind": "outputSizeBetween", "minimumBytes": 90, "maximumBytes": 100}

    def check(self, size):
        with tempfile.TemporaryDirectory() as directory:
            if size is not None:
                (Path(directory) / "out.bin").write_bytes(b"x" * size)
            return check_fault_evidence([self.REQUIREMENT], directory, "out.bin", events())[0]

    def test_holds_inside_the_range(self):
        self.assertEqual(self.check(95)["status"], "passed")

    def test_fails_below_the_range(self):
        self.assertIn("outside 90 to 100", self.check(10)["detail"])

    def test_fails_without_an_output_file(self):
        self.assertIn("does not exist", self.check(None)["detail"])


class FailedEvidenceTest(unittest.TestCase):
    def test_lists_only_the_failed_verdicts(self):
        verdicts = [{"kind": "destinationFull", "status": "passed", "detail": "holds"}, {"kind": "traceEvent", "status": "failed", "detail": "missing"}]

        self.assertEqual(failed_evidence(verdicts), ["fault evidence traceEvent: missing"])
