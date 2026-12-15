#!/usr/bin/env python3
import json
import sys


def read_lines(path):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def cpu(report):
    return "%d+%d" % (report["userCpuMilliseconds"], report["systemCpuMilliseconds"])


def jvm_table(path):
    print("| Direction | Chunk MiB | Streams | Flush | Batch | MiB/s | Wall ms | Sender CPU ms (user+sys) | Receiver CPU ms (user+sys) | Flush ms (receiver) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for record in read_lines(path):
        send, receive = record["send"], record["receive"]
        print("| %s | %d | %d | %s | %d | %.0f | %.0f | %s | %s | %.0f |" % (
            record["direction"], record["chunkMebibytes"], record["streams"], record["flush"], send["batch"],
            send["mebibytesPerSecond"], send["wallMilliseconds"], cpu(send), cpu(receive), receive["flushMilliseconds"]))


def emulator_table(path):
    print("| Direction | Route | Total MiB | Chunk MiB | Streams | Flush | Batch | Device MiB/s | Host MiB/s | Device CPU ms (user+sys) | Receiver flush ms |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for record in read_lines(path):
        device, host = record["device"], record["host"]
        receiver = device if record["direction"] == "host-to-device" else host
        print("| %s | %s | %d | %d | %d | %s | %d | %.1f | %.1f | %s | %.0f |" % (
            record["direction"], record.get("route", "nat"), record["totalMebibytes"], record["chunkMebibytes"], record["streams"],
            record["flush"], record["batch"], device["mebibytesPerSecond"], host["mebibytesPerSecond"], cpu(device),
            receiver["flushMilliseconds"]))


if __name__ == "__main__":
    {"jvm": jvm_table, "emulator": emulator_table}[sys.argv[1]](sys.argv[2])
