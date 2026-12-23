import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fuzz_campaign
import seed_corpus

STUB_TARGET_NAME = "qr_pairing_code_parser"
STUB_PREAMBLE = """#!/bin/sh
for argument in "$@"; do
    case "$argument" in
        -artifact_prefix=*) artifact_prefix="${argument#-artifact_prefix=}" ;;
    esac
done
"""
REPORT_EXECUTIONS = 'echo "stat::number_of_executed_units: 5"\n'
WRITE_ARTIFACT = 'echo input > "${artifact_prefix}crash-stub"\n'


class FinishingProcess:
    def __init__(self, clock, finishing_time):
        self.clock = clock
        self.finishing_time = finishing_time

    def poll(self):
        return 0 if self.clock.now >= self.finishing_time else None


class SteppingClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FuzzCampaignTest(unittest.TestCase):
    def test_each_target_reports_its_own_duration_whatever_the_order_they_stop_in(self):
        clock = SteppingClock()
        processes = {"long_running": FinishingProcess(clock, 600), "stops_early": FinishingProcess(clock, 5)}

        with mock.patch.object(fuzz_campaign, "time", clock):
            durations = fuzz_campaign.wait_for_targets(processes, 0.0)

        self.assertEqual(durations, {"long_running": 600, "stops_early": 5})

    def test_every_target_has_seed_sources_and_an_input_limit(self):
        self.assertEqual(set(fuzz_campaign.MAXIMUM_INPUT_BYTES_BY_TARGET), set(seed_corpus.SEED_SOURCES_BY_TARGET))

    def test_every_target_is_a_binary_of_the_fuzz_crate(self):
        manifest = (fuzz_campaign.FUZZ_DIRECTORY / "Cargo.toml").read_text(encoding="utf-8")

        for target_name in fuzz_campaign.MAXIMUM_INPUT_BYTES_BY_TARGET:
            with self.subTest(target_name=target_name):
                self.assertIn(f'name = "{target_name}"', manifest)

    def test_the_fuzzer_keeps_corpus_artifacts_and_limits_under_the_work_directory(self):
        work_directory = Path("/work")

        command = fuzz_campaign.fuzzer_command("qr_pairing_code_parser", work_directory, 600)

        self.assertEqual(command[1], "/work/qr_pairing_code_parser/corpus")
        self.assertIn("-artifact_prefix=/work/qr_pairing_code_parser/artifacts/", command)
        self.assertIn("-max_total_time=600", command)
        self.assertIn("-max_len=1024", command)
        self.assertIn("-timeout=1", command)

    def test_the_default_work_directory_is_outside_the_temporary_directory(self):
        self.assertEqual(fuzz_campaign.DEFAULT_WORK_DIRECTORY, Path.home() / ".cache" / "wdt-fuzz")


class CampaignExitCodeTest(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.directory = Path(temporary_directory.name)
        self.work_directory = self.directory / "work"
        _, self.artifact_directory, self.log_path = fuzz_campaign.target_directories(
            self.work_directory, STUB_TARGET_NAME
        )

    def run_main_with_stub(self, script_body):
        binary = self.directory / STUB_TARGET_NAME
        binary.write_text(STUB_PREAMBLE + script_body, encoding="utf-8")
        binary.chmod(0o755)
        arguments = ["--skip-build", "--targets", STUB_TARGET_NAME, "--work-directory", str(self.work_directory)]
        with mock.patch.object(fuzz_campaign, "BINARY_DIRECTORY", self.directory):
            with contextlib.redirect_stdout(io.StringIO()):
                return fuzz_campaign.main(arguments)

    def leave_artifact_of_an_earlier_run(self):
        self.artifact_directory.mkdir(parents=True)
        artifact = self.artifact_directory / "crash-stub"
        artifact.write_text("input", encoding="utf-8")
        os.utime(artifact, ns=(0, 0))

    def test_a_clean_run_exits_with_zero(self):
        self.assertEqual(self.run_main_with_stub(REPORT_EXECUTIONS), 0)

    def test_a_new_artifact_exits_with_one(self):
        self.assertEqual(self.run_main_with_stub(REPORT_EXECUTIONS + WRITE_ARTIFACT), 1)

    def test_a_failing_target_exits_with_one(self):
        self.assertEqual(self.run_main_with_stub(REPORT_EXECUTIONS + "exit 77\n"), 1)

    def test_a_target_that_reports_no_executions_exits_with_one(self):
        self.assertEqual(self.run_main_with_stub("exit 0\n"), 1)

    def test_an_artifact_of_an_earlier_run_is_kept_and_not_counted(self):
        self.leave_artifact_of_an_earlier_run()

        self.assertEqual(self.run_main_with_stub(REPORT_EXECUTIONS), 0)
        self.assertTrue((self.artifact_directory / "crash-stub").is_file())

    def test_an_earlier_artifact_that_is_written_again_is_counted(self):
        self.leave_artifact_of_an_earlier_run()

        self.assertEqual(self.run_main_with_stub(REPORT_EXECUTIONS + WRITE_ARTIFACT), 1)

    def test_every_target_runs_under_the_address_space_limit(self):
        self.run_main_with_stub(REPORT_EXECUTIONS + 'echo "address_space_kibibytes=$(ulimit -v)"\n')

        log_text = self.log_path.read_text(encoding="utf-8")
        self.assertIn(f"address_space_kibibytes={fuzz_campaign.ADDRESS_SPACE_LIMIT_BYTES // 1024}\n", log_text)


if __name__ == "__main__":
    unittest.main()
