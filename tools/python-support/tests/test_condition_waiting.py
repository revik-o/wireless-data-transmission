import unittest

from condition_waiting import wait_until


class WaitUntilTest(unittest.TestCase):
    def test_returns_true_at_once_when_the_condition_already_holds(self):
        self.assertTrue(wait_until(lambda: True, timeout_seconds=0))

    def test_returns_true_when_the_condition_starts_to_hold_before_the_timeout(self):
        attempts = []

        def holds_on_third_attempt():
            attempts.append(1)
            return len(attempts) == 3

        self.assertTrue(wait_until(holds_on_third_attempt, timeout_seconds=5, poll_interval_seconds=0.001))
        self.assertEqual(len(attempts), 3)

    def test_returns_false_when_the_condition_never_holds(self):
        self.assertFalse(wait_until(lambda: False, timeout_seconds=0.05, poll_interval_seconds=0.01))


if __name__ == "__main__":
    unittest.main()
