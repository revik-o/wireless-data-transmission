import copy
import json
import unittest
from pathlib import Path

from schema_validator import SchemaLibrary
from scenario_catalog import SCENARIO_SETS, build_scenarios
from scenario_discovery_cases import FINGERPRINTS_PER_ADDRESS, LIST_LIMIT, REPLIES_PER_SECOND

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"


PAIRING_REQUEST = "a pairing request that the device accepts"
OWN_PAIRING_REQUEST = "a pairing request of the device"
ASKED_OFFER = "an offer that the user is asked about"
TRUSTED_OFFER = "an offer of a trusted device"
EXCHANGE_AS_RESPONDER = [("expect", "sasCommitment"), ("sendSas", "sasNonce"), ("expect", "sasReveal"), ("expect", "shownCode")]
EXCHANGE_AS_INITIATOR = [("sendSas", "sasCommitment"), ("expect", "sasNonce"), ("sendSas", "sasReveal"), ("expect", "shownCode")]
COMPLETE_EXCHANGE_SETS = ("discovery", "clipboard", "pairing", "trust", "phoneAlerts", "answers")
SESSION_LEVEL_CODES = ("untrustedPeer", "duplicateSession", "limitExceeded", "rateLimited", "transferNotFound", "unsupportedMessageType", "unexpectedMessage", "malformedMessage", "callUnsupported", "internalError")
CASES_THAT_SEND_SUCH_A_CODE_WITH_A_TRANSFER_IDENTIFIER_ON_PURPOSE = ()


def session_of(step):
    action, expected = step.get("peer", {}), step.get("expect", {})
    shown = expected.get("localState", {}).get("shownCode")
    if shown:
        return shown["peer"], shown.get("session")
    return action.get("name", expected.get("peer")), action.get("session", expected.get("session"))


def exchange_kind_of(step):
    action, expected = step.get("peer", {}), step.get("expect", {})
    if action.get("action") == "sendSas":
        return "sendSas", action["message"]
    if "shownCode" in expected.get("localState", {}):
        return "expect", "shownCode"
    return ("expect", expected["sasMessage"]) if "sasMessage" in expected else None


def is_exchange_at(steps, position, session, exchange):
    following = steps[position + 1:position + 1 + len(exchange)]
    return [exchange_kind_of(step) for step in following] == exchange and all(session_of(step) == session for step in following)


def is_answered_at_once(steps, position, session, refusals):
    if position + 1 >= len(steps) or "expect" not in steps[position + 1] or session_of(steps[position + 1]) != session:
        return False
    expected = steps[position + 1]["expect"]
    message = expected.get("message", {})
    return "error" in expected or "sessionClosed" in expected or (message.get("type"), message.get("failureReason")) in refusals


REFUSED_REQUEST = {("pairingResult", "busy"), ("pairingResult", "pairingRejected")}
ANSWERED_OFFER = {("transferDecision", None), ("transferCancel", None)}


def code_triggers(case):
    fingerprints = {peer["deviceFingerprint"]: peer["name"] for peer in case["setup"].get("peers", [])}
    trusted = {entry.get("peer") or fingerprints.get(entry.get("deviceFingerprint")) for entry in case["setup"].get("trustStore", [])}
    steps = case["steps"]
    for position, step in enumerate(steps):
        action, local, expected = step.get("peer", {}), step.get("local", {}), step.get("expect", {})
        session = session_of(step)
        sent = json.loads(action["json"]) if action.get("action") == "send" else {}
        if local.get("action") == "removeTrustedDevice":
            trusted.discard(local["peer"])
        if local.get("action") == "resetIdentity":
            trusted.clear()
        if expected.get("localState", {}).get("trust", {}).get("source") in ("pairing", "incomingOffer"):
            trusted.add(expected["localState"]["trust"]["peer"])
        if sent.get("type") == "pairingRequest" and "pairingToken" not in sent and not is_answered_at_once(steps, position, session, REFUSED_REQUEST):
            yield PAIRING_REQUEST, position, session
        if expected.get("message", {}).get("type") == "pairingRequest" and "pairingToken" not in expected["message"]:
            yield OWN_PAIRING_REQUEST, position, session
        if sent.get("type") == "transferOffer" and session[0] in trusted:
            yield TRUSTED_OFFER, position, session
        elif sent.get("type") == "transferOffer" and not is_answered_at_once(steps, position, session, ANSWERED_OFFER):
            yield ASKED_OFFER, position, session


def exchange_problems(documents):
    problems = []
    for document in documents.values():
        for case in document["cases"]:
            steps = case["steps"]
            for kind, position, session in code_triggers(case):
                if kind == TRUSTED_OFFER:
                    wrong = any(exchange_kind_of(step) == ("expect", "sasCommitment") and session_of(step) == session for step in steps[position + 1:])
                else:
                    wrong = not is_exchange_at(steps, position, session, EXCHANGE_AS_INITIATOR if kind == OWN_PAIRING_REQUEST else EXCHANGE_AS_RESPONDER)
                if wrong:
                    problems.append((case["name"], kind))
    return problems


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
                        elif action.get("action") in ("send", "sendSas", "ping", "close", "finishHandshake"):
                            self.assertIn((action["name"], action.get("session")), connected)

    def test_pairing_covers_each_failure_reason_and_both_roles(self):
        text = json.dumps(self.documents["scenarios/pairing.json"])

        for reason in ("pairingRejected", "busy", "sasMismatch", "cancelled", "pairingTimedOut"):
            self.assertIn(reason, text)
        self.assertIn("rateLimited", text)
        self.assertIn("startPairing", text)

    def test_no_session_level_error_of_the_harness_names_a_transfer(self):
        named = []
        for document in self.documents.values():
            for case in document["cases"]:
                sent = [json.loads(step["peer"]["json"]) for step in case["steps"] if step.get("peer", {}).get("action") == "send"]
                if any(message.get("type") == "error" and message["code"] in SESSION_LEVEL_CODES and "transferIdentifier" in message for message in sent):
                    named.append(case["name"])

        self.assertEqual(list(CASES_THAT_SEND_SUCH_A_CODE_WITH_A_TRANSFER_IDENTIFIER_ON_PURPOSE), named)

    def complete_exchange_documents(self):
        return {f"scenarios/{name}.json": self.documents[f"scenarios/{name}.json"] for name in COMPLETE_EXCHANGE_SETS}

    def exchanges_of(self, case):
        events = {}
        for step in case["steps"]:
            action, expected = step.get("peer", {}), step.get("expect", {})
            shown = expected.get("localState", {}).get("shownCode")
            if shown and not shown.get("shown", True):
                continue
            if action.get("action") == "sendSas":
                events.setdefault((action["name"], action.get("session")), []).append(("harness", action["message"], action["nonceHex"]))
            elif "sasMessage" in expected:
                events.setdefault((expected["peer"], expected.get("session")), []).append(("device", expected["sasMessage"], None))
            elif shown:
                events.setdefault((shown["peer"], shown.get("session")), []).append(("device", "shownCode", None))
        return events

    def test_every_code_exchange_has_its_three_messages_in_order_and_then_the_code(self):
        responder = [("device", "sasCommitment"), ("harness", "sasNonce"), ("device", "sasReveal"), ("device", "shownCode")]
        initiator = [("harness", "sasCommitment"), ("device", "sasNonce"), ("harness", "sasReveal"), ("device", "shownCode")]
        roles = set()
        for document in self.complete_exchange_documents().values():
            for case in document["cases"]:
                for events in self.exchanges_of(case).values():
                    order = [event[:2] for event in events]
                    nonces = [event[2] for event in events if event[2]]
                    with self.subTest(case=case["name"]):
                        self.assertIn(order, (responder, initiator))
                        self.assertEqual(1, len(set(nonces)))
                        roles.add("responder" if order == responder else "initiator")

        self.assertEqual({"responder", "initiator"}, roles)

    def test_no_two_code_exchanges_share_a_nonce(self):
        nonces = [{event[2] for event in events if event[2]} for document in self.documents.values() for case in document["cases"] for events in self.exchanges_of(case).values()]

        self.assertEqual(sum(len(used) for used in nonces), len(set().union(*nonces)))

    def test_a_code_is_shown_only_after_a_commitment_a_nonce_and_a_reveal_that_opens_it(self):
        for document in self.documents.values():
            for case in document["cases"]:
                for events in self.exchanges_of(case).values():
                    messages = []
                    with self.subTest(case=case["name"]):
                        for side, kind, nonce in events:
                            if kind != "shownCode":
                                messages.append((side, kind, nonce))
                                continue
                            commitment = next(message for message in messages if message[1] == "sasCommitment")
                            reveal = next(message for message in reversed(messages) if message[1] == "sasReveal")
                            self.assertIn("sasNonce", [message[1] for message in messages])
                            if commitment[0] == "harness":
                                self.assertEqual(commitment[2], reveal[2])
                            messages = []

    def test_a_code_is_shown_before_either_user_confirms_or_refuses_it(self):
        for name in ("pairing", "trust"):
            for case in self.documents[f"scenarios/{name}.json"]["cases"]:
                steps = case["steps"]
                sent = [json.loads(step["peer"].get("json", "{}")) for step in steps if "peer" in step]
                started = [step["local"] for step in steps if step.get("local", {}).get("action") == "startPairing"]
                needs_a_code = any(message.get("type") == "pairingRequest" and "pairingToken" not in message for message in sent) or any("qrToken" not in action for action in started)
                if not needs_a_code:
                    continue
                confirms = [
                    position for position, step in enumerate(steps)
                    if step.get("local", {}).get("action") == "answerPairing"
                    or step.get("expect", {}).get("message", {}).get("type") == "pairingConfirmation"
                    or (name == "pairing" and json.loads(step.get("peer", {}).get("json", "{}")).get("type") == "pairingConfirmation")
                ]
                shown = [position for position, step in enumerate(steps) if "shownCode" in step.get("expect", {}).get("localState", {})]
                with self.subTest(case=case["name"]):
                    if confirms:
                        self.assertTrue(shown and shown[0] < confirms[0])

    def test_no_clock_advance_leaves_a_code_exchange_half_done(self):
        for document in self.complete_exchange_documents().values():
            for case in document["cases"]:
                waiting = set()
                with self.subTest(case=case["name"]):
                    for step in case["steps"]:
                        action, expected = step.get("peer", {}), step.get("expect", {})
                        if expected.get("sasMessage") == "sasCommitment" or (action.get("action") == "sendSas" and action["message"] == "sasCommitment"):
                            waiting.add(action.get("name", expected.get("peer")))
                        if "shownCode" in expected.get("localState", {}):
                            waiting.discard(expected["localState"]["shownCode"]["peer"])
                        if step.get("local", {}).get("action") == "advanceTestClock":
                            self.assertEqual(set(), waiting)

    def first_trigger(self, documents, wanted):
        for document in documents.values():
            for case in document["cases"]:
                for kind, position, session in code_triggers(case):
                    if kind == wanted:
                        return case, position, session
        self.fail(f"no scenario has {wanted}")

    def test_a_code_is_exchanged_for_each_accepted_request_and_asked_offer_and_for_no_trusted_offer(self):
        self.assertEqual([], exchange_problems(self.complete_exchange_documents()))

    def test_a_missing_exchange_of_each_kind_is_found(self):
        for kind in (PAIRING_REQUEST, OWN_PAIRING_REQUEST, ASKED_OFFER):
            documents = copy.deepcopy(self.complete_exchange_documents())
            case, position, _ = self.first_trigger(documents, kind)
            del case["steps"][position + 1:position + 1 + len(EXCHANGE_AS_RESPONDER)]
            with self.subTest(kind=kind):
                self.assertEqual([(case["name"], kind)], exchange_problems(documents))

    def test_an_exchange_for_an_offer_of_a_trusted_device_is_found(self):
        documents = copy.deepcopy(self.complete_exchange_documents())
        case, position, (label, session) = self.first_trigger(documents, TRUSTED_OFFER)
        planted = {"expect": {"peer": label, **({"session": session} if session else {}), "sasMessage": "sasCommitment", "withinMilliseconds": 1000}}
        case["steps"].insert(position + 1, planted)

        self.assertEqual([(case["name"], TRUSTED_OFFER)], exchange_problems(documents))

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
