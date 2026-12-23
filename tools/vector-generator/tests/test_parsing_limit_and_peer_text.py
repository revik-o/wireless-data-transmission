import unittest
from pathlib import Path

from discovery_parsing_reference import OVER_LIMIT, PARSED, ParsingReference
from peer_text_reference import SEVERAL_LINES, SINGLE_LINE, clean_text, has_nothing_to_see
from scenario_builder import datagram_bytes
from scenario_catalog import build_scenarios
from scenario_discovery_cases import LOCAL_SUBNET
from scenario_discovery_parsing_cases import discovery_parsing_scenarios
from schema_validator import SchemaLibrary

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
SOURCE = "192.168.1.20"
DATAGRAM = datagram_bytes("announce", b"{}")


class ParsingLimitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = SchemaLibrary(SCHEMAS)

    def filled(self, count, source=SOURCE):
        reference = ParsingReference(self.library, LOCAL_SUBNET)
        for _ in range(count):
            reference.receive(DATAGRAM, source)
        return reference

    def test_the_seventeenth_datagram_of_an_address_is_over_the_limit(self):
        reference = self.filled(15)

        self.assertNotEqual(OVER_LIMIT, reference.receive(DATAGRAM, SOURCE))
        self.assertEqual(OVER_LIMIT, reference.receive(DATAGRAM, SOURCE))

    def test_the_five_hundred_and_thirteenth_datagram_is_over_the_limit(self):
        reference = ParsingReference(self.library, LOCAL_SUBNET)
        for number in range(511):
            reference.receive(DATAGRAM, f"192.168.1.{10 + number // 16}")

        self.assertNotEqual(OVER_LIMIT, reference.receive(DATAGRAM, "192.168.1.200"))
        self.assertEqual(OVER_LIMIT, reference.receive(DATAGRAM, "192.168.1.201"))

    def test_the_payload_of_a_parsed_datagram_is_between_2_and_1200_bytes(self):
        for length, counted in ((1, 0), (2, 1), (1200, 1), (1201, 0)):
            with self.subTest(length=length):
                reference = self.filled(0)
                reference.receive(datagram_bytes("announce", b" " * length), SOURCE)

                self.assertEqual(counted, len(reference.parsed))

    def test_every_expectation_of_the_limit_cases_holds_when_the_steps_are_replayed(self):
        for scenario in discovery_parsing_scenarios(self.library):
            case = scenario.to_document()
            reference, last_outcome = ParsingReference(self.library, case["setup"]["localSubnet"], case["setup"].get("identity", {}).get("deviceFingerprint")), None
            for position, step in enumerate(case["steps"]):
                with self.subTest(case=case["name"], step=position):
                    if step.get("local", {}).get("action") == "advanceTestClock":
                        reference.advance(step["local"]["milliseconds"])
                    elif "peer" in step:
                        last_outcome = reference.receive(bytes.fromhex(step["peer"]["datagramHex"]), step["peer"]["sourceAddress"])
                    elif "livePeerList" in step.get("expect", {}):
                        expected = step["expect"]["livePeerList"]
                        self.assertEqual(expected["count"], len(reference.entries))
                        self.assertEqual(sorted(expected["contains"]), sorted(reference.entries))
                        self.assertEqual([], [name for name in expected.get("notContains", []) if name in reference.entries])
                        for entry in expected.get("entries", []):
                            self.assertEqual(entry["tcpPort"], reference.entries[entry["deviceFingerprint"]][1])
                    elif "expect" in step:
                        self.assertTrue(step["expect"]["noDatagram"])
                        self.assertNotEqual(PARSED, last_outcome)

    def test_every_discovery_case_of_an_earlier_revision_stays_inside_the_limits(self):
        cases = build_scenarios(self.library)["scenarios/discovery.json"]["cases"]
        limit_names = {scenario.to_document()["name"] for scenario in discovery_parsing_scenarios(self.library)}
        earlier = [case for case in cases if case["name"] not in limit_names]

        self.assertEqual(8, len(cases) - len(earlier))
        for case in earlier:
            with self.subTest(case=case["name"]):
                reference = ParsingReference(self.library, case["setup"]["localSubnet"])
                for step in case["steps"]:
                    if step.get("local", {}).get("action") == "advanceTestClock":
                        reference.advance(step["local"]["milliseconds"])
                    peer = step.get("peer", {})
                    if peer.get("action") == "sendDatagram":
                        source = peer["sourceAddress"]
                        datagram = bytes.fromhex(peer["datagramHex"])
                        inside = reference.header_is_valid(datagram)
                        self.assertFalse(inside and reference.over_a_limit(source))
                        if inside:
                            reference.parsed.append((reference.now, source))


class PeerTextTest(unittest.TestCase):
    def test_every_code_point_is_replaced_removed_or_kept_as_the_table_says(self):
        replaced = {*range(0x20), *range(0x7F, 0xA0), *range(0x2028, 0x202F), *range(0x2066, 0x206A)}
        removed = {0x061C, 0x17B4, 0x17B5, 0x200B, 0x200E, 0x200F, *range(0x2060, 0x2066), *range(0x206A, 0x2070), 0xFEFF, *range(0xFFF0, 0xFFFC)}
        for code in range(0x110000):
            character = chr(code)
            expected = "\ufffd" if code in replaced else "" if code in removed else character
            if clean_text(character, SINGLE_LINE) != expected:
                self.fail(f"U+{code:04X}")

    def test_several_lines_keep_line_breaks_and_tabs_only(self):
        breaks = {0x0A, 0x0D, 0x2028, 0x2029}
        for code in range(0x3000):
            character = chr(code)
            expected = "\n" if code in breaks else "\t" if code == 0x09 else clean_text(character, SINGLE_LINE)
            if clean_text(character, SEVERAL_LINES) != expected:
                self.fail(f"U+{code:04X}")

    def test_the_characters_that_show_nothing_are_those_of_the_table(self):
        nothing = {0x20, 0xA0, 0xAD, 0x34F, 0x115F, 0x1160, 0x1680, *range(0x180B, 0x1810), *range(0x2000, 0x200B), 0x200C, 0x200D, 0x202F, 0x205F, 0x2800, 0x3000, 0x3164, *range(0xFE00, 0xFE10), 0xFFA0, *range(0x13430, 0x13440), 0x13441, 0x13442, 0x16FE4, *range(0x1BCA0, 0x1BCA4), 0x1D159, *range(0x1D173, 0x1D17B), *range(0xE0000, 0xE1000)}
        for code in range(0x110000):
            if has_nothing_to_see(chr(code)) != (code in nothing):
                self.fail(f"U+{code:04X}")


if __name__ == "__main__":
    unittest.main()
