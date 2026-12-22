import random
import select
import shutil
import subprocess
import threading
import time
import uuid
from contextlib import ExitStack
from pathlib import Path

import lab_reports
from lab_faults import FaultError, Toxiproxy
from lab_invariants import RunEvidence, check_invariants
from lab_namespaces import LabNetwork, peer_address, root_address
from lab_observations import Observations
import lab_toolchain
from lab_processes import ProcessRegistry, TraceReader, drain
from lab_scenarios import ScenarioError, load_schema
from lab_schema import validate
from lab_steps import SUPPORTED_ACTIONS, run_steps
from lab_storage import mount_tmpfs, unmount, write_canaries

PROXY_NAME = "peers"
PROXY_PORT = 7001
RECEIVER_PORT = 4803
MEBIBYTE = 1024 * 1024
OUTPUT_NAME = "received.bin"
LISTEN_TIMEOUT_SECONDS = 30
TOOLING_BYTES = 64 * MEBIBYTE
DEFAULT_OPTIONS = {"disableResume": False, "chunkMebibytes": 1, "streams": 2, "batchChunks": 8, "flush": "batch"}
HANDLED_ERRORS = (OSError, subprocess.CalledProcessError, FaultError, ScenarioError)


class LabError(Exception):
    pass


def skip_reason(scenario, pairing):
    unsupported = {step["action"]["kind"] for step in scenario["steps"]} - SUPPORTED_ACTIONS
    if pairing != "rust-to-rust":
        return f"peer pairing {pairing} is not available yet"
    if scenario["requires"]:
        return f"requires {', '.join(scenario['requires'])}"
    if scenario["dataset"]["kind"] != "generatedPayload":
        return f"dataset {scenario['dataset']['kind']} is not supported by the prototype"
    return f"actions not implemented: {sorted(unsupported)}" if unsupported else None


def transfer_identifier(seed):
    return str(uuid.UUID(int=random.Random(seed).getrandbits(128), version=4))


def peer_commands(scenario, seed, directory, peer_binary):
    options = {**DEFAULT_OPTIONS, **scenario.get("peerOptions", {})}
    identifier = ["--transfer-identifier", transfer_identifier(seed)]
    receiver = [str(peer_binary), "receive", "--listen", f"{peer_address('receiver')}:{RECEIVER_PORT}", "--output", str(directory / "receive" / OUTPUT_NAME),
                "--trace", str(directory / "receiver.fifo"), *identifier]
    sender = [str(peer_binary), "send", "--connect", f"{root_address('sender')}:{PROXY_PORT}", "--total-mebibytes", str(scenario["dataset"]["sizeBytes"] // MEBIBYTE),
              "--chunk-mebibytes", str(options["chunkMebibytes"]), "--streams", str(options["streams"]), "--batch", str(options["batchChunks"]),
              "--flush", options["flush"], "--trace", str(directory / "sender.fifo"), *identifier]
    return receiver, sender + (["--disable-resume"] if options["disableResume"] else []), options


def configure_proxy(toxiproxy, network_settings):
    toxiproxy.add_proxy(PROXY_NAME, f"{root_address('sender')}:{PROXY_PORT}", f"{peer_address('receiver')}:{RECEIVER_PORT}")
    if "latencyMilliseconds" in network_settings:
        for stream in ("upstream", "downstream"):
            toxiproxy.add_toxic(PROXY_NAME, "latency", stream, {"latency": network_settings["latencyMilliseconds"]})
    if "bandwidthMegabitsPerSecond" in network_settings:
        toxiproxy.add_toxic(PROXY_NAME, "bandwidth", "upstream", {"rate": network_settings["bandwidthMegabitsPerSecond"] * 125})


def wait_for_listening(receiver):
    ready, _, _ = select.select([receiver.stderr], [], [], LISTEN_TIMEOUT_SECONDS)
    line = receiver.stderr.readline() if ready else ""
    if not line.startswith("listening"):
        raise LabError(f"the receiver did not report listening within {LISTEN_TIMEOUT_SECONDS} s: {line.strip()}")
    return line


def install_toxiproxy(source, directory, cleanup):
    tooling = directory / "tooling"
    mount_tmpfs(tooling, TOOLING_BYTES)
    cleanup.callback(unmount, tooling)
    installed = tooling / "toxiproxy-server"
    shutil.copy(source, installed)
    installed.chmod(0o755)
    if lab_toolchain.sha256_of(installed) != lab_toolchain.expected_sha256():
        raise LabError("the Toxiproxy copy does not match the pinned checksum")
    return installed


def run_steps_reporting(errors, *arguments):
    try:
        run_steps(*arguments)
    except (*HANDLED_ERRORS, LabError) as error:
        errors.append(f"{type(error).__name__}: {error}")


def wait_for_peers(sender, receiver, deadline_seconds, registry):
    started = time.monotonic()
    killed = False
    for process in (sender, receiver):
        try:
            process.wait(max(0.1, deadline_seconds - (time.monotonic() - started)))
        except subprocess.TimeoutExpired:
            killed = True
    if killed:
        for process in (sender, receiver):
            registry.kill(process)
    return killed


def trace_problems(observations, readers):
    schema = load_schema("trace.schema.json")
    problems = [f"{role} line is not JSON: {line.strip()}" for role, reader in readers.items() for line in reader.malformed_lines]
    for role, events in observations.events.items():
        problems += [f"{role} event {index}: {problem}" for index, event in enumerate(events) for problem in validate(event, schema)]
    return problems


def execute(scenario, pairing, seed, directory, tools, registry):
    total_bytes = scenario["dataset"]["sizeBytes"]
    receiver_command, sender_command, options = peer_commands(scenario, seed, directory, tools["peer"])
    observations = Observations(total_bytes)
    step_log = []
    receive_directory = directory / "receive"
    with ExitStack() as cleanup, LabNetwork(registry) as network:
        mount_tmpfs(receive_directory, total_bytes + 64 * MEBIBYTE)
        cleanup.callback(unmount, receive_directory)
        cleanup.callback(registry.stop_all)
        canaries = write_canaries(receive_directory, seed)
        toxiproxy = Toxiproxy(registry, install_toxiproxy(tools["toxiproxy"], directory, cleanup))
        configure_proxy(toxiproxy, scenario["network"])
        readers = {
            role: TraceReader(directory / f"{role}.fifo", directory / f"{role}.trace.jsonl", lambda event, role=role: observations.record(role, event))
            for role in ("sender", "receiver")
        }
        def log(name):
            return cleanup.enter_context(open(directory / name, "w"))

        receiver = registry.start(network.command_in("receiver", receiver_command), stdout=log("receiver.stdout"), stderr=subprocess.PIPE, text=True)
        drain(receiver.stderr, wait_for_listening(receiver), directory / "receiver.stderr")
        started = time.monotonic()
        sender = registry.start(network.command_in("sender", sender_command), stdout=log("sender.stdout"), stderr=log("sender.stderr"), text=True)
        deadline = scenario["deadlineSeconds"]
        step_errors = []
        steps = threading.Thread(
            target=run_steps_reporting, args=(step_errors, scenario["steps"], observations, toxiproxy, PROXY_NAME, step_log, deadline), daemon=True
        )
        steps.start()
        killed = wait_for_peers(sender, receiver, deadline, registry)
        observations.finish()
        steps.join()
        for reader in readers.values():
            reader.finish()
        evidence = RunEvidence(
            expectations=scenario["expectations"], total_bytes=total_bytes, chunk_bytes=options["chunkMebibytes"] * MEBIBYTE,
            destination=receive_directory, output_name=OUTPUT_NAME, canaries=canaries, sender_events=observations.events["sender"],
            receiver_events=observations.events["receiver"], step_log=step_log, planned_actions=[step["action"]["kind"] for step in scenario["steps"]],
            step_errors=step_errors, deadline_exceeded=killed, peers_killed=killed,
        )
        invariants = check_invariants(evidence)
        problems = trace_problems(observations, readers)
    return lab_reports.scenario_report(
        scenario, pairing, seed, lab_reports.decide_result(invariants, problems), invariants, traceProblems=problems, stepLog=step_log,
        timings={"totalSeconds": round(time.monotonic() - started, 1)}, runDirectory=str(directory),
        tracePaths=[str(directory / "sender.trace.jsonl"), str(directory / "receiver.trace.jsonl")],
    )


def run_scenario(scenario, pairing, seed, directory, tools):
    reason = skip_reason(scenario, pairing)
    if reason:
        return lab_reports.skipped_report(scenario, pairing, seed, reason)
    directory.mkdir(parents=True)
    registry = ProcessRegistry()
    try:
        return execute(scenario, pairing, seed, directory, tools, registry)
    except (*HANDLED_ERRORS, LabError) as error:
        return lab_reports.scenario_report(scenario, pairing, seed, lab_reports.ERROR, reason=f"{type(error).__name__}: {error}", runDirectory=str(directory))
    finally:
        registry.stop_all()


def run_scenarios(scenarios, run_directory, tools, seed_override=None, pairing_filter=None):
    reports = []
    for scenario in scenarios:
        for pairing in scenario["peerPairings"]:
            if pairing_filter and pairing != pairing_filter:
                continue
            for repetition in range(scenario["repetitions"]):
                seed = (scenario["seed"] if seed_override is None else seed_override) + repetition
                directory = Path(run_directory) / f"{scenario['scenarioIdentifier']}-{pairing}-{repetition}"
                reports.append(run_scenario(scenario, pairing, seed, directory, tools))
    return reports
