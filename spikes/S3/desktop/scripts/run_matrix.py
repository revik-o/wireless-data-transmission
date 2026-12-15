#!/usr/bin/env python3
import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import time

CHUNK_MEBIBYTES = (1, 4, 8)
STREAM_COUNTS = (1, 2, 4)
BATCH_CHUNKS = 8
RUN_TIMEOUT_SECONDS = 180
FLUSH_ROWS = (
    ("chunk", BATCH_CHUNKS),
    ("batch", BATCH_CHUNKS),
    ("none", BATCH_CHUNKS),
    ("chunk", 1),
)


def host_description(output_directory):
    processor = "unknown"
    with open("/proc/cpuinfo", encoding="utf-8") as cpuinfo:
        for line in cpuinfo:
            if line.startswith("model name"):
                processor = line.split(":", 1)[1].strip()
                break
    logical_cpus = os.cpu_count()
    filesystem = subprocess.run(
        ["findmnt", "-T", output_directory, "-no", "FSTYPE,SOURCE"],
        capture_output=True, text=True, check=False,
    ).stdout.strip()
    block_device = filesystem.split()[-1] if filesystem else ""
    return {
        "cpu": f"{processor} ({logical_cpus} logical CPUs)",
        "kernel": platform.release(),
        "outputDirectory": output_directory,
        "fileSystem": filesystem,
        "blockDevice": block_device,
    }


def run_once(peer, output_file, total_mebibytes, chunk_mebibytes, streams, flush, batch):
    receiver = subprocess.Popen(
        [peer, "receive", "--listen", "127.0.0.1:0", "--output", output_file],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    sender = None
    try:
        announcement = receiver.stderr.readline().strip()
        address = announcement.removeprefix("listening ")
        sender = subprocess.Popen(
            [peer, "send", "--connect", address,
             "--total-mebibytes", str(total_mebibytes),
             "--chunk-mebibytes", str(chunk_mebibytes),
             "--streams", str(streams), "--batch", str(batch), "--flush", flush],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        sender_output, sender_error = sender.communicate(timeout=RUN_TIMEOUT_SECONDS)
        receiver_output, receiver_error = receiver.communicate(timeout=RUN_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        for process in (sender, receiver):
            if process is not None:
                process.kill()
                process.wait()
        raise
    if sender.returncode != 0 or receiver.returncode != 0:
        raise RuntimeError(f"peer failed: sender={sender_error!r} receiver={receiver_error!r}")
    sender_lines = sender_output.strip().splitlines()
    receiver_lines = receiver_output.strip().splitlines()
    if sender_lines[-1] != "ok" or receiver_lines[-1] != "ok":
        raise RuntimeError("missing ok line")
    return json.loads(sender_lines[0]), json.loads(receiver_lines[0])


def median_of(reports, field):
    return statistics.median(report[field] for report in reports)


def run_cell(peer, output_file, total_mebibytes, chunk_mebibytes, streams, flush, batch, repetitions):
    sender_reports = []
    receiver_reports = []
    for _ in range(repetitions):
        subprocess.run(["sync"], check=True)
        sender_report, receiver_report = run_once(
            peer, output_file, total_mebibytes, chunk_mebibytes, streams, flush, batch)
        os.remove(output_file)
        sender_reports.append(sender_report)
        receiver_reports.append(receiver_report)
    return {
        "chunkMebibytes": chunk_mebibytes,
        "streams": streams,
        "flush": flush,
        "batch": batch,
        "mebibytesPerSecond": median_of(receiver_reports, "mebibytesPerSecond"),
        "wallMilliseconds": median_of(receiver_reports, "wallMilliseconds"),
        "senderWallMilliseconds": median_of(sender_reports, "wallMilliseconds"),
        "senderUserCpuMilliseconds": median_of(sender_reports, "userCpuMilliseconds"),
        "senderSystemCpuMilliseconds": median_of(sender_reports, "systemCpuMilliseconds"),
        "receiverUserCpuMilliseconds": median_of(receiver_reports, "userCpuMilliseconds"),
        "receiverSystemCpuMilliseconds": median_of(receiver_reports, "systemCpuMilliseconds"),
        "flushMilliseconds": median_of(receiver_reports, "flushMilliseconds"),
        "digestMilliseconds": median_of(receiver_reports, "digestMilliseconds"),
        "throughputRuns": [report["mebibytesPerSecond"] for report in receiver_reports],
    }


def format_table(rows):
    header = ("| Chunk MiB | Streams | Flush | Batch | MiB/s | Wall ms | Sender CPU ms (user+sys) "
              "| Receiver CPU ms (user+sys) | Flush ms (sum over streams) | Digest ms |")
    separator = "|---|---|---|---|---|---|---|---|---|---|"
    lines = [header, separator]
    for row in rows:
        sender_cpu = f"{row['senderUserCpuMilliseconds']:.0f}+{row['senderSystemCpuMilliseconds']:.0f}"
        receiver_cpu = f"{row['receiverUserCpuMilliseconds']:.0f}+{row['receiverSystemCpuMilliseconds']:.0f}"
        lines.append(
            f"| {row['chunkMebibytes']} | {row['streams']} | {row['flush']} | {row['batch']} "
            f"| {row['mebibytesPerSecond']:.0f} | {row['wallMilliseconds']:.0f} "
            f"| {sender_cpu} | {receiver_cpu} | {row['flushMilliseconds']:.0f} | {row['digestMilliseconds']:.0f} |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--peer", required=True)
    parser.add_argument("--output-directory", required=True)
    parser.add_argument("--total-mebibytes", type=int, default=1024)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--results", default=None)
    arguments = parser.parse_args()

    os.makedirs(arguments.output_directory, exist_ok=True)
    output_directory = os.path.realpath(arguments.output_directory)
    output_file = os.path.join(output_directory, "s3-matrix-output.bin")
    host = host_description(output_directory)
    print(json.dumps(host, indent=2), flush=True)
    if host["fileSystem"].split()[0] in ("tmpfs", "ramfs"):
        sys.exit("the output directory is on a memory file system")

    rows = []
    for flush, batch in FLUSH_ROWS:
        for chunk_mebibytes in CHUNK_MEBIBYTES:
            for streams in STREAM_COUNTS:
                started = time.monotonic()
                row = run_cell(arguments.peer, output_file, arguments.total_mebibytes,
                               chunk_mebibytes, streams, flush, batch, arguments.repetitions)
                rows.append(row)
                print(f"chunk={chunk_mebibytes} streams={streams} flush={flush} "
                      f"median={row['mebibytesPerSecond']:.0f} MiB/s runs={row['throughputRuns']} "
                      f"({time.monotonic() - started:.0f} s)", file=sys.stderr, flush=True)
    print(format_table(rows))
    if arguments.results:
        with open(arguments.results, "w", encoding="utf-8") as results_file:
            json.dump({"host": host, "rows": rows}, results_file, indent=2)
    if os.path.exists(output_file):
        os.remove(output_file)


if __name__ == "__main__":
    main()
