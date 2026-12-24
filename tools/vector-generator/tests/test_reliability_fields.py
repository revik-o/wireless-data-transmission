import copy
import json
import unittest

from tests.field_chunk_checks import ReceiverChunkChecks, SenderChunkChecks
from tests.field_content_checks import CompletionTraceChecks, DecisionChecks, EndChecks, EntryChecks, ManifestChecks, PauseChecks, ResumeChecks, SessionAndTraceChecks
from tests.field_counter_checks import CounterChecks, TimerChecks
from tests.field_state import Report, SequenceState
from reliability_catalog import all_builders

SHARED_CHECKS = (CounterChecks, TimerChecks, SessionAndTraceChecks, ManifestChecks, DecisionChecks, EntryChecks, PauseChecks, EndChecks)
TERMINAL_STATES = ("completed", "cancelled", "failed")
ROLE_CHECKS = {"sender": (SenderChunkChecks, CompletionTraceChecks), "receiver": (ReceiverChunkChecks, ResumeChecks)}


def is_ignored_by_the_state(state_name, step_input, end_commits):
    if state_name in TERMINAL_STATES:
        return True
    return state_name == "ending" and step_input["kind"] in ("journalCommitted", "filesFlushed") and step_input.get("commitIdentifier") not in end_commits


def field_problems(builder):
    steps = json.loads(json.dumps(builder.steps))
    state, report = SequenceState(builder.role_name, builder.configuration), Report()
    checks = [check(state, report) for check in (*SHARED_CHECKS, *ROLE_CHECKS[builder.role_name])]
    decision_input, state_name, end_commits = None, None, set()
    for position, step in enumerate(steps):
        step_input, outputs = step["input"], step["expectedOutputs"]
        report.position = position
        if step_input["kind"] == "started":
            state.start(step_input)
            for check in checks:
                check.start(step_input)
        if state.is_stale(step_input):
            report.require("outputs of a stale input", [], [output for output in outputs if output["kind"] != "emitTrace"])
            continue
        ignored = is_ignored_by_the_state(state_name, step_input, end_commits)
        state_name = step["state"]
        end_commits |= {output["commitIdentifier"] for output in outputs if any(record["kind"] == "transferEnded" for record in output.get("records", []))}
        if ignored:
            report.require("outputs of an ignored input", [], outputs)
            state.finish_step(step_input)
            continue
        state.apply_input(step_input)
        for check in checks:
            check.pending = decision_input
            check.before_outputs(step_input, outputs)
        for output in outputs:
            for check in checks:
                check.output(step_input, output)
            state.apply_output(output)
        for check in checks:
            check.after(step_input, outputs)
        state.finish_step(step_input)
        if step_input["kind"] != "journalCommitted":
            decision_input = step_input
    return report.problems


def builder_of(identifier):
    return next(builder for builder in all_builders() if builder.identifier == identifier)


def with_changed_output(builder, kind, change):
    position, index = next((position, index) for position, step in enumerate(builder.steps) for index, output in enumerate(step["expectedOutputs"]) if output["kind"] == kind)
    changed = copy.copy(builder)
    changed.steps = copy.deepcopy(builder.steps)
    change(changed.steps[position]["expectedOutputs"][index])
    return changed


def add_one(member):
    def change(value):
        value[member] += 1

    return change


def other_digest(output):
    output["records"][0]["chunks"][0]["chunkDigest"] = "0" * 64


def fewer_chunks(output):
    output["message"]["acknowledgements"] = []


def other_disposition(output):
    output["disposition"] = "compare"


def with_available_bytes(builder, available_bytes):
    changed = copy.copy(builder)
    changed.steps = copy.deepcopy(builder.steps)
    outputs = [output for step in changed.steps for output in step["expectedOutputs"]]
    decisions = [record["decision"] for output in outputs for record in output.get("records", []) if record["kind"] == "decisionSent"]
    decisions += [output["message"] for output in outputs if output.get("message", {}).get("type") == "transferDecision"]
    for decision in decisions:
        decision["availableBytes"] = available_bytes
    return changed


class ReliabilityFieldTest(unittest.TestCase):
    def test_the_fields_that_follow_from_the_inputs_agree_with_them_in_every_sequence(self):
        builders = all_builders()
        self.assertEqual({"sender", "receiver"}, {builder.role_name for builder in builders})
        for builder in builders:
            with self.subTest(case=builder.identifier):
                self.assertEqual([], field_problems(builder))

    def assert_noticed(self, identifier, kind, change, field):
        problems = field_problems(with_changed_output(builder_of(identifier), kind, change))

        self.assertTrue(any(field in problem for problem in problems), problems)

    def test_a_wrong_counter_is_noticed(self):
        self.assert_noticed("receiver-durability-order", "commitJournal", add_one("commitIdentifier"), "commitIdentifier")
        self.assert_noticed("receiver-durability-order", "flushFiles", add_one("flushIdentifier"), "flushIdentifier")

    def test_a_wrong_timer_delay_is_noticed(self):
        self.assert_noticed("receiver-durability-order", "startTimer", add_one("delayMilliseconds"), "delayMilliseconds")
        self.assert_noticed("sender-backoff-jitter-200", "startTimer", add_one("delayMilliseconds"), "delayMilliseconds")

    def test_a_wrong_chunk_record_is_noticed(self):
        sender = builder_of("sender-happy-path")
        position = next(position for position, step in enumerate(sender.steps) if any(output.get("records", [{}])[0].get("kind") == "chunksAcknowledged" for output in step["expectedOutputs"]))
        changed = copy.copy(sender)
        changed.steps = copy.deepcopy(sender.steps)
        other_digest(next(output for output in changed.steps[position]["expectedOutputs"] if output["kind"] == "commitJournal"))

        self.assertTrue(any("chunksAcknowledged chunks" in problem for problem in field_problems(changed)))

    def test_an_acknowledgement_that_differs_from_its_batch_is_noticed(self):
        builder = builder_of("receiver-durability-order")
        position = next(position for position, step in enumerate(builder.steps) if any(output.get("message", {}).get("type") == "chunkAcknowledgementBatch" for output in step["expectedOutputs"]))
        changed = copy.copy(builder)
        changed.steps = copy.deepcopy(builder.steps)
        fewer_chunks(next(output for output in changed.steps[position]["expectedOutputs"] if output["kind"] == "sendControlMessage"))

        self.assertTrue(any("acknowledgement of the batch" in problem for problem in field_problems(changed)))

    def test_a_swapped_order_of_pause_reasons_is_noticed(self):
        for identifier, occurrence in (("receiver-start-with-three-own-pause-reasons-keeps-their-order", 0), ("sender-repeated-pause-reason-keeps-its-place", 2)):
            with self.subTest(identifier):
                changed = copy.copy(builder_of(identifier))
                changed.steps = copy.deepcopy(changed.steps)
                records = [record for step in changed.steps for output in step["expectedOutputs"] for record in output.get("records", []) if record["kind"] == "pauseChanged"]
                records[occurrence]["reasons"].reverse()

                self.assertTrue(any("pauseChanged reasons" in problem for problem in field_problems(changed)))

    def test_a_wrong_free_space_figure_of_a_decision_is_noticed(self):
        for identifier, available_bytes in (("receiver-decision-insufficient-storage", 1000), ("receiver-decision-insufficient-storage-at-the-safe-integer-maximum", 0)):
            with self.subTest(identifier):
                problems = field_problems(with_available_bytes(builder_of(identifier), available_bytes))

                self.assertTrue(any("decisionSent decision" in problem for problem in problems), problems)

    def test_a_wrong_disposition_is_noticed(self):
        self.assert_noticed("receiver-durability-order", "setChunkDisposition", other_disposition, "disposition")


if __name__ == "__main__":
    unittest.main()
