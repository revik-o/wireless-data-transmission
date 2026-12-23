import unittest

from strict_json import SyntaxViolation, parse_document


class StrictJsonTest(unittest.TestCase):
    def failures(self, text):
        return parse_document(text).lexical_failures

    def test_accepts_a_plain_object_without_findings(self):
        parsed = parse_document('{"a":[1,2,{"b":"c"}],"d":true}')

        self.assertEqual({"a": [1, 2, {"b": "c"}], "d": True}, parsed.value)
        self.assertEqual([], parsed.lexical_failures)

    def test_reports_a_repeated_member_name_after_unescaping(self):
        self.assertTrue(self.failures('{"a":1,"\\u0061":2}'))

    def test_marks_a_repeated_top_level_type_member(self):
        self.assertTrue(parse_document('{"type":"a","\\u0074ype":"b"}').repeated_top_level_type)
        self.assertFalse(parse_document('{"x":{"type":1,"type":2}}').repeated_top_level_type)

    def test_reports_null_and_non_plain_integers(self):
        for text in ("null", "1.0", "1e3", "1E3", "-0", "-1", "9007199254740992"):
            with self.subTest(text=text):
                self.assertTrue(self.failures(f'{{"a":{text}}}'))

    def test_accepts_integers_up_to_two_to_the_fifty_third_minus_one(self):
        self.assertEqual([], self.failures('{"a":9007199254740991}'))

    def test_reports_unpaired_surrogates_and_accepts_a_pair(self):
        for text in ('"\\ud800"', '"\\udc00"', '"\\ud800\\u0041"'):
            with self.subTest(text=text):
                self.assertTrue(self.failures(f'{{"a":{text}}}'))
        self.assertEqual([], self.failures('{"a":"\\ud83d\\ude00"}'))

    def test_an_unpaired_surrogate_in_a_member_name_counts_as_itself(self):
        parsed = parse_document('{"ty\\ud800pe":1,"type":2,"a\\ud800":3,"a\\udc00":4}')

        self.assertEqual(["ty\ud800pe", "type", "a\ud800", "a\udc00"], list(parsed.value))
        self.assertEqual(set(), parsed.repeated_top_level_names)

    def test_refuses_syntax_errors(self):
        for text in ('{"a":01}', '{"a":"\t"}', '{"a":1,}', '{"a":NaN}', '{"a":1} x', '{"a":"\\x"}', '{"a":'):
            with self.subTest(text=text), self.assertRaises(SyntaxViolation):
                parse_document(text)

    def test_nesting_of_eight_levels_is_accepted_and_nine_is_refused(self):
        parse_document('{"a":' + "[" * 7 + "1" + "]" * 7 + "}")

        with self.assertRaises(SyntaxViolation):
            parse_document('{"a":' + "[" * 8 + "1" + "]" * 8 + "}")
