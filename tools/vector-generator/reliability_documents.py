from control_message_classifier import VALID, classify_control_message, classify_trace_line
from json_text import compact_text
from message_bases import EPOCH_MILLISECONDS
from reliability_control_sessions import ControlSessions
from reliability_durability import DurabilityLog
from reliability_timers import RunningTimers
from transition_walker import WalkViolation, is_ignored_by_the_state, walk_step
from walk_ledger import LedgerViolation, WalkLedger
from vector_mismatch import require_same

TRACE_IMPLEMENTATION = "kotlin"


def embedded_messages(value):
    if isinstance(value, dict):
        if value.get("type") and "kind" not in value:
            yield value
        for member in value.values():
            yield from embedded_messages(member)
    elif isinstance(value, list):
        for element in value:
            yield from embedded_messages(element)


def message_problems(library, step_part, label):
    messages = [member for key in ("message", "offer", "decision") for member in embedded_messages(step_part.get(key))]
    return [f"{label}: {message.get('type')} is not valid" for message in messages if classify_control_message(library, compact_text(message).encode("utf-8")) != VALID]


def trace_problems(library, output):
    if output["kind"] != "emitTrace":
        return []
    line = {"monotonicMilliseconds": 1, "epochMilliseconds": EPOCH_MILLISECONDS, "implementation": TRACE_IMPLEMENTATION, **{name: value for name, value in output.items() if name != "kind"}}
    result = classify_trace_line(library, compact_text(line))
    return [] if result == VALID else [f"trace {output['event']} is {result}"]


def commits_that_end_the_transfer(outputs):
    commits = [output for output in outputs if output["kind"] == "commitJournal"]
    return {commit["commitIdentifier"] for commit in commits if any(record["kind"] == "transferEnded" for record in commit["records"])}


def walk_sequence(library, tables, builder):
    role = tables[builder.role_name]
    state, sessions, rows, steps, timers, durability = role["initialState"], {}, set(), [], RunningTimers(), DurabilityLog()
    ledger = WalkLedger(builder.role_name, builder.configuration)
    control_sessions = ControlSessions(builder.role_name)
    end_commits = set()
    for position, step in enumerate(builder.steps):
        label = f"{builder.identifier} step {position}"
        problems = message_problems(library, step["input"], label)
        for output in step["expectedOutputs"]:
            problems += message_problems(library, output, label) + [f"{label}: {text}" for text in trace_problems(library, output)]
        if problems:
            raise WalkViolation("; ".join(problems))
        try:
            timers.apply_input(step["input"])
            control_sessions.apply_input(step["input"])
            ledger.check_input(step["input"])
            stale = ledger.is_stale(step["input"])
            ignored = stale or is_ignored_by_the_state(role, state, step["input"], sessions, end_commits, timers.running, ledger.own_pause_reasons())
            required = {} if ignored else ledger.required(step["input"], state)
            state_before = state
            state = walk_step(builder.role_name, role, state, step["input"], step["expectedOutputs"], step["state"], step["via"], sessions, rows, timers.running, required, stale, ignored, ledger.emptied_streams(step["expectedOutputs"]), ledger.is_paused())
            end_commits |= commits_that_end_the_transfer(step["expectedOutputs"])
            timers.apply_outputs(step["input"], step["expectedOutputs"], state)
            durability.check_step(step["input"], step["expectedOutputs"])
            control_sessions.check_step(step["expectedOutputs"], state, timers.running)
            if ignored and not stale:
                ledger.observe_ignored(step["input"], state_before, sessions)
            if not ignored:
                ledger.observe_input(step["input"], state_before, sessions)
                if step["input"]["kind"] == "timerFired":
                    ledger.observe_timer(step["input"], required)
                ledger.observe_outputs(step["input"], step["expectedOutputs"], required)
                ledger.end_step(step["input"], step["expectedOutputs"], state, timers.running)
        except (WalkViolation, LedgerViolation) as violation:
            raise WalkViolation(f"{label}: {violation}") from violation
        steps.append({"input": step["input"], "expectedOutputs": step["expectedOutputs"]})
    try:
        ledger.finish()
    except LedgerViolation as violation:
        raise WalkViolation(f"{builder.identifier}: {violation}") from violation
    return steps, {f"{builder.role_name}:{number}" for number in rows}


def reliability_documents(library, tables, builders):
    documents, covered = {}, set()
    for builder in builders:
        steps, rows = walk_sequence(library, tables, builder)
        covered |= rows
        require_same(f"reliability identifier {builder.identifier}", False, f"reliability/{builder.identifier}.json" in documents)
        documents[f"reliability/{builder.identifier}.json"] = {
            "vectorSet": "reliability", "name": builder.title, "role": builder.role_name, "configuration": builder.configuration,
            "tableRows": sorted(rows, key=lambda text: (text.split(":")[0], int(text.split(":")[1]))), "steps": steps,
        }
    return documents, covered
