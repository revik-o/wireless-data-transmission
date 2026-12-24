import re

from reliability_fields import input_field_problems, output_field_problems
from transition_patterns import ExpansionContext, branch_patterns, output_signature, sequence_matches, timer_index
from transition_tables import ANY_STATE, SAME_STATE, ignored_reason, matching_rows, next_states, row_branches

ENDING_STATE = "ending"
RETRY_TIMER = "outcomeRetry"
USER_PAUSE_REASON = "userRequested"
TRAILING_DIGITS = re.compile(r"\d+$")
MESSAGE_QUALIFIERS = {
    "transferDecision": lambda message: "accepted" if message["decision"] == "accepted" else "other",
    "resumeState": lambda message: "lastPage" if message["resumeStateComplete"] else "page",
}
DEFAULT_CHECKS = {"pauseRate": "within", "commitPause": "new", "commit": "other"}
RESULT_QUALIFIERS = {"journalCommitted": ("committed", "committed"), "filesFlushed": ("flushed", "flushed")}


class WalkViolation(Exception):
    pass


def session_qualifier(stream_index):
    return "control" if stream_index == 0 else "data"


def table_input_name(step_input, sessions):
    kind = step_input["kind"]
    if kind == "controlMessageReceived":
        message = step_input["message"]
        qualifier = MESSAGE_QUALIFIERS.get(message["type"])
        return f"{message['type']}.{qualifier(message)}" if qualifier else message["type"]
    if kind == "userCommand":
        return f"userCommand.{step_input['command']}"
    if kind == "timerFired":
        return f"timerFired.{TRAILING_DIGITS.sub('', step_input['timerName'])}"
    if kind in ("sessionOpened", "connectFailed"):
        return f"{kind}.{session_qualifier(step_input['streamIndex'])}"
    if kind == "sessionClosed":
        return f"sessionClosed.{session_qualifier(sessions[step_input['sessionIdentifier']])}"
    if kind in RESULT_QUALIFIERS:
        committed_result, label = RESULT_QUALIFIERS[kind]
        return f"{kind}.{label if step_input['result'] == committed_result else 'other'}"
    return kind


def is_without_effect_on_the_own_pause(step_input, own_pause_reasons):
    command = step_input.get("command")
    in_force = USER_PAUSE_REASON in own_pause_reasons
    return command == "pause" and in_force or command == "continue" and not in_force


def is_ignored_by_the_state(role, state, step_input, sessions, end_commits, running, own_pause_reasons):
    if state in role["terminalStates"]:
        return True
    if state == ENDING_STATE and step_input.get("command") == "cancel":
        return RETRY_TIMER not in running
    if state == ENDING_STATE and step_input["kind"] in RESULT_QUALIFIERS:
        return step_input.get("commitIdentifier") not in end_commits
    if own_pause_reasons is not None and step_input["kind"] == "userCommand" and is_without_effect_on_the_own_pause(step_input, own_pause_reasons):
        return True
    return ignored_reason(role, state, table_input_name(step_input, sessions)) == "ignoredByDefault"


def candidates(role, state, name):
    return [(row, branch) for row in matching_rows(role, state, name) for branch in row_branches(row)]


def candidate_text(row, branch):
    return f"{row.get('guard') or ''} / {branch.get('guard') or ''}"


def select_candidates(found, via):
    if via is None:
        return found
    return [pair for pair in found if via in candidate_text(*pair)]


def allowed_next(branch, state, role):
    states = set()
    for name in next_states(branch):
        if name == SAME_STATE:
            states.add(state)
        elif name == ANY_STATE:
            states |= set(role["states"]) | set(role["terminalStates"])
        else:
            states.add(name)
    return states


def input_stream(step_input, sessions):
    kind = step_input["kind"]
    if kind == "timerFired":
        return timer_index(step_input["timerName"])
    if kind in ("sessionOpened", "connectFailed"):
        return step_input["streamIndex"]
    return sessions.get(step_input.get("sessionIdentifier"))


def check_value(pair, key):
    return {**pair[0].get("checks", {}), **pair[1].get("checks", {})}.get(key)


def select_by_checks(found, required):
    selected = found
    for key, value in required.items():
        if any(check_value(pair, key) is not None for pair in selected):
            selected = [pair for pair in selected if check_value(pair, key) == value or (check_value(pair, key) is None and value == DEFAULT_CHECKS.get(key))]
    return selected


def are_one_reading_of_one_row(role, fitting, context):
    readings = [(row, branch_patterns(role, row, branch, context)) for row, branch in fitting]
    return bool(readings) and all(row is readings[0][0] and patterns == readings[0][1] for row, patterns in readings)


def walk_step(role_name, role, state, step_input, outputs, expected_state, via, sessions, record_rows, running, required=None, stale=False, ignored=False, emptied_streams=(), paused_before=False):
    problems = input_field_problems(role_name, step_input)
    for output in outputs:
        problems += output_field_problems(output)
    if problems:
        raise WalkViolation("; ".join(problems))
    if step_input["kind"] == "sessionOpened":
        sessions[step_input["sessionIdentifier"]] = step_input["streamIndex"]
    if step_input["kind"] == "started" and "sessionIdentifier" in step_input:
        sessions[step_input["sessionIdentifier"]] = 0
    name = table_input_name(step_input, sessions)
    if (stale or ignored) and not outputs and expected_state == state:
        return state
    if stale:
        raise WalkViolation(f"an input of the closed session {step_input['sessionIdentifier']} must be ignored without output")
    if ignored:
        raise WalkViolation(f"state {state} ignores the input {name}, which gives no output and keeps the state")
    started = [output["timerName"] for output in outputs if output["kind"] == "startTimer"]
    closes = [(f"{output['mode']}/{output['reason']}", sessions[output["sessionIdentifier"]]) for output in outputs if output["kind"] == "closeSession" and sessions.get(output["sessionIdentifier"], 0) > 0]
    context = ExpansionContext({*running, *started}, input_stream(step_input, sessions), closes, emptied_streams, paused_before)
    chosen = select_candidates(candidates(role, state, name), via)
    if required:
        filtered = select_by_checks(chosen, required)
        if not filtered and chosen and not outputs and expected_state == state and set(required) <= set(DEFAULT_CHECKS):
            return state
        chosen = filtered
    signatures = [output_signature(output) for output in outputs]
    fitting = [pair for pair in chosen if expected_state in allowed_next(pair[1], state, role) and sequence_matches(branch_patterns(role, *pair, context), signatures)]
    if not are_one_reading_of_one_row(role, fitting, context):
        raise WalkViolation(f"state {state}, input {name}, via {via}: {len(fitting)} table branches fit the outputs {signatures} and the next state {expected_state} (of {len(chosen)} candidates)")
    record_rows.add(fitting[0][0]["sourceRow"])
    return expected_state
