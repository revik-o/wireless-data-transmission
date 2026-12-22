import os
from pathlib import Path

PASSED, FAILED = "passed", "failed"


def verdict(requirement, problem):
    return {"kind": requirement["kind"], "status": FAILED if problem else PASSED, "detail": problem or "holds"}


def trace_event_problem(requirement, events_by_role):
    events = events_by_role[requirement["role"]]
    found = any(event["event"] == requirement["event"] and ("reason" not in requirement or event.get("reason") == requirement["reason"]) for event in events)
    reason = f" with reason {requirement['reason']}" if "reason" in requirement else ""
    return None if found else f"the {requirement['role']} trace has no {requirement['event']} event{reason}"


def destination_full_problem(requirement, destination):
    status = os.statvfs(destination)
    free_bytes = status.f_bavail * status.f_frsize
    maximum = requirement["maximumFreeBytes"]
    return None if free_bytes <= maximum else f"the destination still has {free_bytes} free bytes, more than {maximum}"


def output_size_problem(requirement, output_path):
    path = Path(output_path)
    if not path.exists():
        return "the output file does not exist"
    size = path.stat().st_size
    low, high = requirement["minimumBytes"], requirement["maximumBytes"]
    return None if low <= size <= high else f"the output has {size} bytes, outside {low} to {high}"


def check_fault_evidence(requirements, destination, output_name, events_by_role):
    verdicts = []
    for requirement in requirements:
        kind = requirement["kind"]
        if kind == "traceEvent":
            problem = trace_event_problem(requirement, events_by_role)
        elif kind == "destinationFull":
            problem = destination_full_problem(requirement, destination)
        else:
            problem = output_size_problem(requirement, Path(destination) / output_name)
        verdicts.append(verdict(requirement, problem))
    return verdicts


def failed_evidence(verdicts):
    return [f"fault evidence {item['kind']}: {item['detail']}" for item in verdicts if item["status"] == FAILED]
