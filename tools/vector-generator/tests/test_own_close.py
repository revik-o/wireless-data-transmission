import copy
import unittest
from pathlib import Path

from reliability_builder import CONTROL, DATA_SESSIONS, close_session
from reliability_catalog import all_builders
from reliability_control_sessions import ControlSessions
from reliability_documents import walk_sequence
from schema_validator import SchemaLibrary
from transition_tables import load_tables
from transition_walker import WalkViolation

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
BEFORE_THE_RESUME_REQUEST = "receiver-chunk-before-the-resume-request-starts-the-retention-time"
BEFORE_THE_LAST_PAGE = "receiver-chunk-before-the-last-resume-page-starts-the-retention-time"
RECORD_REFUSED_WHILE_RESUMING = "receiver-refused-record-while-resuming-starts-the-retention-time"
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
        row["actions"].remove("loseControl")
        row["next"] = "same"
        return tables

    def keeping_no_retention(self, identifier):
        builder = builder_of(identifier)
        early = step_of(builder, "chunkStarted")
        early["expectedOutputs"] = [close_session(CONTROL, "abort", "protocolViolation")]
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

    def test_the_cases_before_the_resume_need_the_loss_of_the_control_session(self):
        for identifier in (BEFORE_THE_RESUME_REQUEST, BEFORE_THE_LAST_PAGE):
            with self.subTest(case=identifier):
                with self.assertRaises(WalkViolation):
                    self.walk(builder_of(identifier), self.without_loss_of_the_control_session())

    def test_the_cases_that_end_the_control_session_before_the_resume_end_with_transfer_expired(self):
        for identifier, row in ((BEFORE_THE_RESUME_REQUEST, "receiver:23"), (BEFORE_THE_LAST_PAGE, "receiver:23"), (RECORD_REFUSED_WHILE_RESUMING, "receiver:11")):
            with self.subTest(case=identifier):
                steps, rows = self.walk(builder_of(identifier))

                self.assertIn(row, rows)
                self.assertEqual("transferExpired", steps[-1]["expectedOutputs"][-1]["errorCode"])


if __name__ == "__main__":
    unittest.main()
