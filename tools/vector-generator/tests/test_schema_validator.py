import unittest
from pathlib import Path

from schema_validator import SUPPORTED_KEYWORDS, SchemaLibrary, UnsupportedKeyword

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
CUSTOM = ("minimumUtf8ByteLength", "maximumUtf8ByteLength")


def fragments(node, document_name, found):
    if isinstance(node, dict):
        if any(keyword in node for keyword in CUSTOM):
            found.append((document_name, node))
        for member in node.values():
            fragments(member, document_name, found)
    elif isinstance(node, list):
        for member in node:
            fragments(member, document_name, found)
    return found


class SchemaValidatorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = SchemaLibrary(SCHEMAS)

    def test_loads_all_thirty_seven_schemas(self):
        self.assertEqual(37, len(self.library.documents))

    def test_every_keyword_of_the_schemas_is_supported(self):
        for name, document in self.library.documents.items():
            for document_name, node in fragments(document, name, []):
                self.assertTrue(set(node) <= SUPPORTED_KEYWORDS, document_name)

    def test_refuses_a_keyword_it_does_not_implement(self):
        with self.assertRaises(UnsupportedKeyword):
            self.library.check(1, {"multipleOf": 2}, "common.schema.json", "$")

    def test_a_string_one_byte_past_each_maximum_is_invalid(self):
        found = [entry for name, document in self.library.documents.items() for entry in fragments(document, name, []) if "maximumUtf8ByteLength" in entry[1]]
        self.assertGreaterEqual(len(found), 9)
        for document_name, fragment in found:
            limit = fragment["maximumUtf8ByteLength"]
            at_limit = "\u00e9" * (limit // 2) + "a" * (limit % 2)
            with self.subTest(document=document_name, limit=limit):
                self.assertEqual([], self.byte_problems(at_limit, fragment, document_name))
                self.assertTrue(self.byte_problems(at_limit + "a", fragment, document_name))

    def test_a_string_one_byte_below_each_minimum_is_invalid(self):
        for document_name, fragment in [entry for name, document in self.library.documents.items() for entry in fragments(document, name, []) if fragment_minimum(entry[1])]:
            minimum = fragment["minimumUtf8ByteLength"]
            with self.subTest(document=document_name, minimum=minimum):
                self.assertTrue(self.byte_problems("a" * (minimum - 1), fragment, document_name))

    def byte_problems(self, text, fragment, document_name):
        return [problem for problem in self.library.check(text, {"type": "string", **fragment}, document_name, "$") if "Utf8ByteLength" in problem]

    def test_if_then_else_and_not_any_of_apply(self):
        problems = self.library.problems("pairingResult.schema.json", {"type": "pairingResult", "trusted": False})

        self.assertTrue(problems)
        self.assertEqual([], self.library.problems("pairingResult.schema.json", {"type": "pairingResult", "trusted": False, "failureReason": "busy"}))

    def test_a_boolean_is_not_an_integer(self):
        self.assertTrue(self.library.problems("phoneAlertSubscription.schema.json", {"type": "phoneAlertSubscription", "enabled": 1}))

    def test_unknown_members_are_ignored_except_in_the_trace_schema(self):
        self.assertEqual([], self.library.problems("transferContinue.schema.json", {"type": "transferContinue", "transferIdentifier": "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b", "extra": 1}))


def fragment_minimum(fragment):
    return fragment.get("minimumUtf8ByteLength", 0) >= 1
