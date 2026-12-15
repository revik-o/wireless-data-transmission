import unittest

from host_description import (
    parse_cpu_model,
    parse_logical_core_count,
    parse_operating_system_name,
    parse_total_memory_mebibytes,
)
from x11_display import DisplayQueryError, parse_display_description

CPU_INFORMATION = "processor\t: 0\nmodel name\t: Example CPU 3000\n\nprocessor\t: 1\nmodel name\t: Example CPU 3000\n"
DISPLAY_REPORT = """vendor string:    The X.Org Foundation
vendor release number:    12101016
screen #0:
  dimensions:    1600x1000 pixels (542x339 millimeters)
"""


class HostDescriptionTest(unittest.TestCase):
    def test_the_cpu_model_and_core_count_come_from_the_processor_listing(self):
        self.assertEqual(parse_cpu_model(CPU_INFORMATION), "Example CPU 3000")
        self.assertEqual(parse_logical_core_count(CPU_INFORMATION), 2)

    def test_an_unreadable_processor_listing_gives_unknown(self):
        self.assertEqual(parse_cpu_model(""), "unknown")
        self.assertEqual(parse_logical_core_count(""), 0)

    def test_memory_is_converted_from_kibibytes_to_mebibytes(self):
        self.assertEqual(parse_total_memory_mebibytes("MemTotal:       16384000 kB\nMemFree: 1 kB\n"), 16000)
        self.assertIsNone(parse_total_memory_mebibytes(""))

    def test_the_operating_system_name_is_the_pretty_name(self):
        self.assertEqual(parse_operating_system_name('NAME="X"\nPRETTY_NAME="Example Linux 1"\n'), "Example Linux 1")

    def test_a_display_report_gives_the_size_and_the_server(self):
        description = parse_display_description(":9", DISPLAY_REPORT)

        self.assertEqual((description.width, description.height), (1600, 1000))
        self.assertEqual(description.vendor, "The X.Org Foundation")
        self.assertEqual(description.release, "12101016")

    def test_a_display_report_without_dimensions_is_refused(self):
        with self.assertRaises(DisplayQueryError):
            parse_display_description(":9", "vendor string: none\n")


if __name__ == "__main__":
    unittest.main()
