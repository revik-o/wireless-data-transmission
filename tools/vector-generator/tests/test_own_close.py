import copy
import unittest
from pathlib import Path

from reliability_builder import CONTROL, DATA_SESSIONS, close_session, plain
from reliability_catalog import all_builders
from reliability_control_sessions import ControlSessions
from reliability_documents import walk_sequence
from schema_validator import SchemaLibrary
from transition_tables import load_tables
from transition_walker import WalkViolation

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
BEFORE_THE_RESUME_REQUEST = "receiver-chunk-before-the-resume-request-starts-the-retention-time"
BEFORE_THE_LAST_PAGE = "receiver-chunk-before-the-last-resume-page-starts-the-retention-time"
BEFORE_THE_DECISION = "receiver-chunk-before-the-decision-closes-its-session"
WITHOUT_A_WAITED_ENTRY = "receiver-manifest-completes-without-a-waited-entry"
RETENTION_TIMERS = ("retention", "retentionPersist")


def builder_of(identifier):
    return next(builder for builder in all_builders() if builder.identifier == identifier)


def receiver_row(tables, source_row):
    return next(row for row in tables["receiver"]["rows"] if row["sourceRow"] == source_row)


def step_of(builder, kind, position=0):
    return [step for step in builder.steps if step["input"]["kind"] == kind][position]


class ControlSessionConditionTest(unittest.TestCase):
    def check(self, role_name, state, running=(), outputs=(), opened=False, closed=False):
        sessions = ControlSessions(role_name)
        if opened:
            sessions.apply_input({"kind": "sessionOpened", "sessionIdentifier": CONTROL, "streamIndex": 0})
        if closed:
            sessions.apply_input({"kind": "sessionClosed", "sessionIdentifier": CONTROL})
        sessions.check_step(list(outputs), state, frozenset(running))

    def test_each_state_that_needs_a_control_session_is_refused_without_one(self):
        needed = {"sender": ("offering", "resuming", "sending", "paused", "cancelling"), "receiver": ("resuming", "receiving", "paused")}
        for role_name, states in needed.items():
            for state in states:
                with self.subTest(role=role_name, state=state):
                    with self.assertRaises(WalkViolation):
                        self.check(role_name, state)
                    self.check(role_name, state, opened=True)

    def test_a_close_by_the_machine_or_by_the_peer_removes_the_session(self):
        with self.assertRaises(WalkViolation):
            self.check("receiver", "receiving", outputs=[close_session(CONTROL)], opened=True)
        with self.assertRaises(WalkViolation):
            self.check("sender", "sending", opened=True, closed=True)

    def test_a_data_session_is_no_control_session(self):
        sessions = ControlSessions("receiver")
        sessions.apply_input({"kind": "sessionOpened", "sessionIdentifier": DATA_SESSIONS[1], "streamIndex": 1})

        with self.assertRaises(WalkViolation):
            sessions.check_step([], "receiving", frozenset())

    def test_waiting_for_the_sender_needs_a_session_or_a_running_retention_time(self):
        with self.assertRaises(WalkViolation):
            self.check("receiver", "waitingForSender", running=("retentionPersist",))

        self.check("receiver", "waitingForSender", running=("retention",))
        self.check("receiver", "waitingForSender", opened=True)

    def test_states_without_a_condition_need_no_session(self):
        for role_name, state in (("sender", "connecting"), ("sender", "waitingForDevice"), ("receiver", "deciding"), ("receiver", "ending"), ("sender", "failed")):
            with self.subTest(role=role_name, state=state):
                self.check(role_name, state)


class OwnCloseRowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def walk(self, builder, tables=None):
        return walk_sequence(self.library, tables or self.tables, builder)

    def without_loss_of_the_control_session(self):
        tables = copy.deepcopy(self.tables)
        row = receiver_row(tables, 23)
        del row["branches"]
        row["next"] = "same"
        return tables

    def keeping_no_retention(self, identifier):
        builder = builder_of(identifier)
        early = step_of(builder, "chunkStarted")
        early["expectedOutputs"] = [close_session(CONTROL, "abort", "protocolViolation")]
        early["via"] = None
        if early["state"] != "waitingForSender":
            self.fail(f"{identifier} no longer ends the early chunk in waitingForSender")
        builder.steps = builder.steps[:builder.steps.index(early) + 1]
        return builder

    def test_the_condition_rejects_a_table_row_that_leaves_no_retention_time(self):
        for identifier in (BEFORE_THE_RESUME_REQUEST, BEFORE_THE_LAST_PAGE):
            with self.subTest(case=identifier):
                builder = self.keeping_no_retention(identifier)
                if identifier == BEFORE_THE_LAST_PAGE:
                    builder.steps[-1]["state"] = "resuming"

                with self.assertRaisesRegex(WalkViolation, "rule 3"):
                    self.walk(builder, self.without_loss_of_the_control_session())

    def test_the_cases_before_the_resume_need_the_new_branch(self):
        for identifier in (BEFORE_THE_RESUME_REQUEST, BEFORE_THE_LAST_PAGE):
            with self.subTest(case=identifier):
                with self.assertRaises(WalkViolation):
                    self.walk(builder_of(identifier), self.without_loss_of_the_control_session())

    def test_a_chunk_before_the_decision_cannot_take_the_branch_after_the_decision(self):
        builder = builder_of(BEFORE_THE_DECISION)
        early = step_of(builder, "chunkStarted")
        early["expectedOutputs"] = [close_session(CONTROL, "abort", "protocolViolation"), *step_of(builder_of(BEFORE_THE_RESUME_REQUEST), "chunkStarted")["expectedOutputs"][1:]]
        early["state"], early["via"] = "waitingForSender", None
        builder.steps = builder.steps[:2]

        with self.assertRaisesRegex(WalkViolation, "0 table branches"):
            self.walk(builder)

    def test_the_machine_never_sees_an_unlisted_chunk_on_the_control_session(self):
        builder = builder_of("receiver-chunk-waits-for-an-unlisted-entry")
        early = step_of(builder, "chunkStarted")
        early["input"]["sessionIdentifier"] = CONTROL
        early["expectedOutputs"][0]["sessionIdentifier"] = CONTROL
        builder.steps = builder.steps[:builder.steps.index(early) + 1]

        with self.assertRaisesRegex(WalkViolation, "unlisted entry"):
            self.walk(builder)

    def completing_step_with(self, change):
        builder = builder_of(WITHOUT_A_WAITED_ENTRY)
        completing = step_of(builder, "controlMessageReceived", 1)
        completing["expectedOutputs"] = change(list(completing["expectedOutputs"]))
        builder.steps = builder.steps[:builder.steps.index(completing) + 1]
        return builder

    def test_a_completed_manifest_that_keeps_the_batch_of_the_ended_stream_open_is_refused(self):
        builder = self.completing_step_with(lambda outputs: [output for output in outputs if output["kind"] not in ("cancelTimer", "flushFiles")])

        with self.assertRaisesRegex(WalkViolation, "0 table branches"):
            self.walk(builder)

    def test_a_completed_manifest_that_closes_the_batch_of_another_stream_is_refused(self):
        other = [{"kind": "cancelTimer", "timerName": "acknowledgementBatch2"}, plain("flushFiles", flushIdentifier=2, entryIndexes=[1])]
        builder = self.completing_step_with(lambda outputs: outputs + other)

        with self.assertRaisesRegex(WalkViolation, "0 table branches"):
            self.walk(builder)

    def test_the_batch_of_an_ended_stream_is_committed_so_its_chunk_is_compared_when_it_is_sent_again(self):
        builder = builder_of(WITHOUT_A_WAITED_ENTRY)
        builder.step("sessionOpened", "receiving", [], sessionIdentifier=DATA_SESSIONS[3], streamIndex=1)
        builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=DATA_SESSIONS[3], entryIndex=0, chunkIndex=0, disposition="compare")], sessionIdentifier=DATA_SESSIONS[3], entryIndex=0, chunkIndex=0)

        self.walk(builder)

    def test_the_new_cases_end_with_transfer_expired(self):
        for identifier in (BEFORE_THE_RESUME_REQUEST, BEFORE_THE_LAST_PAGE):
            with self.subTest(case=identifier):
                steps, rows = self.walk(builder_of(identifier))

                self.assertIn("receiver:23", rows)
                self.assertEqual("transferExpired", steps[-1]["expectedOutputs"][-1]["errorCode"])


if __name__ == "__main__":
    unittest.main()
