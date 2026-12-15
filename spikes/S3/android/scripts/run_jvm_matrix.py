#!/usr/bin/env python3
import argparse
import json
import os
import subprocess
import sys

CELLS = (
    [(chunk, streams, "batch") for chunk in (4, 8) for streams in (1, 2, 4)]
    + [(chunk, 2, "none") for chunk in (4, 8)]
)
REVERSE_CELLS = [(8, 2, "batch"), (4, 2, "batch")]


def parse_arguments():
    parser = argparse.ArgumentParser(description="Kotlin JVM against Rust s3-peer, localhost matrix")
    parser.add_argument("--rust-peer", required=True)
    parser.add_argument("--kotlin-peer", required=True)
    parser.add_argument("--work-directory", required=True)
    parser.add_argument("--total-mebibytes", type=int, default=1024)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--results", required=True)
    return parser.parse_args()


def report_of(output):
    lines = [line for line in output.splitlines() if line]
    if not lines or lines[-1] != "ok":
        raise RuntimeError("peer did not report ok: " + output)
    return json.loads(lines[-2])


def run_cell(arguments, direction, chunk, streams, flush):
    output_file = os.path.join(arguments.work_directory, "received.bin")
    receiver_command = (
        [arguments.rust_peer, "receive", "--listen", "127.0.0.1:0", "--output", output_file]
        if direction == "kotlin-to-rust"
        else [arguments.kotlin_peer, "receive", "--listen", "127.0.0.1:0", "--output", output_file]
    )
    sender_executable = arguments.kotlin_peer if direction == "kotlin-to-rust" else arguments.rust_peer
    receiver = subprocess.Popen(receiver_command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        port = receiver.stderr.readline().strip().rsplit(":", 1)[1]
        sender = subprocess.run(
            [sender_executable, "send", "--connect", "127.0.0.1:" + port,
             "--total-mebibytes", str(arguments.total_mebibytes), "--chunk-mebibytes", str(chunk),
             "--streams", str(streams), "--batch", str(arguments.batch), "--flush", flush],
            capture_output=True, text=True, timeout=900, check=False)
        receiver_output, receiver_error = receiver.communicate(timeout=900)
        if sender.returncode != 0 or receiver.returncode != 0:
            raise RuntimeError("cell failed: " + sender.stderr + receiver_error)
        return {"direction": direction, "chunkMebibytes": chunk, "streams": streams, "flush": flush,
                "send": report_of(sender.stdout), "receive": report_of(receiver_output)}
    finally:
        if receiver.poll() is None:
            receiver.kill()
            receiver.wait()
        if os.path.exists(output_file):
            os.remove(output_file)


def main():
    arguments = parse_arguments()
    os.makedirs(arguments.work_directory, exist_ok=True)
    with open(arguments.results, "w", encoding="utf-8") as results:
        for direction, cells in (("kotlin-to-rust", CELLS), ("rust-to-kotlin", REVERSE_CELLS)):
            for chunk, streams, flush in cells:
                subprocess.run(["sync"], check=False)
                outcome = run_cell(arguments, direction, chunk, streams, flush)
                results.write(json.dumps(outcome) + "\n")
                results.flush()
                print(direction, chunk, streams, flush, outcome["send"]["mebibytesPerSecond"], file=sys.stderr)


if __name__ == "__main__":
    main()
