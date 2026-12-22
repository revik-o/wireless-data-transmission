import unittest
from unittest import mock

from startup_platform import current_platform


class StartupPlatformTest(unittest.TestCase):
    def test_linux_and_windows_are_named_after_the_interpreter_platform(self):
        with mock.patch("sys.platform", "linux"):
            self.assertEqual(current_platform(), "linux")
        with mock.patch("sys.platform", "win32"):
            self.assertEqual(current_platform(), "windows")

    def test_another_platform_has_no_startup_measurement(self):
        with mock.patch("sys.platform", "darwin"):
            with self.assertRaisesRegex(ValueError, "darwin"):
                current_platform()


if __name__ == "__main__":
    unittest.main()
