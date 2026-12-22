import copy
import unittest
from pathlib import Path

from reliability_builder import cancel_timer
from reliability_catalog import all_builders, build_reliability
from reliability_documents import walk_sequence
from schema_validator import SchemaLibrary
from transition_completeness import table_problems, transcription_problems
from transition_tables import ANY_INPUT, load_tables
from reliability_durability import DurabilityLog
from reliability_timers import RunningTimers
from transition_walker import WalkViolation

REPOSITORY = Path(__file__).resolve().parents[3]
PROTOCOL = REPOSITORY / "docs" / "protocol" / "PROTOCOL.md"
SCHEMAS = REPOSITORY / "docs" / "protocol" / "schemas"
GROWTH_ROWS_PENDING_WORK_PACKAGE_1_2E = {"sender:51"}


def mutated(tables, role_name, change):
    copied = copy.deepcopy(tables)
    change(copied[role_name])
    return copied


class TransitionCompletenessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def test_the_real_tables_are_complete(self):
        self.assertEqual([], table_problems(self.tables))

    def test_the_real_tables_match_protocol_markdown(self):
        self.assertEqual([], transcription_problems(self.tables, PROTOCOL.read_text(encoding="utf-8")))

    def test_a_changed_source_line_is_reported(self):
        changed = mutated(self.tables, "sender", lambda role: role["sourceLines"].__setitem__(0, role["sourceLines"][0] + " x"))

        self.assertTrue(transcription_problems(changed, PROTOCOL.read_text(encoding="utf-8")))

    def test_a_missing_row_fails(self):
        for role_name in ("sender", "receiver"):
            with self.subTest(role=role_name):
                changed = mutated(self.tables, role_name, lambda role: role["rows"].pop(0))

                problems = table_problems(changed)

                self.assertTrue(any("no row for state" in problem or "has no row" in problem for problem in problems), problems)

    def test_an_unknown_state_fails(self):
        changed = mutated(self.tables, "sender", lambda role: role["rows"][0]["states"].append("hovering"))

        self.assertIn("undefined state hovering", " ".join(table_problems(changed)))

    def test_an_unknown_input_fails(self):
        changed = mutated(self.tables, "receiver", lambda role: role["rows"][0]["inputs"].append("telepathy"))

        self.assertIn("undefined input telepathy", " ".join(table_problems(changed)))

    def test_an_unknown_action_fails(self):
        changed = mutated(self.tables, "receiver", lambda role: role["rows"][0].setdefault("actions", []).append("teleport"))

        self.assertIn("undefined action teleport", " ".join(table_problems(changed)))

    def test_an_unknown_next_state_fails(self):
        def set_next_state(role):
            role["rows"][0].pop("branches", None)
            role["rows"][0]["next"] = "limbo"

        changed = mutated(self.tables, "sender", set_next_state)

        self.assertIn("undefined next state limbo", " ".join(table_problems(changed)))

    def test_a_transition_out_of_a_terminal_state_fails(self):
        for role_name in ("sender", "receiver"):
            with self.subTest(role=role_name):
                def leave_terminal(role):
                    role["rows"].append({"sourceRow": role["rows"][0]["sourceRow"], "states": ["completed"], "inputs": [next(iter(role["inputs"]))], "next": role["states"][0]})

                changed = mutated(self.tables, role_name, leave_terminal)

                self.assertIn("a terminal state is left or acts", " ".join(table_problems(changed)))

    def test_a_terminal_state_without_its_ignore_row_fails(self):
        changed = mutated(self.tables, "sender", lambda role: role.update(rows=[row for row in role["rows"] if row["sourceRow"] != 0]))

        self.assertIn("has no row that ignores every input", " ".join(table_problems(changed)))

    def test_two_unguarded_rows_for_one_pair_fail(self):
        for role_name in ("sender", "receiver"):
            with self.subTest(role=role_name):
                def duplicate_row(role):
                    original = next(row for row in role["rows"] if not row.get("guard") and ANY_INPUT not in row["inputs"] and row["sourceRow"] > 0)
                    role["rows"].append({**original, "sourceRow": original["sourceRow"]})

                changed = mutated(self.tables, role_name, duplicate_row)

                self.assertIn("match several rows without a guard", " ".join(table_problems(changed)))

    def test_two_rows_with_the_same_guard_for_one_pair_fail(self):
        def duplicate_guard(role):
            original = next(row for row in role["rows"] if row.get("guard") and ANY_INPUT not in row["inputs"] and row["sourceRow"] > 0)
            role["rows"].append({**original})

        changed = mutated(self.tables, "sender", duplicate_guard)

        self.assertTrue(any("same guard" in problem or "without a guard" in problem for problem in table_problems(changed)))

    def test_a_row_that_differs_from_its_source_line_fails(self):
        changed = mutated(self.tables, "sender", lambda role: role["rows"][0]["states"].append("completed"))

        self.assertIn("differ from the line", " ".join(table_problems(changed)))

    def test_an_input_that_the_source_line_does_not_name_fails(self):
        changed = mutated(self.tables, "receiver", lambda role: role["rows"][0]["inputs"].append("networkChanged"))

        self.assertIn("is not in the line", " ".join(table_problems(changed)))

    def test_a_default_exception_that_is_also_ignored_fails(self):
        def ignore_exception(role):
            role["ignoredPairs"].append({"states": [role["defaultExceptions"]["state"]], "inputs": ["transferPause"], "reason": "ignoredByDefault"})

        changed = mutated(self.tables, "sender", ignore_exception)

        self.assertIn("is also ignored", " ".join(table_problems(changed)))

    def test_a_default_exception_list_that_differs_from_protocol_markdown_fails(self):
        changed = mutated(self.tables, "receiver", lambda role: role["defaultExceptions"]["messages"].pop())

        self.assertTrue(transcription_problems(changed, PROTOCOL.read_text(encoding="utf-8")))

    def test_the_ambiguous_ignore_reason_is_not_accepted(self):
        changed = mutated(self.tables, "sender", lambda role: role["ignoredPairs"][0].update(reason="ambiguous"))

        self.assertIn("unknown ignore reason", " ".join(table_problems(changed)))

    def test_an_ignored_pair_that_has_a_row_fails(self):
        changed = mutated(self.tables, "sender", lambda role: role["ignoredPairs"].append({"states": list(role["rows"][0]["states"][:1]), "inputs": list(role["rows"][0]["inputs"][:1]), "reason": "ignoredByDefault"}))

        self.assertIn("is ignored but has a row", " ".join(table_problems(changed)))


class TimerAndDurabilityTest(unittest.TestCase):
    def start(self, name, delay, reading, clock="monotonic"):
        return {"kind": "startTimer", "timerName": name, "clock": clock, "delayMilliseconds": delay}

    def test_a_fire_before_it_is_due_is_rejected(self):
        timers = RunningTimers()
        timers.apply_input({"kind": "started", "monotonicMilliseconds": 100})
        timers.apply_outputs({"kind": "started", "monotonicMilliseconds": 100}, [self.start("entryBatch", 250, 100)], "sending")

        with self.assertRaises(WalkViolation):
            timers.apply_input({"kind": "timerFired", "timerName": "entryBatch", "monotonicMilliseconds": 349})

        timers.apply_input({"kind": "timerFired", "timerName": "entryBatch", "monotonicMilliseconds": 350})

    def test_a_skipped_due_fire_is_rejected(self):
        timers = RunningTimers()
        started = {"kind": "started", "monotonicMilliseconds": 100}
        timers.apply_input(started)
        timers.apply_outputs(started, [self.start("entryBatch", 250, 100)], "sending")

        with self.assertRaises(WalkViolation):
            timers.apply_input({"kind": "networkChanged", "monotonicMilliseconds": 351})

    def test_a_clock_that_goes_backwards_is_rejected(self):
        timers = RunningTimers()
        timers.apply_input({"kind": "networkChanged", "monotonicMilliseconds": 100, "uptimeMilliseconds": 500})

        with self.assertRaises(WalkViolation):
            timers.apply_input({"kind": "networkChanged", "monotonicMilliseconds": 101, "uptimeMilliseconds": 499})

    def test_an_acknowledgement_before_its_commit_result_is_rejected(self):
        log = DurabilityLog()
        commit = {"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": "chunksVerified", "chunks": [{"entryIndex": 0, "chunkIndex": 0, "chunkDigest": "0" * 64}]}]}
        log.check_step({"kind": "chunkVerified"}, [commit])
        acknowledgement = {"kind": "sendControlMessage", "sessionIdentifier": "control-1", "message": {"type": "chunkAcknowledgementBatch", "acknowledgements": [{"entryIndex": 0, "chunkIndexRanges": [[0, 0]]}]}}

        with self.assertRaises(WalkViolation):
            log.check_step({"kind": "timerFired"}, [acknowledgement])

        log.check_step({"kind": "journalCommitted", "commitIdentifier": 1, "result": "committed"}, [acknowledgement])

    def test_a_journal_trace_with_the_wrong_chunk_count_is_rejected(self):
        log = DurabilityLog()
        commit = {"kind": "commitJournal", "commitIdentifier": 1, "records": [{"kind": "chunksVerified", "chunks": [{"entryIndex": 0, "chunkIndex": 0, "chunkDigest": "0" * 64}]}]}
        log.check_step({"kind": "chunkVerified"}, [commit])

        with self.assertRaises(WalkViolation):
            log.check_step({"kind": "journalCommitted", "commitIdentifier": 1, "result": "committed"}, [{"kind": "emitTrace", "event": "journalCommitted", "chunkCount": 0}])


class ReliabilitySequenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)
        cls.documents, cls.covered = build_reliability(cls.library, cls.tables)

    def test_every_sequence_walks_the_tables(self):
        self.assertGreaterEqual(len(self.documents), 90)

    def test_every_table_row_is_covered(self):
        required = {f"{name}:{row['sourceRow']}" for name in ("sender", "receiver") for row in self.tables[name]["rows"] if row["sourceRow"] != 0}

        self.assertEqual(GROWTH_ROWS_PENDING_WORK_PACKAGE_1_2E, required - self.covered)

    def test_identifiers_are_unique(self):
        identifiers = [builder.identifier for builder in all_builders()]

        self.assertEqual(len(identifiers), len(set(identifiers)))

    def test_a_wrong_next_state_is_rejected(self):
        builder = all_builders()[0]
        builder.steps[0] = {**builder.steps[0], "state": "failed" if builder.steps[0]["state"] != "failed" else "completed"}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)

    def test_a_swapped_output_order_is_rejected(self):
        for builder in all_builders():
            positions = [position for position, step in enumerate(builder.steps) if len(step["expectedOutputs"]) >= 2 and step["expectedOutputs"][0] != step["expectedOutputs"][-1]]
            if not positions:
                continue
            step = builder.steps[positions[0]]
            outputs = list(step["expectedOutputs"])
            outputs[0], outputs[-1] = outputs[-1], outputs[0]
            builder.steps[positions[0]] = {**step, "expectedOutputs": outputs}
            with self.assertRaises(WalkViolation):
                walk_sequence(self.library, self.tables, builder)
            return
        self.fail("no sequence has two different outputs in one step")

    def test_a_cancel_of_a_timer_that_does_not_run_is_rejected(self):
        builder = all_builders()[0]
        position = next(index for index, step in enumerate(builder.steps) if step["expectedOutputs"])
        step = builder.steps[position]
        builder.steps[position] = {**step, "expectedOutputs": [*step["expectedOutputs"], cancel_timer("entryBatch")]}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)

    def test_a_missing_cancel_of_a_running_timer_is_rejected(self):
        builder = all_builders()[0]
        position = next(index for index, step in enumerate(builder.steps) if any(output["kind"] == "cancelTimer" for output in step["expectedOutputs"]))
        step = builder.steps[position]
        builder.steps[position] = {**step, "expectedOutputs": [output for output in step["expectedOutputs"] if output["kind"] != "cancelTimer"]}

        with self.assertRaises(WalkViolation):
            walk_sequence(self.library, self.tables, builder)

    def test_a_missing_output_is_rejected(self):
        for builder in all_builders():
            positions = [position for position, step in enumerate(builder.steps) if step["expectedOutputs"]]
            step = builder.steps[positions[0]]
            builder.steps[positions[0]] = {**step, "expectedOutputs": step["expectedOutputs"][:-1]}
            with self.assertRaises(WalkViolation):
                walk_sequence(self.library, self.tables, builder)
            return


if __name__ == "__main__":
    unittest.main()
