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

    def test_the_ci_suite_holds_the_smoke_and_storage_scenarios(self):
        identifiers = [scenario["scenarioIdentifier"] for scenario in load_suite(SCENARIOS, "ci")]

        self.assertEqual(
            identifiers,
            [
                "network-link-flap-smoke",
                "storage-disk-full-then-space-released",
                "storage-fat32-file-over-4-gib",
                "storage-fat32-name-rules",
                "storage-insufficient-space-at-start",
            ],
        )

    def test_the_netem_suite_holds_the_loss_and_reordering_scenario_and_ci_none_of_it(self):
        netem = [scenario["scenarioIdentifier"] for scenario in load_suite(SCENARIOS, "netem")]

        self.assertEqual(netem, ["network-moderate-loss-and-reordering"])
        self.assertNotIn(netem[0], [scenario["scenarioIdentifier"] for scenario in load_suite(SCENARIOS, "ci")])

    def test_every_pending_invariant_is_one_the_scenario_checks(self):
        for scenario in load_suite(SCENARIOS, "ci"):
            checked = set(scenario["expectations"]["invariants"])
            for pending in scenario.get("pendingProductionEngine", []):
                self.assertIn(pending["invariant"], checked, scenario["scenarioIdentifier"])

    def test_every_netem_field_in_a_scenario_comes_with_the_netem_requirement(self):
        for scenario in load_suite(SCENARIOS, "ci") + load_suite(SCENARIOS, "netem"):
            if any(name in scenario["network"] for name in ("lossPercent", "reorderPercent", "jitterMilliseconds")):
                self.assertIn("netem", scenario["requires"], scenario["scenarioIdentifier"])

    def test_every_fat32_scenario_declares_the_image_requirement(self):
        for scenario in load_suite(SCENARIOS, "ci"):
            if scenario.get("storage", {}).get("kind") == "fat32Image":
                self.assertIn("fat32Image", scenario["requires"], scenario["scenarioIdentifier"])

    def test_every_scenario_with_a_pending_marker_asserts_fault_evidence(self):
        for scenario in load_suite(SCENARIOS, "ci"):
            if "pendingProductionEngine" in scenario:
                self.assertTrue(scenario.get("faultEvidence"), scenario["scenarioIdentifier"])

    def test_rejects_fault_evidence_of_an_unknown_kind(self):
        self.assert_rejected({"faultEvidence": [{"kind": "vibes"}]}, "vibes")

    def test_rejects_a_storage_block_without_a_size(self):
        self.assert_rejected({"storage": {"kind": "tmpfs"}}, "missing sizeBytes")

    def test_rejects_an_unknown_storage_kind(self):
        self.assert_rejected({"storage": {"kind": "floppy", "sizeBytes": 1}}, "floppy")

    def test_rejects_a_pending_marker_without_a_reason(self):
        self.assert_rejected({"pendingProductionEngine": [{"invariant": "I3"}]}, "missing reason")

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
