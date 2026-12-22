import re

from transition_tables import ANY_INPUT, ANY_OUTPUT, ANY_STATE, SAME_STATE, all_states, is_ignored, matching_rows, next_states, required_pairs, row_action_lists, split_action, split_item

TIMER_ACTIONS = ("startTimer", "cancelTimer")
IGNORE_REASONS = ("ignoredByDefault",)
TRAILING_DIGITS = re.compile(r"\d+$")
MEMORY_ACTION = "memory"
CLOSE_EACH_ACTION = "closeEach"
DEFAULT_EXCEPTION_GUARD = "Default rule exception"
UNQUOTED_STATES_MARKER = "any"
UNQUOTED_STATE_PHRASES = ("any", "any but terminal", "any but terminal and", "any with a control session", "the same")
INPUT_QUALIFIERS = ("page", "lastPage", "accepted", "other", "committed", "flushed", "control", "data")
TIMER_SCOPE_SEPARATOR = "@"


def defined_action_names(tables, role):
    return set(tables["outputs"]) | set(role["procedures"]) | {MEMORY_ACTION, ANY_OUTPUT, CLOSE_EACH_ACTION}


def argument_problems(tables, role, name, argument, location):
    if not argument:
        return []
    if name == "emitTrace" and argument not in tables["traceEvents"]:
        return [f"{location}: unknown trace event {argument}"]
    if name in TIMER_ACTIONS and TRAILING_DIGITS.sub("", argument.split(TIMER_SCOPE_SEPARATOR)[0]) not in tables["timers"]:
        return [f"{location}: unknown timer {argument}"]
    if name == "sendControlMessage" and argument not in tables["messageTypes"]:
        return [f"{location}: unknown message type {argument}"]
    if name == "commitJournal":
        return [f"{location}: unknown journal record {record}" for record in argument.split("+") if record not in role["records"]]
    return []


def action_problems(tables, role, action, location):
    name, argument = split_action(split_item(action)[0])
    if name not in defined_action_names(tables, role):
        return [f"{location}: undefined action {name}"]
    return argument_problems(tables, role, name, argument, location)


def procedure_problems(tables, role, role_name):
    problems = []
    for name, items in role["procedures"].items():
        for item in items:
            problems += action_problems(tables, role, item, f"{role_name} procedure {name}")
    return problems


def row_location(role_name, row, position):
    return f"{role_name} row {position} (source row {row['sourceRow']})"


def row_reference_problems(tables, role, role_name, row, position):
    location = row_location(role_name, row, position)
    states = set(all_states(role))
    inputs = set(role["inputs"]) | {ANY_INPUT}
    problems = [f"{location}: undefined state {state}" for state in row["states"] if state not in states]
    problems += [f"{location}: undefined input {name}" for name in row["inputs"] if name not in inputs]
    allowed_next = set(role["states"]) | set(role["terminalStates"]) | {SAME_STATE, ANY_STATE}
    branches = row.get("branches", [row])
    for branch in branches:
        problems += [f"{location}: undefined next state {state}" for state in next_states(branch) if state not in allowed_next]
    for actions in row_action_lists(row):
        for action in actions:
            problems += action_problems(tables, role, action, location)
    return problems


def terminal_problems(role, role_name):
    problems = []
    terminal = set(role["terminalStates"])
    for position, row in enumerate(role["rows"]):
        entering = [state for state in row["states"] if state in terminal]
        if not entering:
            continue
        leaves = any(state != SAME_STATE for branch in row.get("branches", [row]) for state in next_states(branch)) or any(row_action_lists(row))
        if leaves:
            problems.append(f"{row_location(role_name, row, position)}: a terminal state is left or acts")
    for state in terminal:
        if not any(state in row["states"] and ANY_INPUT in row["inputs"] for row in role["rows"]):
            problems.append(f"{role_name}: terminal state {state} has no row that ignores every input")
    return problems


def pair_problems(role, role_name):
    problems = [f"{role_name}: no row for state {state} and input {name}" for state, name in required_pairs(role) if not matching_rows(role, state, name) and not is_ignored(role, state, name)]
    for entry in role["ignoredPairs"]:
        problems += [f"{role_name}: ignored pair names undefined state {state}" for state in entry["states"] if state not in role["states"]]
        problems += [f"{role_name}: ignored pair names undefined input {name}" for name in entry["inputs"] if name not in role["inputs"]]
        if entry["reason"] not in IGNORE_REASONS:
            problems.append(f"{role_name}: unknown ignore reason {entry['reason']}")
        problems += [f"{role_name}: pair of {state} and {name} is ignored but has a row" for state in entry["states"] for name in entry["inputs"] if matching_rows(role, state, name)]
    return problems


def overlap_problems(role, role_name):
    problems = []
    for state in all_states(role):
        for name in role["inputs"]:
            found = matching_rows(role, state, name)
            if len(found) > 1 and any(not row.get("guard") for row in found):
                numbers = ", ".join(str(row["sourceRow"]) for row in found)
                problems.append(f"{role_name}: state {state} and input {name} match several rows without a guard (source rows {numbers})")
    return problems


def line_columns(line):
    cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
    return [set(re.findall(r"`([^`]+)`", cell)) | ({UNQUOTED_STATES_MARKER} if cell.split("`")[0].strip() in UNQUOTED_STATE_PHRASES else set()) | ({cell} if cell == "none" else set()) for cell in cells[:2]]


def source_line_problems(role, role_name):
    problems = []
    for number, line in enumerate(role["sourceLines"], 1):
        rows = [row for row in role["rows"] if row["sourceRow"] == number]
        written_states, written_inputs = line_columns(line)
        row_states = {state for row in rows for state in row["states"]}
        row_inputs = {part for row in rows for name in row["inputs"] for part in name.split(".") if part not in INPUT_QUALIFIERS}
        if "any" not in written_states:
            expected = {state for state in written_states if state in all_states(role)}
            problems += [f"{role_name} source row {number}: states {sorted(row_states)} differ from the line {sorted(expected)}"] if row_states != expected else []
        problems += [f"{role_name} source row {number}: input part {part} is not in the line" for part in sorted(row_inputs - written_inputs)]
    return problems


def identical_guard_problems(role, role_name):
    problems = []
    for state in all_states(role):
        for name in role["inputs"]:
            guards = [row.get("guard") for row in matching_rows(role, state, name)]
            if len(guards) > 1 and len(set(guards)) < len(guards):
                problems.append(f"{role_name}: state {state} and input {name} match several rows with the same guard")
    return problems


def exception_problems(role, role_name):
    exception = role["defaultExceptions"]
    expanded = {name for message in exception["messages"] for name in ([f"{message}.page", f"{message}.lastPage"] if message == "resumeState" else [message])}
    rows = [row for row in role["rows"] if row.get("guard") == DEFAULT_EXCEPTION_GUARD]
    listed = {name for row in rows for name in row["inputs"] if exception["state"] in row["states"]}
    problems = [f"{role_name}: the default exception rows list {sorted(listed)} instead of {sorted(expanded)}"] if listed != expanded else []
    problems += [f"{role_name}: the default exception message {name} is also ignored" for name in sorted(expanded) if is_ignored(role, exception["state"], name)]
    return problems


def source_problems(role, role_name):
    used = {row["sourceRow"] for row in role["rows"]}
    return [f"{role_name}: source row {number} has no row" for number in range(1, len(role["sourceLines"]) + 1) if number not in used]


def role_problems(tables, role_name):
    role = tables[role_name]
    problems = procedure_problems(tables, role, role_name)
    for position, row in enumerate(role["rows"]):
        problems += row_reference_problems(tables, role, role_name, row, position)
    return problems + terminal_problems(role, role_name) + pair_problems(role, role_name) + overlap_problems(role, role_name) + identical_guard_problems(role, role_name) + source_line_problems(role, role_name) + exception_problems(role, role_name) + source_problems(role, role_name)


def table_problems(tables):
    return role_problems(tables, "sender") + role_problems(tables, "receiver")


def protocol_table_lines(protocol_text, start_marker, end_marker):
    section = protocol_text[protocol_text.index(start_marker):protocol_text.index(end_marker)]
    lines = [line for line in section.split("\n") if line.startswith("| ")]
    header = next(position for position, line in enumerate(lines) if line.startswith("| State | Input"))
    return lines[header + 1:]


def transcription_problems(tables, protocol_text):
    expected = {
        "sender": protocol_table_lines(protocol_text, "#### Sender states and transitions", "#### Receiver states and transitions"),
        "receiver": protocol_table_lines(protocol_text, "#### Receiver states and transitions", "Memory check for the legacy"),
    }
    problems = [f"{name}: the source lines differ from the transition table of PROTOCOL.md 7.14" for name, lines in expected.items() if tables[name]["sourceLines"] != lines]
    return problems + default_exception_problems(tables, protocol_text)


def default_exception_problems(tables, protocol_text):
    paragraph = next(line for line in protocol_text.split("\n") if line.startswith("- Default."))
    problems = []
    for name, state in (("sender", "offering"), ("receiver", "deciding")):
        found = re.search(rf"in {name} `{state}`, ([^;]+);", paragraph)
        written = re.findall(r"`(\w+)`", found.group(1)) if found else []
        if written != tables[name]["defaultExceptions"]["messages"]:
            problems.append(f"{name}: the default exception list of PROTOCOL.md 7.14 differs from the table data")
    return problems
