import contextlib
import hashlib
import hmac
import io
import json
import unittest
from pathlib import Path
from unittest import mock

import sas_reference
import sas_worked_example
from generate_vectors import main
from sas_cases import commitment_check_document, sas_document
from sas_worked_example import WorkedExampleViolation, read_worked_example, verify_worked_example

PROTOCOL = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "PROTOCOL.md"
PROTOCOL_TEXT = PROTOCOL.read_text(encoding="utf-8")
CHECK_MEMBERS = ("handshakeHashHex", "responderNonceHex", "commitmentHex")


def independent_commitment(handshake_hash, responder_nonce):
    return hashlib.sha256(b"WDT SAS commitment v1" + handshake_hash + responder_nonce).digest()


def independent_sas_bytes(handshake_hash, responder_nonce, initiator_nonce):
    pseudorandom_key = hmac.new(bytes(32), handshake_hash + responder_nonce + initiator_nonce, hashlib.sha256).digest()
    return hmac.new(pseudorandom_key, b"WDT SAS v2\x01", hashlib.sha256).digest()[:8]


def differing_bits(first_hex, second_hex):
    return bin(int(first_hex, 16) ^ int(second_hex, 16)).count("1")


class WorkedExampleTest(unittest.TestCase):
    def test_the_reference_computes_the_example_of_the_protocol(self):
        verify_worked_example(PROTOCOL_TEXT)

    def test_the_code_vectors_hold_the_example_as_the_text_states_it(self):
        example = read_worked_example(PROTOCOL_TEXT)
        case = next(entry for entry in sas_document()["cases"] if entry["name"] == "the example of PROTOCOL.md 4.4")

        self.assertEqual(
            (example["handshakeHash"].hex(), example["responderNonce"].hex(), example["initiatorNonce"].hex()),
            (case["handshakeHashHex"], case["responderNonceHex"], case["initiatorNonceHex"]),
        )
        self.assertEqual((example["commitment"], example["sasBytes"], example["code"]), (case["commitmentHex"], case["sasBytesHex"], case["code"]))

    def assert_refused(self):
        with self.assertRaises(WorkedExampleViolation):
            verify_worked_example(PROTOCOL_TEXT)

    def test_a_planted_swap_of_the_nonces_is_caught(self):
        real = sas_reference.sas_code
        with mock.patch.object(sas_worked_example, "sas_code", lambda handshake_hash, responder_nonce, initiator_nonce: real(handshake_hash, initiator_nonce, responder_nonce)):
            self.assert_refused()

    def test_a_missing_label_is_caught(self):
        for label in ("SAS_COMMITMENT_LABEL", "SAS_INFO"):
            with self.subTest(label=label), mock.patch.object(sas_reference, label, b""):
                self.assert_refused()

    def test_a_wrong_label_is_caught(self):
        for label, wrong in (("SAS_COMMITMENT_LABEL", b"WDT SAS commitment v2"), ("SAS_INFO", b"WDT SAS v1"), ("SAS_INFO", b"WDT SAS v2\x00")):
            with self.subTest(label=label, wrong=wrong), mock.patch.object(sas_reference, label, wrong):
                self.assert_refused()

    def test_a_text_without_the_example_is_refused(self):
        with self.assertRaises(WorkedExampleViolation):
            verify_worked_example(PROTOCOL_TEXT.replace("- Example: with `handshakeHash`", "- Example, with `handshakeHash`"))

    def test_the_generator_stops_when_its_reference_disagrees_with_the_example(self):
        with mock.patch.object(sas_reference, "SAS_INFO", b"WDT SAS v1"), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(WorkedExampleViolation):
                main(["--check"])


class CodeVectorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {case["name"]: case for case in sas_document()["cases"]}

    def test_every_case_follows_the_formulas_of_the_protocol(self):
        for name, case in self.cases.items():
            inputs = [bytes.fromhex(case[member]) for member in ("handshakeHashHex", "responderNonceHex", "initiatorNonceHex")]
            with self.subTest(case=name):
                self.assertEqual({32}, {len(value) for value in inputs})
                self.assertEqual(independent_commitment(*inputs[:2]).hex(), case["commitmentHex"])
                self.assertEqual(independent_sas_bytes(*inputs).hex(), case["sasBytesHex"])
                self.assertEqual("%06d" % (int(case["sasBytesHex"][:8], 16) % 1000000), case["code"])

    def test_the_codes_include_leading_zeros_an_unsigned_reading_and_the_top_of_the_range(self):
        codes = [case["code"] for case in self.cases.values()]

        for zeros in ("00000", "000", "0"):
            self.assertTrue(any(code.startswith(zeros) and code[len(zeros)] != "0" for code in codes), zeros)
        self.assertGreater(int(self.cases["a code above 999,000"]["code"]), 999000)
        self.assertGreaterEqual(int(self.cases["first byte 80 or more, an unsigned reading"]["sasBytesHex"][:2], 16), 0x80)

    def test_each_change_of_one_input_of_the_example_and_the_swap_give_another_code(self):
        example = self.cases["the example of PROTOCOL.md 4.4"]
        members = ("handshakeHashHex", "responderNonceHex", "initiatorNonceHex")
        variants = [case for name, case in self.cases.items() if name.startswith("the example with")]

        self.assertEqual(4, len(variants))
        self.assertEqual(5, len({case["code"] for case in [example, *variants]}))
        for case in variants[:3]:
            with self.subTest(case=case["name"]):
                self.assertEqual([1], [differing_bits(example[member], case[member]) for member in members if example[member] != case[member]])
        swapped = variants[3]
        self.assertEqual((example["handshakeHashHex"], example["initiatorNonceHex"], example["responderNonceHex"]), tuple(swapped[member] for member in members))


class CommitmentCheckVectorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = commitment_check_document()["cases"]
        cls.valid = cls.cases[0]
        cls.refused = {case["name"]: case for case in cls.cases if case["expected"] == "refused"}

    def accepts(self, case):
        return independent_commitment(bytes.fromhex(case["handshakeHashHex"]), bytes.fromhex(case["responderNonceHex"])).hex() == case["commitmentHex"]

    def test_the_expected_results_follow_the_formula(self):
        for case in self.cases:
            with self.subTest(case=case["name"]):
                self.assertEqual(case["expected"] == "valid", self.accepts(case))

    def test_each_refused_case_differs_from_the_valid_one_in_the_named_member_only(self):
        for name, case in self.refused.items():
            with self.subTest(case=name):
                self.assertEqual([case["changedMember"]], [member for member in CHECK_MEMBERS if case[member] != self.valid[member]])
                self.assertTrue(self.accepts({**case, case["changedMember"]: self.valid[case["changedMember"]]}))

    def test_the_one_bit_cases_change_one_bit(self):
        for name, case in self.refused.items():
            if "bit" in name:
                with self.subTest(case=name):
                    self.assertEqual(1, differing_bits(case[case["changedMember"]], self.valid[case["changedMember"]]))

    def test_the_named_commitments_are_what_their_names_say(self):
        handshake_hash, responder_nonce = bytes.fromhex(self.valid["handshakeHashHex"]), bytes.fromhex(self.valid["responderNonceHex"])
        initiator_nonce = read_worked_example(PROTOCOL_TEXT)["initiatorNonce"]

        self.assertEqual(hashlib.sha256(handshake_hash + responder_nonce).hexdigest(), self.refused["a commitment without the label"]["commitmentHex"])
        self.assertEqual(independent_commitment(handshake_hash, initiator_nonce).hex(), self.refused["a commitment with the initiator nonce in place of the responder nonce"]["commitmentHex"])
        self.assertEqual(initiator_nonce.hex(), self.refused["the initiator nonce revealed in place of the responder nonce"]["responderNonceHex"])
        other_session = self.cases[1]
        self.assertEqual(other_session["commitmentHex"], self.refused["a commitment that another session made for the same nonce"]["commitmentHex"])
        self.assertEqual(other_session["handshakeHashHex"], self.refused["the initiator has the handshake hash of another session"]["handshakeHashHex"])

    def test_every_refused_case_names_the_failure_of_both_uses(self):
        self.assertEqual({("sasMismatch", "malformedMessage")}, {(case["pairingFailureReason"], case["offerFailureCode"]) for case in self.refused.values()})


class ExchangeMessageVectorTest(unittest.TestCase):
    MEMBERS = {"sasCommitment": "commitment", "sasNonce": "initiatorNonce", "sasReveal": "responderNonce"}

    def test_each_case_is_wrong_in_the_member_of_the_message_only(self):
        vectors = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "vectors" / "messages"
        for type_name, member in self.MEMBERS.items():
            cases = json.loads((vectors / f"{type_name}.json").read_text(encoding="utf-8"))["cases"]
            allowed = {"type", member, "extra", *self.MEMBERS.values()}
            for case in cases:
                message = json.loads(case["json"])
                with self.subTest(type=type_name, case=case["name"]):
                    self.assertEqual(type_name, message["type"])
                    self.assertLessEqual(set(message), allowed)
                    value = message.get(member)
                    well_formed = isinstance(value, str) and len(value) == 64 and set(value) <= set("0123456789abcdef")
                    self.assertEqual(case["expected"] == "valid", well_formed)


if __name__ == "__main__":
    unittest.main()
