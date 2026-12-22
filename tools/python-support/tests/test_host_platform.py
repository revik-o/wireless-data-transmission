import unittest
from unittest import mock

from host_platform import current_platform, is_windows


class HostPlatformTest(unittest.TestCase):
    def test_linux_and_windows_are_named_after_the_interpreter_platform(self):
        with mock.patch("sys.platform", "linux"):
            self.assertEqual(current_platform(), "linux")
        with mock.patch("sys.platform", "win32"):
            self.assertEqual(current_platform(), "windows")

    def test_another_platform_is_not_supported(self):
        with mock.patch("sys.platform", "darwin"):
            with self.assertRaisesRegex(ValueError, "darwin"):
                current_platform()

    def test_only_win32_is_windows(self):
        with mock.patch("sys.platform", "win32"):
            self.assertTrue(is_windows())
        with mock.patch("sys.platform", "linux"):
            self.assertFalse(is_windows())


if __name__ == "__main__":
    unittest.main()
