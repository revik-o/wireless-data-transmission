import ipaddress
import json
import re
import unittest
from pathlib import Path

from listener_cases import listener_document
from listener_reference import bound_addresses
from message_bases import PAIRING_TOKEN
from responder_admission_reference import (
    ADMITTED,
    BINDING_DEADLINE_MILLISECONDS,
    DECISION_DEADLINE_MILLISECONDS,
    PAIRING_TIMER_MILLISECONDS,
    LIMIT_EXCEEDED,
    PAIRING_REJECTED,
    PAIRING_TRUSTED,
    TOKEN_VALID_MILLISECONDS,
    UNTRUSTED_PEER,
    ClosedSessionUsed,
    ResponderAdmission,
)
from scenario_admission_script import AdmissionScript
from scenario_catalog import build_scenarios
from scenario_pairing_cases import WRONG_TOKEN
from schema_validator import SchemaLibrary
from session_binding_reference import ACCEPTED, UNEXPECTED_MESSAGE, initiator_answer

TOKEN_PATTERN = re.compile(r"[A-Z2-7]{25}[AEIMQUY4]")

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"


def filled(reference, count=4):
    for number in range(count):
        reference.admit(f"session {number}", f"fingerprint {number}")
    return reference


class ResponderAdmissionTest(unittest.TestCase):
    def test_the_fifth_unknown_session_and_a_second_session_of_one_device_are_refused(self):
        reference = ResponderAdmission()

        self.assertEqual(ADMITTED, reference.admit("first", "a"))
        self.assertEqual(LIMIT_EXCEEDED, reference.admit("second", "a"))
        filled(reference, 3)
        self.assertEqual(LIMIT_EXCEEDED, reference.admit("fifth", "e"))

    def test_a_valid_token_is_admitted_beyond_the_limit_and_does_not_count(self):
        reference = filled(ResponderAdmission(PAIRING_TOKEN))

        self.assertEqual(ADMITTED, reference.admit("scanner", "s", PAIRING_TOKEN))
        reference.close("session 0")
        self.assertEqual(ADMITTED, reference.admit("replacement", "r"))
        self.assertEqual(LIMIT_EXCEEDED, reference.admit("another", "x"))

    def test_wrong_expired_and_used_tokens_get_the_normal_limit(self):
        wrong = filled(ResponderAdmission(PAIRING_TOKEN))
        expired = ResponderAdmission(PAIRING_TOKEN)
        expired.advance(TOKEN_VALID_MILLISECONDS)
        used = ResponderAdmission(PAIRING_TOKEN)
        used.admit("first scanner", "s", PAIRING_TOKEN)
        used.pairing_request("first scanner", PAIRING_TOKEN)

        self.assertEqual(LIMIT_EXCEEDED, wrong.admit("scanner", "s", WRONG_TOKEN))
        self.assertEqual(LIMIT_EXCEEDED, filled(expired).admit("scanner", "s", PAIRING_TOKEN))
        self.assertEqual(LIMIT_EXCEEDED, filled(used).admit("second scanner", "t", PAIRING_TOKEN))

    def test_a_token_is_valid_at_119999_ms_and_expired_at_120000_ms(self):
        reference = ResponderAdmission(PAIRING_TOKEN)
        reference.advance(TOKEN_VALID_MILLISECONDS - 1)
        filled(reference)

        self.assertEqual(ADMITTED, reference.admit("scanner", "s", PAIRING_TOKEN))
        reference.close("scanner")
        reference.advance(1)
        self.assertEqual(LIMIT_EXCEEDED, reference.admit("late scanner", "l", PAIRING_TOKEN))

    def test_a_token_admitted_session_must_pair_with_the_same_token(self):
        reference = filled(ResponderAdmission(PAIRING_TOKEN))
        reference.admit("scanner", "s", PAIRING_TOKEN)

        self.assertEqual(PAIRING_REJECTED, reference.pairing_request("scanner", WRONG_TOKEN))
        self.assertEqual(PAIRING_TRUSTED, reference.pairing_request("scanner", PAIRING_TOKEN))

    def test_a_handshake_that_raced_a_reset_is_closed_and_a_new_one_is_admitted(self):
        reference = ResponderAdmission(PAIRING_TOKEN, ["t"])
        reference.admit("presence", "t")
        reference.begin_handshake("raced")

        self.assertEqual(["presence"], reference.reset_identity())
        self.assertEqual(UNTRUSTED_PEER, reference.finish_handshake("raced", "r"))
        reference.begin_handshake("new")
        self.assertEqual(ADMITTED, reference.finish_handshake("new", "r"))
        self.assertFalse(reference.token_is_valid(PAIRING_TOKEN))


    def test_a_session_closed_by_its_binding_deadline_cannot_be_used_by_a_later_step(self):
        script = AdmissionScript("closed", "closed", "scanner", shown_token=PAIRING_TOKEN)
        script.connect("scanner").advance(TOKEN_VALID_MILLISECONDS)

        with self.assertRaises(ClosedSessionUsed):
            script.pair("scanner", PAIRING_TOKEN)

    def test_one_token_session_per_valid_token_and_pairing_only(self):
        reference = ResponderAdmission(PAIRING_TOKEN)
        reference.admit("scanner", "s", PAIRING_TOKEN)

        self.assertEqual(LIMIT_EXCEEDED, reference.admit("second scanner", "t", PAIRING_TOKEN))
        self.assertEqual(UNTRUSTED_PEER, reference.refuse_non_pairing_message("scanner"))
        self.assertEqual(ADMITTED, reference.admit("second scanner", "t", PAIRING_TOKEN))

    def test_the_binding_deadline_closes_at_10000_ms_and_a_request_moves_to_the_pairing_timer(self):
        reference = ResponderAdmission(PAIRING_TOKEN)
        reference.admit("silent", "a")
        reference.admit("scanner", "s", PAIRING_TOKEN)

        self.assertEqual([], reference.advance(BINDING_DEADLINE_MILLISECONDS - 1))
        self.assertEqual(PAIRING_TRUSTED, reference.pairing_request("scanner", PAIRING_TOKEN))
        self.assertEqual(["silent"], reference.advance(1))
        self.assertEqual([], reference.advance(PAIRING_TIMER_MILLISECONDS - 2))
        self.assertEqual(["scanner"], reference.advance(1))

    def test_an_unknown_offer_is_answered_busy_at_exactly_the_decision_deadline_unless_decided(self):
        reference = ResponderAdmission()
        reference.admit("waiting", "w")
        reference.admit("decided", "d")
        reference.offer("waiting")
        reference.offer("decided")
        reference.decide("decided")

        self.assertEqual([], reference.advance(DECISION_DEADLINE_MILLISECONDS - 1))
        self.assertEqual(["waiting"], reference.advance(1))
        self.assertEqual({"waiting"}, reference.answered_busy)
        self.assertIn("decided", reference.open_sessions)

    def test_the_responder_closes_a_token_session_after_its_false_result(self):
        reference = ResponderAdmission(PAIRING_TOKEN)
        reference.admit("scanner", "s", PAIRING_TOKEN)

        self.assertTrue(reference.responder_closes_after_its_result("scanner", reference.pairing_request("scanner", WRONG_TOKEN)))

    def test_an_initiator_rejects_binding_messages_until_it_sends_one(self):
        self.assertEqual(UNEXPECTED_MESSAGE, initiator_answer(False, "transferOffer"))
        self.assertEqual(UNEXPECTED_MESSAGE, initiator_answer(False, "pairingRequest"))
        self.assertEqual(ACCEPTED, initiator_answer(True, "pairingResult"))
        self.assertEqual(UNEXPECTED_MESSAGE, initiator_answer(False, "pairingResult"))
        self.assertEqual(UNEXPECTED_MESSAGE, initiator_answer(False, "presenceStatus"))
        self.assertEqual(ACCEPTED, initiator_answer(False, "error"))


class ListenerAddressTest(unittest.TestCase):
    def test_hidden_without_the_pairing_screen_binds_nothing(self):
        interfaces = [{"name": "wlan0", "address": "192.168.1.10", "prefixLength": 24, "up": True}]

        self.assertEqual([], bound_addresses("hidden", False, interfaces))
        self.assertEqual(["192.168.1.10"], bound_addresses("hidden", True, interfaces))

    def test_no_case_binds_the_wildcard_or_a_non_private_address(self):
        private = [ipaddress.ip_network(text) for text in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")]
        for case in listener_document()["cases"]:
            with self.subTest(case=case["name"]):
                self.assertNotIn("0.0.0.0", case["expectedBoundAddresses"])
                for address in case["expectedBoundAddresses"]:
                    self.assertTrue(any(ipaddress.ip_address(address) in network for network in private))
                    self.assertIn(address, [entry["address"] for entry in case["interfaces"] if entry["up"]])


class AdmissionScenarioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = build_scenarios(SchemaLibrary(SCHEMAS))

    def cases(self):
        return [case for document in self.documents.values() for case in document["cases"]]

    def test_every_intent_token_has_the_token_syntax(self):
        tokens = [step["peer"]["pairingToken"] for case in self.cases() for step in case["steps"] if "pairingToken" in step.get("peer", {})]

        self.assertGreater(len(tokens), 0)
        for token in tokens:
            self.assertTrue(TOKEN_PATTERN.fullmatch(token))

    def test_every_finished_handshake_was_paused_before_message_three(self):
        for case in self.cases():
            paused = set()
            with self.subTest(case=case["name"]):
                for step in case["steps"]:
                    action = step.get("peer", {})
                    if action.get("pauseBeforeMessageThree"):
                        paused.add((action["name"], action.get("session")))
                    if action.get("action") == "finishHandshake":
                        self.assertIn((action["name"], action.get("session")), paused)

    def test_a_limit_refusal_is_the_only_record_before_the_close(self):
        refusals = 0
        for case in self.cases():
            steps = case["steps"]
            for index, step in enumerate(steps):
                if step.get("expect", {}).get("error", {}).get("code") == "limitExceeded":
                    refusals += 1
                    with self.subTest(case=case["name"]):
                        self.assertEqual("connect", steps[index - 1]["peer"]["action"])
                        self.assertIn("sessionClosed", steps[index + 1]["expect"])
        self.assertGreaterEqual(refusals, 7)

    def test_the_listener_cases_refuse_every_connection_while_the_listener_is_closed(self):
        case = next(entry for entry in self.documents["scenarios/trust.json"]["cases"] if entry["name"].startswith("A hidden device with the pairing screen closed"))
        listener_open = None
        for index, step in enumerate(case["steps"]):
            state = step.get("expect", {}).get("localState", {}).get("listener")
            if state is not None:
                listener_open = state["open"]
            if step.get("peer", {}).get("action") == "connect":
                with self.subTest(step=index):
                    refused = case["steps"][index + 1].get("expect", {}).get("connectionRefused", False)
                    self.assertEqual(not listener_open, refused)

    def test_the_listener_document_survives_a_json_round_trip_with_every_member(self):
        document = listener_document()

        self.assertEqual(document, json.loads(json.dumps(document)))
        for case in document["cases"]:
            with self.subTest(case=case["name"]):
                self.assertEqual({"name", "visibility", "pairingScreenOpen", "announcedPort", "interfaces", "expectedBoundAddresses"}, set(case))

    def test_every_close_in_an_admission_case_waits_for_the_unknown_session_count(self):
        closes = 0
        for case in self.cases():
            steps = case["steps"]
            if not any("unknownSessions" in step.get("expect", {}).get("localState", {}) for step in steps):
                continue
            for index, step in enumerate(steps):
                if step.get("peer", {}).get("action") == "close":
                    closes += 1
                    with self.subTest(case=case["name"], step=index):
                        self.assertIn("unknownSessions", steps[index + 1]["expect"]["localState"])
        self.assertGreaterEqual(closes, 4)
