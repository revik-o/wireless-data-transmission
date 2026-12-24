import re

from transition_tables import ANY_OUTPUT, split_action, split_item

TRAILING_DIGITS = re.compile(r"\d+$")
MEMORY_ACTION = "memory"
GROUP = "group"
BATCH_PROCEDURE = "closeBatch"
PAUSE_TRAILS = ("addPause", "transferPause")
BATCH_TIMER = "acknowledgementBatch"
STREAM_SCOPE = "stream"
PROGRESS_TIMER = "streamProgress"
CLOSE_EACH = "closeEach"
GROUPED_PROCEDURES = ("rejectWrittenChunk",)


class ExpansionContext:
    def __init__(self, running, input_stream, closes, emptied_streams=(), paused_before=False):
        self.running = frozenset(running)
        self.input_stream = input_stream
        self.closes = list(closes)
        self.emptied_streams = frozenset(emptied_streams)
        self.paused_before = paused_before


def timer_family(timer_name):
    return TRAILING_DIGITS.sub("", timer_name)


def timer_index(timer_name):
    found = TRAILING_DIGITS.search(timer_name)
    return int(found.group()) if found else None


def output_signature(output):
    kind = output["kind"]
    if kind == "emitTrace":
        return kind, output["event"]
    if kind == "sendControlMessage":
        return kind, output["message"]["type"]
    if kind == "startTimer":
        return kind, timer_family(output["timerName"])
    if kind == "cancelTimer":
        return kind, output["timerName"]
    if kind == "commitJournal":
        return kind, "+".join(record["kind"] for record in output["records"])
    if kind == "closeSession":
        return kind, f"{output['mode']}/{output['reason']}"
    if kind == "openSession":
        return kind, str(output["streamIndex"])
    return kind, ""


def running_names(context, family):
    found = [name for name in context.running if timer_family(name) == family]
    return sorted(found, key=lambda name: timer_index(name) or 0)


def cancelled_names(argument, context, bound):
    family, _, scope = argument.partition("@")
    if scope == STREAM_SCOPE:
        stream = bound if bound is not None else context.input_stream
        name = f"{family}{stream}"
        return [name] if name in context.running else []
    if timer_index(family) is not None:
        return [family] if family in context.running else []
    return running_names(context, family)


def closing_patterns(argument, context):
    patterns = []
    for produced, stream in context.closes:
        if produced != argument:
            continue
        patterns.append(("closeSession", argument, ""))
        patterns += [("cancelTimer", name, "") for name in [f"{PROGRESS_TIMER}{stream}"] if name in context.running]
    return patterns


def combined_quantifier(outer, inner):
    if "*" in (outer, inner):
        return "*"
    return "?" if "?" in (outer, inner) else inner or outer


def procedure_patterns(role, name, quantifier, context, bound, trail):
    inner_trail = (*trail, name)
    if name == BATCH_PROCEDURE and quantifier == "*":
        if context.paused_before and set(PAUSE_TRAILS) & set(trail):
            return []
        patterns = []
        for batch_name in running_names(context, BATCH_TIMER):
            stream = timer_index(batch_name)
            if stream not in context.emptied_streams:
                patterns += [expanded for item in role["procedures"][name] for expanded in expand_item(role, item, "", context, stream, inner_trail)]
        return patterns
    inner_bound = context.input_stream if name == BATCH_PROCEDURE and bound is None else bound
    if name == BATCH_PROCEDURE and inner_bound in context.emptied_streams:
        return []
    grouped = name in GROUPED_PROCEDURES
    patterns = [expanded for item in role["procedures"][name] for expanded in expand_item(role, item, "*" if quantifier == "*" and not grouped else "", context, inner_bound, inner_trail)]
    if quantifier in ("?", "*") and grouped or quantifier == "?":
        return [(GROUP, patterns, quantifier)]
    return patterns


def expand_item(role, item, inherited, context, bound=None, trail=()):
    name_with_argument, quantifier = split_item(item)
    name, argument = split_action(name_with_argument)
    quantifier = combined_quantifier(inherited, quantifier)
    if name == MEMORY_ACTION or name in trail:
        return []
    if name == CLOSE_EACH:
        return closing_patterns(argument, context)
    if name == "cancelTimer":
        return [(name, cancelled, "") for cancelled in cancelled_names(argument, context, bound)]
    if name in role["procedures"]:
        return procedure_patterns(role, name, quantifier, context, bound, trail)
    if quantifier == "+":
        return [(name, argument, ""), (name, argument, "*")]
    return [(name, argument, quantifier)]


def branch_patterns(role, row, branch, context):
    actions = list(row.get("actions", [])) + (list(branch["actions"]) if "branches" in row else [])
    trail = tuple(name for name in row["inputs"] if name in PAUSE_TRAILS)
    return [pattern for action in actions for pattern in expand_item(role, action, "", context, None, trail)]


def signature_matches(pattern, signature):
    name, argument, _ = pattern
    kind, produced = signature
    if name == ANY_OUTPUT:
        return True
    if name != kind:
        return False
    if not argument:
        return True
    if kind == "commitJournal":
        return set(argument.split("+")) <= set(produced.split("+"))
    return argument == produced


def sequence_matches(patterns, signatures):
    if not patterns:
        return not signatures
    head, rest = patterns[0], patterns[1:]
    if head[0] == GROUP:
        repeated = [head] if head[2] == "*" else []
        return sequence_matches([*head[1], *repeated, *rest], signatures) or sequence_matches(rest, signatures)
    quantifier = head[2]
    if quantifier in ("?", "*") and sequence_matches(rest, signatures):
        return True
    if signatures and signature_matches(head, signatures[0]):
        return sequence_matches(patterns if quantifier == "*" else rest, signatures[1:])
    return False
