from lab_fault_evidence import check_fault_evidence, failed_evidence
from lab_invariants import RunEvidence, check_invariants, step_problems
from lab_processes import TraceReader
from lab_scenarios import load_schema
from lab_storage import MEBIBYTE
from lab_schema import validate

ROLES = ("sender", "receiver")


def start_trace_readers(directory, observations):
    return {
        role: TraceReader(directory / f"{role}.fifo", directory / f"{role}.trace.jsonl", lambda event, role=role: observations.record(role, event))
        for role in ROLES
    }


def trace_problems(observations, readers):
    schema = load_schema("trace.schema.json")
    problems = [f"{role} line is not JSON: {line.strip()}" for role, reader in readers.items() for line in reader.malformed_lines]
    for role, events in observations.events.items():
        problems += [f"{role} event {index}: {problem}" for index, event in enumerate(events) for problem in validate(event, schema)]
    return problems


def build_evidence(scenario, options, observations, destination_directory, output_name, canaries, step_log, step_errors, peers_killed):
    return RunEvidence(
        expectations=scenario["expectations"], total_bytes=scenario["dataset"]["sizeBytes"], chunk_bytes=options["chunkMebibytes"] * MEBIBYTE,
        destination=destination_directory, output_name=output_name, canaries=canaries, sender_events=observations.events["sender"],
        receiver_events=observations.events["receiver"], step_log=step_log, planned_actions=[step["action"]["kind"] for step in scenario["steps"]],
        step_errors=step_errors, deadline_exceeded=peers_killed, peers_killed=peers_killed,
    )


class RunFindings:
    def __init__(self, scenario, evidence, observations, readers):
        self.invariants = check_invariants(evidence)
        self.trace_problems = trace_problems(observations, readers)
        self.fault_evidence = check_fault_evidence(scenario.get("faultEvidence", []), evidence.destination, evidence.output_name, observations.events)
        self.run_problems = step_problems(evidence) + failed_evidence(self.fault_evidence)
