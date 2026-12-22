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
from lab_actions import SUPPORTED_ACTIONS, ActionError, ActionPerformer
from lab_capabilities import NETEM, NETEM_SEED, required_capabilities
from lab_commands import CommandFailed
from lab_executables import ExecutableMissing
from lab_faults import FaultError, Toxiproxy
from lab_namespaces import LabNetwork, peer_address, root_address
from lab_netem import NetemSettingsError, impair_receiver_path, needs_netem
from lab_observations import Observations
import lab_toolchain
from lab_evidence import RunFindings, build_evidence, start_trace_readers
from lab_processes import ProcessRegistry, drain
from lab_scenarios import ScenarioError
from lab_steps import run_steps
from lab_storage import MEBIBYTE, mount_destination, mount_tmpfs, unmount, write_canaries

PROXY_NAME = "peers"
PROXY_PORT = 7001
RECEIVER_PORT = 4803
OUTPUT_NAME = "received.bin"
LISTEN_TIMEOUT_SECONDS = 30
TOOLING_BYTES = 64 * MEBIBYTE
DEFAULT_OPTIONS = {"disableResume": False, "chunkMebibytes": 1, "streams": 2, "batchChunks": 8, "flush": "batch"}
LOCAL_ENVIRONMENT, CI_ENVIRONMENT = "local", "ci"
ENVIRONMENTS = (LOCAL_ENVIRONMENT, CI_ENVIRONMENT)
LOCAL_ONLY_REASON = "netem scenarios run on the owner's workstation (Q-37)"
HANDLED_ERRORS = (OSError, subprocess.CalledProcessError, FaultError, ScenarioError, CommandFailed, ExecutableMissing, NetemSettingsError, ActionError)


class LabError(Exception):
    pass


def missing_capability_reason(scenario, capabilities):
    for name in required_capabilities(scenario):
        reason = capabilities.unavailable_reason(name) if capabilities else f"capability {name} was not probed"
        if reason:
            return f"requires {name}: {reason}"
    return None


def local_only_reason(scenario, environment):
    if environment == CI_ENVIRONMENT and NETEM in required_capabilities(scenario):
        return LOCAL_ONLY_REASON
    return None


def skip_reason(scenario, pairing, capabilities=None):
    unsupported = {step["action"]["kind"] for step in scenario["steps"]} - SUPPORTED_ACTIONS
    if pairing != "rust-to-rust":
        return f"peer pairing {pairing} is not available yet"
    missing = missing_capability_reason(scenario, capabilities)
    if missing:
        return missing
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
    except Exception as error:
        errors.append(describe_error(error))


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


def pending_invariants(scenario):
    return [pending["invariant"] for pending in scenario.get("pendingProductionEngine", [])]


def describe_error(error):
    return f"{type(error).__name__}: {error}"


def start_peers(cleanup, registry, network, directory, receiver_command, sender_command):
    def log(name):
        return cleanup.enter_context(open(directory / name, "w"))

    receiver = registry.start(network.command_in("receiver", receiver_command), stdout=log("receiver.stdout"), stderr=subprocess.PIPE, text=True)
    drain(receiver.stderr, wait_for_listening(receiver), directory / "receiver.stderr")
    sender = registry.start(network.command_in("sender", sender_command), stdout=log("sender.stdout"), stderr=log("sender.stderr"), text=True)
    return sender, receiver


def start_steps(scenario, observations, performer, step_log, step_errors):
    steps = threading.Thread(
        target=run_steps_reporting, args=(step_errors, scenario["steps"], observations, performer, step_log, scenario["deadlineSeconds"]), daemon=True
    )
    steps.start()
    return steps


def netem_seeding(scenario, capabilities):
    if not needs_netem(scenario["network"]):
        return {}
    reason = capabilities.unavailable_reason(NETEM_SEED) if capabilities else "capabilities were not probed"
    return {"netemSeeded": reason is None, **({"netemSeedReason": f"{reason}; the packet pattern is not reproducible from the seed"} if reason else {})}


def final_report(scenario, pairing, seed, directory, started, step_log, findings, seeding):
    pending = pending_invariants(scenario)
    return lab_reports.scenario_report(
        scenario, pairing, seed, lab_reports.decide_result(findings.invariants, findings.trace_problems, pending, findings.run_problems), findings.invariants,
        traceProblems=findings.trace_problems, runProblems=findings.run_problems, faultEvidence=findings.fault_evidence, stepLog=step_log,
        **seeding, pendingProductionEngine=scenario.get("pendingProductionEngine", []), pendingHeld=lab_reports.held_pending_invariants(findings.invariants, pending),
        timings={"totalSeconds": round(time.monotonic() - started, 1)}, runDirectory=str(directory),
        tracePaths=[str(directory / "sender.trace.jsonl"), str(directory / "receiver.trace.jsonl")],
    )


def execute(scenario, pairing, seed, directory, tools, registry, capabilities=None):
    total_bytes = scenario["dataset"]["sizeBytes"]
    receiver_command, sender_command, options = peer_commands(scenario, seed, directory, tools["peer"])
    observations = Observations(total_bytes)
    step_log, step_errors = [], []
    receive_directory = directory / "receive"
    with ExitStack() as cleanup, LabNetwork(registry) as network:
        destination = mount_destination(scenario.get("storage", {}), total_bytes, receive_directory, directory / "destination.img")
        cleanup.callback(destination.unmount)
        canaries = write_canaries(receive_directory, seed)
        toxiproxy_binary = install_toxiproxy(tools["toxiproxy"], directory, cleanup)
        cleanup.callback(registry.stop_all)
        toxiproxy = Toxiproxy(registry, toxiproxy_binary)
        configure_proxy(toxiproxy, scenario["network"])
        seeding = netem_seeding(scenario, capabilities)
        impair_receiver_path(network, scenario["network"], seed, seeding.get("netemSeeded", True))
        readers = start_trace_readers(directory, observations)
        started = time.monotonic()
        sender, receiver = start_peers(cleanup, registry, network, directory, receiver_command, sender_command)
        steps = start_steps(scenario, observations, ActionPerformer(toxiproxy, PROXY_NAME, destination), step_log, step_errors)
        killed = wait_for_peers(sender, receiver, scenario["deadlineSeconds"], registry)
        observations.finish()
        steps.join()
        for reader in readers.values():
            reader.finish()
        evidence = build_evidence(scenario, options, observations, receive_directory, OUTPUT_NAME, canaries, step_log, step_errors, killed)
        findings = RunFindings(scenario, evidence, observations, readers)
    return final_report(scenario, pairing, seed, directory, started, step_log, findings, seeding)


def run_scenario(scenario, pairing, seed, directory, tools, capabilities=None, environment=LOCAL_ENVIRONMENT):
    registry = ProcessRegistry()
    try:
        local_only = local_only_reason(scenario, environment)
        if local_only:
            return lab_reports.local_only_report(scenario, pairing, seed, local_only)
        reason = skip_reason(scenario, pairing, capabilities)
        if reason:
            return lab_reports.skipped_report(scenario, pairing, seed, reason)
        directory.mkdir(parents=True)
        return execute(scenario, pairing, seed, directory, tools, registry, capabilities)
    except (*HANDLED_ERRORS, LabError) as error:
        return lab_reports.scenario_report(scenario, pairing, seed, lab_reports.ERROR, reason=describe_error(error), runDirectory=str(directory))
    finally:
        registry.stop_all()


def run_scenarios(scenarios, run_directory, tools, seed_override=None, pairing_filter=None, capabilities=None, environment=LOCAL_ENVIRONMENT):
    reports = []
    for scenario in scenarios:
        for pairing in scenario["peerPairings"]:
            if pairing_filter and pairing != pairing_filter:
                continue
            for repetition in range(scenario["repetitions"]):
                seed = (scenario["seed"] if seed_override is None else seed_override) + repetition
                directory = Path(run_directory) / f"{scenario['scenarioIdentifier']}-{pairing}-{repetition}"
                reports.append(run_scenario(scenario, pairing, seed, directory, tools, capabilities, environment))
    return reports
