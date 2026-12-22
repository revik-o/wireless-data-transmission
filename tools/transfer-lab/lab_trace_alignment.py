import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_IGNORED_FIELDS = (
    "monotonicMilliseconds",
    "epochMilliseconds",
    "implementation",
    "transferIdentifier",
    "delayMilliseconds",
    "availableBytes",
)
CONTROL_LANE = "control"
STREAM_FIELD = "streamIndex"
PRECEDING_EVENT_COUNT = 3


class TraceFormatError(Exception):
    pass


@dataclass(frozen=True)
class TraceLine:
    line_number: int
    content: dict


@dataclass
class Divergence:
    lane: str
    position: int
    left: TraceLine | None
    right: TraceLine | None
    differing_fields: list
    preceding: list = field(default_factory=list)

    def sort_key(self):
        reference = self.left or self.right
        return (reference.line_number, self.lane)


def read_trace(path, ignored_events=()):
    lines = []
    for line_number, text in enumerate(Path(path).read_text().splitlines(), start=1):
        if not text.strip():
            continue
        try:
            content = json.loads(text)
        except ValueError as error:
            raise TraceFormatError(f"{path} line {line_number} is not JSON: {error}") from error
        if not isinstance(content, dict) or "event" not in content:
            raise TraceFormatError(f"{path} line {line_number} is not a trace event object")
        if content["event"] not in ignored_events:
            lines.append(TraceLine(line_number, content))
    return lines


def comparable(line, ignored_fields):
    return {name: value for name, value in line.content.items() if name not in ignored_fields}


def lane_of(line, ignored_fields):
    if STREAM_FIELD in ignored_fields or STREAM_FIELD not in line.content:
        return CONTROL_LANE
    return f"stream {line.content[STREAM_FIELD]}"


def split_into_lanes(lines, ignored_fields):
    lanes = {}
    for line in lines:
        lanes.setdefault(lane_of(line, ignored_fields), []).append(line)
    return lanes


def differing_fields(left, right, ignored_fields):
    left_fields = comparable(left, ignored_fields) if left else {}
    right_fields = comparable(right, ignored_fields) if right else {}
    return sorted(name for name in left_fields.keys() | right_fields.keys() if left_fields.get(name) != right_fields.get(name))


def first_divergence_in_lane(lane, left_lines, right_lines, ignored_fields):
    for position in range(max(len(left_lines), len(right_lines))):
        left = left_lines[position] if position < len(left_lines) else None
        right = right_lines[position] if position < len(right_lines) else None
        differences = differing_fields(left, right, ignored_fields)
        if differences:
            return Divergence(lane, position, left, right, differences, left_lines[max(0, position - PRECEDING_EVENT_COUNT) : position])
    return None


def find_first_divergence(left_lines, right_lines, ignored_fields=DEFAULT_IGNORED_FIELDS):
    left_lanes = split_into_lanes(left_lines, ignored_fields)
    right_lanes = split_into_lanes(right_lines, ignored_fields)
    divergences = [
        divergence
        for lane in sorted(left_lanes.keys() | right_lanes.keys())
        for divergence in [first_divergence_in_lane(lane, left_lanes.get(lane, []), right_lanes.get(lane, []), ignored_fields)]
        if divergence
    ]
    return min(divergences, key=Divergence.sort_key) if divergences else None


def describe_line(side, line):
    return f"  {side} line {line.line_number}: {json.dumps(line.content, sort_keys=True)}" if line else f"  {side}: the trace has no event here"


def describe_divergence(divergence):
    lines = [
        f"first divergence in lane {divergence.lane} at event {divergence.position}",
        describe_line("left ", divergence.left),
        describe_line("right", divergence.right),
        f"  differing fields: {', '.join(divergence.differing_fields)}",
    ]
    lines += [f"  preceding, equal on both sides, line {line.line_number}: {line.content['event']}" for line in divergence.preceding]
    return "\n".join(lines)
