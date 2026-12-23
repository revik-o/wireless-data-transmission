import argparse
import functools
import resource
import subprocess
import sys
import time
from pathlib import Path

FUZZ_DIRECTORY = Path(__file__).resolve().parent
REPOSITORY = FUZZ_DIRECTORY.parents[1]
VECTORS_DIRECTORY = REPOSITORY / "docs" / "protocol" / "vectors"
BINARY_DIRECTORY = FUZZ_DIRECTORY / "target" / "x86_64-unknown-linux-gnu" / "release"
DEFAULT_WORK_DIRECTORY = Path.home() / ".cache" / "wdt-fuzz"
UNIT_TIMEOUT_SECONDS = 1
ADDRESS_SPACE_LIMIT_BYTES = 512 * 1024 * 1024
RESIDENT_MEMORY_LIMIT_MEGABYTES = 256
MAXIMUM_INPUT_BYTES_BY_TARGET = {
    "record_decoder": 65536,
    "control_message_decoder": 65536,
    "connection_intent_decoder": 512,
    "discovery_datagram_decoder": 2048,
    "qr_pairing_code_parser": 1024,
}

sys.path.insert(0, str(FUZZ_DIRECTORY))

import libfuzzer_statistics
import seed_corpus


def target_directories(work_directory, target_name):
    target_directory = Path(work_directory) / target_name
    return target_directory / "corpus", target_directory / "artifacts", target_directory / "fuzz.log"


def fuzzer_command(target_name, work_directory, seconds_per_target):
    corpus_directory, artifact_directory, _ = target_directories(work_directory, target_name)
    return [
        str(BINARY_DIRECTORY / target_name),
        str(corpus_directory),
        f"-artifact_prefix={artifact_directory}/",
        f"-max_total_time={seconds_per_target}",
        f"-max_len={MAXIMUM_INPUT_BYTES_BY_TARGET[target_name]}",
        f"-timeout={UNIT_TIMEOUT_SECONDS}",
        f"-rss_limit_mb={RESIDENT_MEMORY_LIMIT_MEGABYTES}",
        "-print_final_stats=1",
    ]


def limit_address_space(limit_bytes):
    resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))


def artifact_modification_times(artifact_directory):
    return {
        artifact.name: artifact.stat().st_mtime_ns for artifact in artifact_directory.iterdir() if artifact.is_file()
    }


def build_targets():
    subprocess.run(["cargo", "build", "--release", "--locked"], cwd=FUZZ_DIRECTORY, check=True)


def prepare_target(target_name, work_directory):
    corpus_directory, artifact_directory, _ = target_directories(work_directory, target_name)
    artifact_directory.mkdir(parents=True, exist_ok=True)
    seeds = seed_corpus.seeds_for_target(VECTORS_DIRECTORY, target_name)
    return seed_corpus.write_seeds(seeds, corpus_directory)


def start_target(target_name, work_directory, seconds_per_target):
    _, _, log_path = target_directories(work_directory, target_name)
    log_file = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        fuzzer_command(target_name, work_directory, seconds_per_target),
        stdout=log_file,
        stderr=subprocess.STDOUT,
        preexec_fn=functools.partial(limit_address_space, ADDRESS_SPACE_LIMIT_BYTES),
    )
    return process, log_file


def wait_for_targets(processes, started_at, poll_seconds=1.0):
    durations = {}
    while len(durations) < len(processes):
        for target_name, process in processes.items():
            if target_name not in durations and process.poll() is not None:
                durations[target_name] = round(time.monotonic() - started_at)
        if len(durations) < len(processes):
            time.sleep(poll_seconds)
    return durations


def summarize_target(target_name, work_directory, exit_status, duration_seconds, earlier_artifacts):
    _, artifact_directory, log_path = target_directories(work_directory, target_name)
    statistics = libfuzzer_statistics.final_statistics(log_path.read_text(encoding="utf-8", errors="replace"))
    return libfuzzer_statistics.FuzzRunSummary(
        target_name=target_name,
        executed_unit_count=libfuzzer_statistics.integer_statistic(statistics, "number_of_executed_units"),
        duration_seconds=duration_seconds,
        new_unit_count=libfuzzer_statistics.integer_statistic(statistics, "new_units_added"),
        finding_count=sum(
            1
            for name, modification_time in artifact_modification_times(artifact_directory).items()
            if earlier_artifacts.get(name) != modification_time
        ),
        exit_status=exit_status,
    )


def run_campaign(target_names, work_directory, seconds_per_target):
    earlier_artifacts = {}
    for target_name in target_names:
        seed_count = prepare_target(target_name, work_directory)
        _, artifact_directory, _ = target_directories(work_directory, target_name)
        earlier_artifacts[target_name] = artifact_modification_times(artifact_directory)
        print(f"{target_name}: {seed_count} seeds from {VECTORS_DIRECTORY.relative_to(REPOSITORY)}")
    started_at = time.monotonic()
    running = {
        target_name: start_target(target_name, work_directory, seconds_per_target) for target_name in target_names
    }
    processes = {target_name: process for target_name, (process, _) in running.items()}
    durations = wait_for_targets(processes, started_at)
    summaries = []
    for target_name, (process, log_file) in running.items():
        log_file.close()
        summary = summarize_target(
            target_name,
            work_directory,
            process.returncode,
            durations[target_name],
            earlier_artifacts[target_name],
        )
        summaries.append(summary)
    return summaries


def parse_arguments(arguments):
    parser = argparse.ArgumentParser(description="Builds the WDT fuzz targets and runs them in parallel.")
    target_names = sorted(MAXIMUM_INPUT_BYTES_BY_TARGET)
    parser.add_argument("--targets", nargs="+", choices=target_names, default=target_names)
    parser.add_argument("--seconds-per-target", type=int, default=600)
    parser.add_argument("--work-directory", type=Path, default=DEFAULT_WORK_DIRECTORY)
    parser.add_argument("--skip-build", action="store_true")
    return parser.parse_args(arguments)


def main(arguments):
    options = parse_arguments(arguments)
    if not options.skip_build:
        build_targets()
    summaries = run_campaign(options.targets, options.work_directory, options.seconds_per_target)
    for summary in summaries:
        print(summary.as_line())
    return 1 if any(summary.has_failed for summary in summaries) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
