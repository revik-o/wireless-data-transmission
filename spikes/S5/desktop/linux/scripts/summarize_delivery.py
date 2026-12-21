import json
import os
import sys


def expected_entries(root_folder):
    root_bytes = os.fsencode(root_folder)
    return [os.path.join(root_bytes, name) for name in sorted(os.listdir(root_bytes))]


def summarize(records_file, first_record_number, root_folder):
    with open(records_file, encoding="utf-8") as opened:
        records = [json.loads(line) for line in opened if line.strip()]
    selected = records[first_record_number:]
    if not selected:
        return {"recordFound": False}
    delivered = [bytes.fromhex(path["bytesHexadecimal"]) for record in selected for path in record["paths"]]
    expected = expected_entries(root_folder)
    missing = [entry for entry in expected if entry not in delivered]
    return {
        "recordFound": True,
        "sources": sorted({record["source"] for record in selected}),
        "invocationCount": len(selected),
        "pathsPerInvocation": [len(record["paths"]) for record in selected],
        "expectedCount": len(expected),
        "exactCount": len(expected) - len(missing),
        "missing": [os.path.basename(entry).decode("utf-8", "backslashreplace") for entry in missing],
    }


if __name__ == "__main__":
    print(json.dumps(summarize(sys.argv[1], int(sys.argv[2]), sys.argv[3]), ensure_ascii=False))
