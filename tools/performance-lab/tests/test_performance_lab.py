import unittest

from performance_lab import build_argument_parser, is_session_display


class DisplayRuleTest(unittest.TestCase):
    def test_the_session_display_is_refused_with_or_without_a_screen_number(self):
        self.assertTrue(is_session_display(":1", ":1"))
        self.assertTrue(is_session_display(":1.0", ":1"))
        self.assertTrue(is_session_display(":1", ":1.0"))

    def test_another_display_is_accepted(self):
        self.assertFalse(is_session_display(":9", ":1"))

    def test_without_a_session_display_nothing_is_refused(self):
        self.assertFalse(is_session_display(":9", None))
        self.assertFalse(is_session_display(":9", ""))

    def test_the_display_option_is_required(self):
        with self.assertRaises(SystemExit):
            build_argument_parser().parse_args(["desktop-startup", "--output-directory", "reports"])


if __name__ == "__main__":
    unittest.main()
