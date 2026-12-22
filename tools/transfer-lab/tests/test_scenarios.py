import json
import tempfile
import unittest
from pathlib import Path

from lab_scenarios import SCHEMA_DIRECTORY, ScenarioError, load_scenario, load_schema, load_suite
from lab_schema import validate

SCENARIOS = Path(__file__).resolve().parent.parent / "scenarios"


class ScenarioValidatorTest(unittest.TestCase):
    def write_scenario(self, directory, changes, name="network-link-flap-smoke"):
        scenario = json.loads((SCENARIOS / "network-link-flap-smoke.json").read_text())
        scenario.update(changes)
        path = Path(directory) / f"{name}.json"
        path.write_text(json.dumps(scenario))
        return path

    def assert_rejected(self, changes, fragment, name="network-link-flap-smoke"):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ScenarioError) as raised:
                load_scenario(self.write_scenario(directory, changes, name))
        self.assertIn(fragment, str(raised.exception))

    def test_every_committed_scenario_is_valid(self):
        for path in SCENARIOS.glob("*.json"):
            self.assertEqual(load_scenario(path)["scenarioIdentifier"], path.stem)

    def test_the_ci_suite_holds_the_smoke_scenario(self):
        self.assertEqual([scenario["scenarioIdentifier"] for scenario in load_suite(SCENARIOS, "ci")], ["network-link-flap-smoke"])

    def test_rejects_a_missing_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_scenario(directory, {})
            scenario = json.loads(path.read_text())
            del scenario["seed"]
            path.write_text(json.dumps(scenario))
            with self.assertRaises(ScenarioError) as raised:
                load_scenario(path)
        self.assertIn("missing seed", str(raised.exception))

    def test_rejects_an_unknown_field(self):
        self.assert_rejected({"surprise": 1}, "unknown field surprise")

    def test_rejects_an_unknown_action_kind(self):
        self.assert_rejected({"steps": [{"trigger": {"afterSeconds": 1}, "action": {"kind": "explode"}}]}, "explode")

    def test_rejects_an_identifier_that_differs_from_the_file_name(self):
        self.assert_rejected({"scenarioIdentifier": "other-name"}, "must equal the file name")

    def test_rejects_a_negative_seed(self):
        self.assert_rejected({"seed": -1}, "below 0")

    def test_rejects_text_that_is_not_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.json"
            path.write_text("{")
            with self.assertRaises(ScenarioError):
                load_scenario(path)


class TraceSchemaTest(unittest.TestCase):
    def line(self, **changes):
        event = {"monotonicMilliseconds": 5, "epochMilliseconds": 1765650000000, "implementation": "rust", "event": "chunkSent", "chunkIndex": 3, "byteCount": 1024}
        return {**event, **changes}

    def test_accepts_a_line_in_the_shape_s3_peer_writes(self):
        self.assertEqual(validate(self.line(transferIdentifier="x", streamIndex=1), load_schema("trace.schema.json")), [])

    def test_rejects_an_unknown_event_name(self):
        self.assertTrue(validate(self.line(event="chunkTeleported"), load_schema("trace.schema.json")))

    def test_rejects_a_file_name_field(self):
        self.assertTrue(validate(self.line(fileName="a.txt"), load_schema("trace.schema.json")))

    def test_both_schema_files_are_committed(self):
        self.assertEqual(sorted(path.name for path in SCHEMA_DIRECTORY.glob("*.json")), ["scenario.schema.json", "trace.schema.json"])
