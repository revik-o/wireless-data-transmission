import json
import unittest

from scenario_catalog import SCENARIO_SETS, build_scenarios
from scenario_discovery_cases import FINGERPRINTS_PER_ADDRESS, LIST_LIMIT, REPLIES_PER_SECOND


class ScenarioVectorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = build_scenarios()

    def test_one_file_per_set(self):
        self.assertEqual({f"scenarios/{name}.json" for name, _ in SCENARIO_SETS}, set(self.documents))

    def test_case_names_are_unique_and_documents_serialize(self):
        names = [case["name"] for document in self.documents.values() for case in document["cases"]]

        self.assertEqual(len(names), len(set(names)))
        json.dumps(self.documents)

    def test_every_case_has_steps_and_an_expectation(self):
        for document in self.documents.values():
            for case in document["cases"]:
                with self.subTest(case=case["name"]):
                    self.assertTrue(any("expect" in step for step in case["steps"]))

    def test_the_discovery_caps_are_the_protocol_values(self):
        self.assertEqual((256, 4, 20), (LIST_LIMIT, FINGERPRINTS_PER_ADDRESS, REPLIES_PER_SECOND))

    def test_the_list_limit_case_sends_the_limit_plus_a_257th_and_a_refresh(self):
        case = next(entry for entry in self.documents["scenarios/discovery.json"]["cases"] if entry["name"].startswith("The live list holds 256"))
        announcements = [step for step in case["steps"] if "peer" in step and step["peer"]["action"] == "sendDatagram"]

        self.assertEqual(LIST_LIMIT + 2, len(announcements))

    def test_the_eviction_cases_name_a_victim_that_differs_from_the_lowest_fingerprint(self):
        case = next(entry for entry in self.documents["scenarios/discovery.json"]["cases"] if entry["name"].startswith("The unknown peer with the oldest"))
        expectation = next(step["expect"] for step in case["steps"] if "expect" in step and "livePeerList" in step["expect"] and "notContains" in step["expect"]["livePeerList"] and "contains" in step["expect"]["livePeerList"])["livePeerList"]

        self.assertNotIn(expectation["notContains"][0], expectation["contains"])


if __name__ == "__main__":
    unittest.main()
