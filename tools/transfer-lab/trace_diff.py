import argparse
import sys
from pathlib import Path

LAB_DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB_DIRECTORY))

from lab_trace_alignment import DEFAULT_IGNORED_FIELDS, TraceFormatError, describe_divergence, find_first_divergence, read_trace

IDENTICAL, DIVERGED, UNUSABLE = 0, 1, 2


def build_parser():
    parser = argparse.ArgumentParser(prog="trace_diff.py")
    parser.add_argument("left")
    parser.add_argument("right")
    parser.add_argument("--ignore-event", action="append", default=[])
    parser.add_argument("--ignore-field", action="append", default=[])
    return parser


def main(arguments):
    ignored_fields = (*DEFAULT_IGNORED_FIELDS, *arguments.ignore_field)
    try:
        left = read_trace(arguments.left, arguments.ignore_event)
        right = read_trace(arguments.right, arguments.ignore_event)
    except (OSError, TraceFormatError) as error:
        print(f"trace_diff.py: {error}", file=sys.stderr)
        return UNUSABLE
    divergence = find_first_divergence(left, right, ignored_fields)
    if divergence is None:
        print(f"the traces agree on {len(left)} events")
        return IDENTICAL
    print(describe_divergence(divergence))
    return DIVERGED


if __name__ == "__main__":
    sys.exit(main(build_parser().parse_args()))
