import json
import unittest
from pathlib import Path

from schema_validator import SchemaLibrary
from scenario_catalog import SCENARIO_SETS, build_scenarios
from scenario_discovery_cases import FINGERPRINTS_PER_ADDRESS, LIST_LIMIT, REPLIES_PER_SECOND

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"


class ScenarioVectorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = build_scenarios(SchemaLibrary(SCHEMAS))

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


    def test_every_peer_that_a_session_scenario_uses_is_in_its_setup(self):
        for name in ("pairing", "trust", "phoneAlerts", "answers", "clipboard"):
            for case in self.documents[f"scenarios/{name}.json"]["cases"]:
                declared = {peer["name"] for peer in case["setup"]["peers"]}
                used = {step["peer"]["name"] for step in case["steps"] if "peer" in step} | {step["expect"]["peer"] for step in case["steps"] if "peer" in step.get("expect", {})}
                with self.subTest(case=case["name"]):
                    self.assertLessEqual(used, declared)

    def test_every_session_name_is_connected_before_it_is_used(self):
        for document in self.documents.values():
            for case in document["cases"]:
                connected = set()
                with self.subTest(case=case["name"]):
                    for step in case["steps"]:
                        action = step.get("peer", {})
                        if action.get("action") in ("connect", "listen"):
                            connected.add((action["name"], action.get("session")))
                        elif action.get("action") in ("send", "ping", "close", "finishHandshake"):
                            self.assertIn((action["name"], action.get("session")), connected)

    def test_pairing_covers_each_failure_reason_and_both_roles(self):
        text = json.dumps(self.documents["scenarios/pairing.json"])

        for reason in ("pairingRejected", "busy", "sasMismatch", "cancelled", "pairingTimedOut"):
            self.assertIn(reason, text)
        self.assertIn("rateLimited", text)
        self.assertIn("startPairing", text)

    def test_the_trust_table_has_one_case_for_each_row_and_purpose(self):
        names = {case["name"] for case in self.documents["scenarios/trust.json"]["cases"]}

        self.assertEqual(21, sum(1 for name in names if name.startswith("Trust table, row")))

    def test_the_answers_cover_every_outcome_for_every_request(self):
        text = json.dumps(self.documents["scenarios/answers.json"])

        for status in ("decided", "unfinished", "completed", "cancelled", "failed"):
            self.assertIn(f'"status": "{status}"', text)
        names = [case["name"] for case in self.documents["scenarios/answers.json"]["cases"]]
        self.assertEqual(33, len(names))

    def test_the_period_boundaries_advance_by_exactly_the_period(self):
        cases = self.documents["scenarios/pairing.json"]["cases"]
        for prefix, period in (("A token read exactly 120,000 ms after it was shown has expired", 120000), ("A token that is 1 ms short of 120 seconds old is still valid", 119999)):
            matching = [case for case in cases if case["name"].startswith(prefix)]
            with self.subTest(prefix=prefix):
                self.assertEqual(1, len(matching))
                steps = matching[0]["steps"]
                advances = [step["local"]["milliseconds"] for step in steps if step.get("local", {}).get("action") == "advanceTestClock"]
                first_connect = next(index for index, step in enumerate(steps) if step.get("peer", {}).get("action") == "connect")
                first_advance = next(index for index, step in enumerate(steps) if step.get("local", {}).get("action") == "advanceTestClock")
                self.assertEqual([period], advances)
                self.assertLess(first_advance, first_connect)

    def test_every_revoked_session_ends_with_untrusted_peer_then_the_close(self):
        case = next(entry for entry in self.documents["scenarios/trust.json"]["cases"] if entry["name"].startswith("Removing a trusted device ends"))
        expectations = [step["expect"] for step in case["steps"] if "expect" in step and step["expect"].get("session") == "control"]
        kinds = [next(key for key in ("message", "error", "sessionClosed") if key in expectation) for expectation in expectations if any(key in expectation for key in ("message", "error", "sessionClosed"))]

        self.assertEqual(["message", "message", "error", "sessionClosed"], kinds)

    def phone_cases(self):
        return [case for case in self.documents["scenarios/phoneAlerts.json"]["cases"] if case["setup"]["deviceRole"] == "phone"]

    def test_the_phone_alert_state_follows_the_switches(self):
        for case in self.phone_cases():
            switches = case["setup"]["phoneSwitches"]["computer"]
            with self.subTest(case=case["name"]):
                for step in case["steps"]:
                    if step.get("local", {}).get("action") == "setPhoneSwitches":
                        switches = step["local"]["switches"]
                    message = step.get("expect", {}).get("message")
                    if message and message["type"] == "phoneAlertState":
                        allowed = (["answer", "decline"] if switches["answer"] else []) + (["replyWithMessage"] if switches["textReplies"] else [])
                        self.assertEqual((switches["calls"], switches["messages"], allowed), (message["callEventsShared"], message["messageEventsShared"], message["callCommandsAllowed"]))

    def test_the_outcome_of_a_call_command_follows_the_allowed_list_and_the_reported_calls(self):
        for case in self.phone_cases():
            allowed, calls, command = [], {}, None
            with self.subTest(case=case["name"]):
                for step in case["steps"]:
                    message = step.get("expect", {}).get("message", {})
                    if step.get("peer", {}).get("action") == "close":
                        calls = {}
                    if message.get("type") == "phoneAlertState":
                        allowed = message["callCommandsAllowed"]
                    if message.get("type") == "callStateChanged":
                        calls[message["callIdentifier"]] = message["callState"]
                    if step.get("peer", {}).get("action") == "send" and json.loads(step["peer"]["json"])["type"] == "callCommand":
                        command = json.loads(step["peer"]["json"])
                    if message.get("type") == "callCommandResult":
                        self.assertEqual(self.expected_outcome(command, allowed, calls), message["outcome"])

    def expected_outcome(self, command, allowed, calls):
        if command["command"] not in allowed:
            return "unsupported"
        state = calls.get(command["callIdentifier"])
        if command["command"] == "replyWithMessage":
            return "done" if state else "failed"
        return "done" if state == "ringing" else "failed"

    def test_the_spoof_case_sends_one_fingerprint_from_256_addresses(self):
        case = next(entry for entry in self.documents["scenarios/discovery.json"]["cases"] if entry["name"].startswith("One fingerprint announced from 256"))
        addresses = {step["peer"]["sourceAddress"] for step in case["steps"] if "peer" in step}

        self.assertEqual(256, len(addresses))

    def test_the_trusted_spoof_case_uses_256_addresses_against_a_full_list_and_names_the_evicted_peer(self):
        case = next(entry for entry in self.documents["scenarios/discovery.json"]["cases"] if entry["name"].startswith("One trusted fingerprint sent in turn from 256 addresses"))
        sends = [step["peer"] for step in case["steps"] if step.get("peer", {}).get("action") == "sendDatagram"]
        trusted = [send for send in sends if send["name"] == "trusted"]
        listed = [send for send in sends if send["name"] != "trusted"]
        expected = next(step["expect"]["livePeerList"] for step in case["steps"] if "livePeerList" in step.get("expect", {}))

        self.assertEqual((256, 256, 256), (len(listed), len({send["sourceAddress"] for send in listed}), len({send["sourceAddress"] for send in trusted})))
        self.assertEqual((256, 255, 1), (expected["count"], len(expected["contains"]) - 1, len(expected["notContains"])))
        self.assertTrue(set(send["sourceAddress"] for send in trusted) == set(send["sourceAddress"] for send in listed))

    def test_a_session_that_the_device_ends_with_an_error_is_expected_to_close(self):
        closing = ("untrustedPeer", "rateLimited", "duplicateSession")
        for name, document in self.documents.items():
            if not name.startswith("scenarios/"):
                continue
            for case in document["cases"]:
                expects = [step["expect"] for step in case["steps"] if "expect" in step and "peer" in step["expect"]]
                for position, expected in enumerate(expects):
                    if expected.get("error", {}).get("code") not in closing:
                        continue
                    later = [other for other in expects[position + 1:] if (other["peer"], other.get("session")) == (expected["peer"], expected.get("session")) and "localState" not in other]
                    with self.subTest(case=case["name"]):
                        self.assertIn("sessionClosed", later[0] if later else {})

    def test_a_clipboard_files_request_of_the_device_is_expected_on_its_session(self):
        for case in self.documents["scenarios/clipboard.json"]["cases"]:
            steps = case["steps"]
            for position, step in enumerate(steps):
                if step.get("local", {}).get("action") != "sendClipboardFilesRequest":
                    continue
                with self.subTest(case=case["name"]):
                    following = [other for other in steps[position + 1:position + 3]]
                    self.assertTrue(all("peer" not in other or other["peer"]["action"] == "listen" for other in following))
                    self.assertEqual("clipboardFilesRequest", next(other["expect"]["message"]["type"] for other in following if "expect" in other))

    def test_a_presence_session_that_is_allowed_starts_with_presence_status(self):
        for name, document in self.documents.items():
            if not name.startswith("scenarios/"):
                continue
            for case in document["cases"]:
                steps = case["steps"]
                for position, step in enumerate(steps):
                    if step.get("peer", {}).get("action") != "connect" or step["peer"]["connectionPurpose"] != "presence":
                        continue
                    key = (step["peer"]["name"], step["peer"].get("session"))
                    following = next(other["expect"] for other in steps[position + 1:] if "expect" in other and (other["expect"].get("peer"), other["expect"].get("session")) == key)
                    with self.subTest(case=case["name"]):
                        self.assertTrue(following.get("message", {}).get("type") == "presenceStatus" or following.get("error", {}).get("code") == "untrustedPeer" or following.get("connectionRefused") is True)

    def test_presence_status_is_sent_again_exactly_when_the_battery_differs_by_5_points(self):
        case = next(entry for entry in self.documents["scenarios/phoneAlerts.json"]["cases"] if entry["name"].startswith("presence-status-battery") or "battery change of 4" in entry["name"] or entry["name"].startswith("presenceStatus is sent again only when the battery"))
        steps = case["steps"]
        last_sent = next(step["expect"]["message"]["batteryPercent"] for step in steps if step.get("expect", {}).get("message", {}).get("type") == "presenceStatus")
        for position, step in enumerate(steps):
            if step.get("local", {}).get("action") != "setBattery":
                continue
            percent = step["local"]["percent"]
            reply = steps[position + 1]["expect"]
            sent = abs(percent - last_sent) >= 5
            self.assertEqual(sent, "message" in reply)
            last_sent = percent if sent else last_sent

    def test_an_answer_that_ends_the_exchange_is_followed_by_the_close_of_the_receiver(self):
        for case in self.documents["scenarios/answers.json"]["cases"]:
            expects = [step["expect"] for step in case["steps"] if "expect" in step and "localState" not in step["expect"]]
            answer = expects[0]
            message = answer.get("message", {})
            exempt = "noMessage" in answer or message.get("type") == "resumeState" or (message.get("type") == "transferDecision" and message["decision"] == "accepted")
            with self.subTest(case=case["name"]):
                self.assertEqual(not exempt, len(expects) > 1 and expects[1].get("sessionClosed") == {"byPeer": False})


if __name__ == "__main__":
    unittest.main()
