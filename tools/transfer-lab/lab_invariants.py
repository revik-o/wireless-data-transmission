import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from lab_payload import BLOCK_BYTES, first_difference

TERMINAL_EVENTS = {"transferCompleted": "completed", "transferFailed": "failed", "transferCancelled": "cancelled"}
CRASH_ACTIONS = {"killSender", "killReceiver", "restartSender", "restartReceiver"}
DISRUPTIVE_ACTIONS = CRASH_ACTIONS | {"linkDown", "blackholeStart", "resetConnections", "freezeSender", "freezeReceiver"}
RESUME_EVENTS = {"transferResumed", "reconnectSucceeded"}
RECOVERY_ACTIONS = {"linkUp", "restartSender", "restartReceiver", "thawSender", "thawReceiver"}
STRAY_SUFFIXES = (".wdtpart", ".tmp")
PASSED, FAILED, NOT_APPLICABLE = "passed", "failed", "notApplicable"


@dataclass
class RunEvidence:
    expectations: dict
    total_bytes: int
    chunk_bytes: int
    destination: Path
    output_name: str
    canaries: dict
    sender_events: list
    receiver_events: list
    step_log: list = field(default_factory=list)
    planned_actions: list = field(default_factory=list)
    step_errors: list = field(default_factory=list)
    deadline_exceeded: bool = False
    peers_killed: bool = False


def verdict(problems, passed_detail):
    return {"status": FAILED, "detail": "; ".join(problems)} if problems else {"status": PASSED, "detail": passed_detail}


def terminal_events(events):
    return [event for event in events if event["event"] in TERMINAL_EVENTS]


def terminal_state(events):
    terminals = terminal_events(events)
    return TERMINAL_EVENTS[terminals[-1]["event"]] if terminals else "none"


def difference_in_range(evidence, offset, length):
    return first_difference(evidence.destination / evidence.output_name, offset, length)


def check_i1(evidence):
    if terminal_state(evidence.sender_events) != "completed":
        return {"status": NOT_APPLICABLE, "detail": "the transfer did not complete; the prototype writes in place and has no staging area to judge"}
    path = evidence.destination / evidence.output_name
    if not path.exists() or path.stat().st_size != evidence.total_bytes:
        return verdict(["the output is missing or has the wrong size"], "")
    for offset in range(0, evidence.total_bytes, BLOCK_BYTES):
        length = min(BLOCK_BYTES, evidence.total_bytes - offset)
        difference = difference_in_range(evidence, offset, length)
        if difference is not None:
            return verdict([f"first differing byte at offset {difference}"], "")
    return verdict([], f"{evidence.total_bytes} bytes equal the generated payload")


def check_i2(evidence):
    if not any(step["kind"] in CRASH_ACTIONS for step in evidence.step_log):
        return {"status": NOT_APPLICABLE, "detail": "no crash step ran; the prototype keeps its resume position in memory"}
    acknowledged = {event["chunkIndex"] for event in evidence.sender_events if event["event"] == "chunkAcknowledged"}
    damaged = [
        index
        for index in sorted(acknowledged)
        if difference_in_range(evidence, index * evidence.chunk_bytes, min(evidence.chunk_bytes, evidence.total_bytes - index * evidence.chunk_bytes)) is not None
    ]
    return verdict([f"acknowledged chunks missing or damaged: {damaged[:5]}"] if damaged else [], f"{len(acknowledged)} acknowledged chunks are present and valid")


def time_to_continue_problems(evidence, maximum_seconds):
    recoveries = [step["epochMilliseconds"] for step in evidence.step_log if step["kind"] in RECOVERY_ACTIONS]
    if maximum_seconds is None or not recoveries:
        return []
    later = [event["epochMilliseconds"] for event in evidence.sender_events if event["event"] == "chunkSent" and event["epochMilliseconds"] > recoveries[-1]]
    if not later:
        return ["no data was sent after the recovery"]
    seconds = (min(later) - recoveries[-1]) / 1000
    return [f"continued {seconds:.1f} s after recovery, limit {maximum_seconds} s"] if seconds > maximum_seconds else []


def step_problems(evidence):
    ran = [step["kind"] for step in evidence.step_log]
    missing = list(evidence.planned_actions)
    for kind in ran:
        if kind in missing:
            missing.remove(kind)
    problems = [f"step failed: {error}" for error in evidence.step_errors]
    problems += [f"steps that never ran: {missing}"] if missing else []
    resumed = any(event["event"] in RESUME_EVENTS for event in evidence.sender_events)
    if evidence.expectations["terminalState"] == "completed" and DISRUPTIVE_ACTIONS & set(ran) and not resumed:
        problems.append("a fault ran but the sender trace shows no resume or reconnect")
    return problems


def error_code_problems(sender_events, expected_code):
    if expected_code is None:
        return []
    codes = [event.get("errorCode") for event in terminal_events(sender_events)]
    return [] if expected_code in codes else [f"expected the sender to end with error code {expected_code}, got {codes}"]


def check_i3(evidence):
    expectations = evidence.expectations
    problems = step_problems(evidence)
    if evidence.deadline_exceeded:
        problems.append("no terminal state before the deadline")
    actual = terminal_state(evidence.sender_events)
    if actual != expectations["terminalState"]:
        failure = [event.get("errorCode") for event in terminal_events(evidence.sender_events) if event.get("errorCode")]
        problems.append(f"expected terminal state {expectations['terminalState']}, sender ended {actual} {failure}")
    problems.extend(error_code_problems(evidence.sender_events, expectations.get("terminalErrorCode")))
    sent = sum(event["byteCount"] for event in evidence.sender_events if event["event"] == "chunkSent")
    resent = sent - evidence.total_bytes
    if actual == "completed" and resent < 0:
        problems.append(f"the sender trace shows only {sent} of {evidence.total_bytes} bytes sent")
    maximum_resent = expectations.get("maximumResentBytes")
    if maximum_resent is not None and resent > maximum_resent:
        problems.append(f"re-sent {resent} bytes, limit {maximum_resent}")
    problems.extend(time_to_continue_problems(evidence, expectations.get("maximumSecondsToContinueAfterRecovery")))
    return verdict(problems, f"terminal state {actual}, re-sent {resent} bytes")


def check_i4(evidence):
    strays = [path.name for path in evidence.destination.iterdir() if path.name.endswith(STRAY_SUFFIXES)]
    problems = [f"stray temporary files: {strays}"] if strays else []
    problems.extend(["a peer had to be killed after the deadline"] if evidence.peers_killed else [])
    return {**verdict(problems, "no stray files and no surviving peer; descriptors, sockets and threads are not sampled yet"), "scope": "partial"}


def check_i5(evidence):
    root = evidence.destination.resolve()
    allowed = set(evidence.canaries) | {evidence.output_name}
    problems = []
    for path in evidence.destination.rglob("*"):
        if path.is_symlink() or root not in path.resolve().parents:
            problems.append(f"{path.name} is a link or lies outside the destination")
        elif path.name not in allowed:
            problems.append(f"unexpected file {path.name}")
    for name, digest in evidence.canaries.items():
        path = evidence.destination / name
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            problems.append(f"canary {name} changed")
    return verdict(problems, "canaries unchanged; the destination holds only the output and the canaries, without links")


def required_event_problems(evidence, required_events):
    problems = []
    for required in required_events:
        events = evidence.sender_events if required["role"] == "sender" else evidence.receiver_events
        found = any(event["event"] == required["event"] and event.get("reason") == required.get("reason", event.get("reason")) for event in events)
        if not found:
            reason = f" with reason {required['reason']}" if "reason" in required else ""
            problems.append(f"the {required['role']} trace has no {required['event']} event{reason}")
    return problems


def check_i6(evidence):
    problems = required_event_problems(evidence, evidence.expectations.get("requiredEvents", []))
    states = {}
    for role, events in (("sender", evidence.sender_events), ("receiver", evidence.receiver_events)):
        terminals = terminal_events(events)
        if len(terminals) != 1:
            problems.append(f"{role} has {len(terminals)} terminal events")
        elif events[-1] is not terminals[0]:
            problems.append(f"{role} wrote trace lines after its terminal event")
        states[role] = terminal_state(events)
    if states["sender"] != states["receiver"]:
        problems.append(f"sides disagree: sender {states['sender']}, receiver {states['receiver']}")
    return verdict(problems, f"both sides ended {states['sender']}")


CHECKS = {"I1": check_i1, "I2": check_i2, "I3": check_i3, "I4": check_i4, "I5": check_i5, "I6": check_i6}


def check_invariants(evidence):
    return {name: CHECKS[name](evidence) for name in sorted(CHECKS) if name in evidence.expectations["invariants"]}
