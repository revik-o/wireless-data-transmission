#!/usr/bin/env python3
import collections
import json
import sys


def summarize(path):
    counts = collections.Counter()
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            if record["event"] == "received":
                name = (record["body"] or {}).get("deviceName", "-")
                counts[("received", record["kind"], name, record["source"][0])] += 1
            elif record["event"] == "answered":
                counts[("answered", "-", "-", record["destination"][0])] += 1
    if not counts:
        print("host received nothing")
    for (event, kind, name, address), count in sorted(counts.items()):
        print(f"{event} kind={kind} deviceName={name} from={address} count={count}")


if __name__ == "__main__":
    summarize(sys.argv[1])
