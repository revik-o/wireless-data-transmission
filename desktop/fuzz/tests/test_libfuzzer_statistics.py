import unittest

import libfuzzer_statistics

FINAL_STATISTICS_LOG = """#100000\tDONE   cov: 120 ft: 400 corp: 50/2Kb exec/s: 5000 rss: 40Mb
Done 100000 runs in 20 second(s)
stat::number_of_executed_units: 100000
stat::average_exec_per_sec:     5000
stat::new_units_added:          37
stat::slowest_unit_time_sec:    0
stat::peak_rss_mb:              40
"""


def summary(finding_count, exit_status, executed_unit_count=1):
    return libfuzzer_statistics.FuzzRunSummary(
        target_name="record_decoder",
        executed_unit_count=executed_unit_count,
        duration_seconds=1,
        new_unit_count=0,
        finding_count=finding_count,
        exit_status=exit_status,
    )


class LibfuzzerStatisticsTest(unittest.TestCase):
    def test_reads_the_final_statistics_lines(self):
        statistics = libfuzzer_statistics.final_statistics(FINAL_STATISTICS_LOG)

        self.assertEqual(libfuzzer_statistics.integer_statistic(statistics, "number_of_executed_units"), 100000)
        self.assertEqual(libfuzzer_statistics.integer_statistic(statistics, "new_units_added"), 37)

    def test_a_missing_statistic_counts_as_zero(self):
        statistics = libfuzzer_statistics.final_statistics("==1== ERROR: libFuzzer: deadly signal")

        self.assertEqual(libfuzzer_statistics.integer_statistic(statistics, "number_of_executed_units"), 0)

    def test_an_artifact_or_a_failing_exit_status_fails_the_run(self):
        self.assertFalse(summary(0, 0).has_failed)
        self.assertTrue(summary(1, 0).has_failed)
        self.assertTrue(summary(0, 77).has_failed)

    def test_a_run_without_an_executed_unit_fails(self):
        self.assertTrue(summary(0, 0, executed_unit_count=0).has_failed)

    def test_the_summary_line_names_executions_duration_and_findings(self):
        self.assertEqual(
            summary(0, 0).as_line(),
            "record_decoder: executions=1 duration=1s new_units=0 findings=0 exit_status=0",
        )


if __name__ == "__main__":
    unittest.main()
