import json
import sys
from pathlib import Path

SIMPLE_STATUSES = ("C", "S")


def simple_case_folding(case_folding_text):
    mappings = {}
    for line in case_folding_text.splitlines():
        fields = [field.strip() for field in line.split("#", 1)[0].split(";")]
        if len(fields) >= 3 and fields[1] in SIMPLE_STATUSES:
            mappings[fields[0]] = fields[2]
    return dict(sorted(mappings.items()))


def main(arguments):
    source = Path(arguments[0])
    document = {
        "source": "https://www.unicode.org/Public/16.0.0/ucd/CaseFolding.txt",
        "unicodeVersion": "16.0.0",
        "statuses": list(SIMPLE_STATUSES),
        "mappings": simple_case_folding(source.read_text(encoding="utf-8")),
    }
    Path(arguments[1]).write_text(json.dumps(document, indent=0, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
