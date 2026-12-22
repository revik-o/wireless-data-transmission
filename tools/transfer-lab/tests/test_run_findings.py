import unittest
from unittest import mock

import lab_reports
from lab_evidence import RunFindings
from lab_observations import Observations
from tests.test_invariants import EXPECTATIONS, TOTAL_BYTES, EvidenceCase, completed_events, event

FAILED_STATE = {**EXPECTATIONS, "terminalState": "failed", "maximumResentBytes": None}
STORAGE_FAILURE = {"kind": "traceEvent", "role": "receiver", "event": "sessionClosed", "reason": "storageFailure"}


class RunFindingsTest(EvidenceCase):
    def findings(self, scenario_changes=None, **evidence_changes):
        evidence = self.evidence(**evidence_changes)
        observations = Observations(TOTAL_BYTES)
        observations.events = {"sender": evidence.sender_events, "receiver": evidence.receiver_events}
        scenario = {"faultEvidence": [], **(scenario_changes or {})}
        readers = {"sender": mock.Mock(malformed_lines=[]), "receiver": mock.Mock(malformed_lines=[])}
        return RunFindings(scenario, evidence, observations, readers)

    def result(self, findings, pending):
        return lab_reports.decide_result(findings.invariants, findings.trace_problems, pending, findings.run_problems)

    def failing_i3(self, **changes):
        return dict(expectations=FAILED_STATE, sender_events=completed_events(), **changes)

    def test_a_pending_failure_alone_is_an_expected_failure(self):
        findings = self.findings(**self.failing_i3())

        self.assertEqual(self.result(findings, ["I3"]), "expectedFailure")

    def test_a_step_error_fails_the_run_even_when_i3_is_pending(self):
        findings = self.findings(**self.failing_i3(step_errors=["CommandFailed: remount failed"]))

        self.assertEqual(self.result(findings, ["I3"]), "failed")
        self.assertIn("step failed: CommandFailed: remount failed", findings.run_problems)

    def test_a_step_that_never_ran_fails_the_run_even_when_i3_is_pending(self):
        findings = self.findings(**self.failing_i3(planned_actions=["limitFreeSpace", "releaseFreeSpace"], step_log=[{"kind": "limitFreeSpace", "epochMilliseconds": 1}]))

        self.assertEqual(self.result(findings, ["I3"]), "failed")
        self.assertIn("steps that never ran: ['releaseFreeSpace']", findings.run_problems[0])

    def test_missing_fault_evidence_fails_the_run_even_when_i3_is_pending(self):
        findings = self.findings({"faultEvidence": [STORAGE_FAILURE]}, **self.failing_i3())

        self.assertEqual(self.result(findings, ["I3"]), "failed")
        self.assertIn("fault evidence traceEvent", findings.run_problems[0])

    def test_present_fault_evidence_keeps_the_expected_failure(self):
        receiver_events = [event("sessionClosed", reason="storageFailure"), event("transferCompleted")]
        findings = self.findings({"faultEvidence": [STORAGE_FAILURE]}, **self.failing_i3(receiver_events=receiver_events))

        self.assertEqual(self.result(findings, ["I3"]), "expectedFailure")
        self.assertEqual(findings.fault_evidence[0]["status"], "passed")
