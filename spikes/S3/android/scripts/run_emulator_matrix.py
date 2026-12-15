#!/usr/bin/env python3
import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time

APPLICATION_PACKAGE = "com.revik_o.wdt.spike.s3"
RUNNER = APPLICATION_PACKAGE + ".test/androidx.test.runner.AndroidJUnitRunner"
DEVICE_PACKAGE = "com.revik.wdt.spike.s3.device"
HOST_PORT = 4803
DEVICE_PORT = 4804
EMULATOR_HOST_ADDRESS = "10.0.2.2"
CELL_TIMEOUT_SECONDS = 900


def parse_arguments():
    parser = argparse.ArgumentParser(description="S3 emulator matrix against the Rust s3-peer")
    parser.add_argument("mode", choices=["install", "matrix", "micro", "raw"])
    parser.add_argument("--rust-peer", required=True)
    parser.add_argument("--work-directory", required=True)
    parser.add_argument("--results-directory", required=True)
    parser.add_argument("--application-apk")
    parser.add_argument("--test-apk")
    parser.add_argument("--total-mebibytes", type=int, default=64)
    parser.add_argument("--batch-mebibytes", type=int, default=16)
    parser.add_argument("--chunks", default="8")
    parser.add_argument("--streams", default="1,2,4")
    parser.add_argument("--flushes", default="chunk,batch")
    parser.add_argument("--route", choices=["nat", "adb-reverse"], default="nat")
    parser.add_argument("--directions", default="device-to-host,host-to-device")
    parser.add_argument("--skip-interop", action="store_true")
    return parser.parse_args()


class Device:
    def __init__(self):
        self.serial = os.environ["ANDROID_SERIAL"]
        self.adb = os.path.join(os.environ.get("ANDROID_HOME", os.path.expanduser("~/Android/Sdk")), "platform-tools", "adb")
        self.sdk_level = int(self.run(["shell", "getprop", "ro.build.version.sdk"]).strip())

    def command(self, arguments):
        return [self.adb, "-s", self.serial] + arguments

    def run(self, arguments, timeout=CELL_TIMEOUT_SECONDS):
        return subprocess.run(self.command(arguments), capture_output=True, text=True, timeout=timeout, check=False).stdout

    def instrument_arguments(self, test_class, extras):
        command = ["shell", "am", "instrument", "-w"]
        for name, value in extras.items():
            command += ["-e", name, str(value)]
        return command + ["-e", "class", DEVICE_PACKAGE + "." + test_class, RUNNER]

    def instrument(self, test_class, extras):
        return self.run(self.instrument_arguments(test_class, extras))

    def start_instrument(self, test_class, extras):
        return subprocess.Popen(self.command(self.instrument_arguments(test_class, extras)), stdout=subprocess.PIPE, text=True)


def instrument_values(output, key):
    return re.findall("INSTRUMENTATION_STATUS: " + re.escape(key) + "=(.*)", output)


def require_instrument_success(output):
    if "OK (" not in output:
        raise RuntimeError("instrumentation failed: " + output[-2000:])


def host_report(output):
    lines = [line for line in output.splitlines() if line]
    if not lines or lines[-1] != "ok":
        raise RuntimeError("s3-peer did not report ok: " + output)
    return json.loads(lines[-2])


def install(device, arguments):
    for package in (APPLICATION_PACKAGE, APPLICATION_PACKAGE + ".test"):
        device.run(["uninstall", package])
    device.run(["install", "-r", arguments.application_apk])
    device.run(["install", "-r", arguments.test_apk])
    if device.sdk_level >= 37:
        device.run(["shell", "pm", "grant", APPLICATION_PACKAGE, "android.permission.ACCESS_LOCAL_NETWORK"])


def device_sends(device, arguments, cell):
    if arguments.route == "adb-reverse":
        device.run(["reverse", "tcp:%d" % HOST_PORT, "tcp:%d" % HOST_PORT])
        try:
            return device_sends_to(device, arguments, cell, "127.0.0.1")
        finally:
            device.run(["reverse", "--remove", "tcp:%d" % HOST_PORT])
    return device_sends_to(device, arguments, cell, EMULATOR_HOST_ADDRESS)


def device_sends_to(device, arguments, cell, host_address):
    output_file = os.path.join(arguments.work_directory, "received.bin")
    receiver = subprocess.Popen([arguments.rust_peer, "receive", "--listen", "127.0.0.1:%d" % HOST_PORT, "--output", output_file],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        receiver.stderr.readline()
        output = device.instrument("EmulatorSenderTest", {
            "hostAddress": host_address, "hostPort": HOST_PORT, "totalMebibytes": cell["totalMebibytes"],
            "chunkMebibytes": cell["chunkMebibytes"], "streams": cell["streams"], "batch": cell["batch"], "flush": cell["flush"]})
        require_instrument_success(output)
        host_output, host_error = receiver.communicate(timeout=CELL_TIMEOUT_SECONDS)
        if receiver.returncode != 0:
            raise RuntimeError("host receiver failed: " + host_error)
        return json.loads(instrument_values(output, "report")[0]), host_report(host_output)
    finally:
        if receiver.poll() is None:
            receiver.kill()
            receiver.wait()
        if os.path.exists(output_file):
            os.remove(output_file)


def device_receives(device, arguments, cell):
    device.run(["logcat", "-c"])
    instrument = device.start_instrument("EmulatorReceiverTest", {"listenPort": DEVICE_PORT})
    device.run(["forward", "tcp:%d" % HOST_PORT, "tcp:%d" % DEVICE_PORT])
    try:
        deadline = time.time() + 60
        while "listening=%d" % DEVICE_PORT not in device.run(["logcat", "-d", "-s", "S3:I"]):
            if time.time() > deadline or instrument.poll() is not None:
                raise RuntimeError("the device receiver did not start listening")
            time.sleep(0.3)
        sender = subprocess.run(
            [arguments.rust_peer, "send", "--connect", "127.0.0.1:%d" % HOST_PORT, "--total-mebibytes", str(cell["totalMebibytes"]),
             "--chunk-mebibytes", str(cell["chunkMebibytes"]), "--streams", str(cell["streams"]), "--batch", str(cell["batch"]),
             "--flush", cell["flush"]], capture_output=True, text=True, timeout=CELL_TIMEOUT_SECONDS, check=False)
        if sender.returncode != 0:
            raise RuntimeError("host sender failed: " + sender.stderr)
        output, _ = instrument.communicate(timeout=CELL_TIMEOUT_SECONDS)
        require_instrument_success(output)
        return json.loads(instrument_values(output, "report")[0]), host_report(sender.stdout)
    finally:
        device.run(["forward", "--remove", "tcp:%d" % HOST_PORT])
        if instrument.poll() is None:
            instrument.kill()
            instrument.wait()


def matrix(device, arguments):
    cells = []
    for flush in () if arguments.skip_interop else ("chunk", "batch"):
        cells.append({"totalMebibytes": 8, "chunkMebibytes": 1, "streams": 2, "batch": 4, "flush": flush, "purpose": "interop"})
    for chunk in [int(value) for value in arguments.chunks.split(",")]:
        for streams in [int(value) for value in arguments.streams.split(",")]:
            for flush in arguments.flushes.split(","):
                cells.append({"totalMebibytes": arguments.total_mebibytes, "chunkMebibytes": chunk, "streams": streams,
                              "batch": max(1, arguments.batch_mebibytes // chunk), "flush": flush, "purpose": "measurement"})
    results_name = "matrix.jsonl" if arguments.route == "nat" else "matrix-adb-reverse.jsonl"
    results_path = os.path.join(arguments.results_directory, results_name)
    with open(results_path, "w", encoding="utf-8") as results:
        for direction, run_cell in (("device-to-host", device_sends), ("host-to-device", device_receives)):
            if direction not in arguments.directions.split(","):
                continue
            for cell in cells:
                subprocess.run(["sync"], check=False)
                device_json, host_json = run_cell(device, arguments, cell)
                record = dict(cell, direction=direction, route=arguments.route, apiLevel=device.sdk_level, device=device_json, host=host_json)
                results.write(json.dumps(record) + "\n")
                results.flush()
                print(direction, cell["chunkMebibytes"], cell["streams"], cell["flush"], device_json["mebibytesPerSecond"], file=sys.stderr)


def micro(device, arguments):
    outputs = {}
    for test_class in ("DeviceLoopbackTest", "PrimitiveBenchmarkTest"):
        output = device.instrument(test_class, {})
        require_instrument_success(output)
        outputs[test_class] = {"primitives": instrument_values(output, "primitives"), "flush": instrument_values(output, "flush"),
                               "report": instrument_values(output, "report")}
    with open(os.path.join(arguments.results_directory, "micro.json"), "w", encoding="utf-8") as results:
        json.dump(outputs, results, indent=1)
    print(json.dumps(outputs, indent=1))


def raw_sink(total_bytes):
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", HOST_PORT))
    listener.listen(1)
    return listener


def raw_device_to_host(device, arguments):
    total_bytes = arguments.total_mebibytes * 1024 * 1024
    listener = raw_sink(total_bytes)
    try:
        instrument = device.start_instrument("RawTcpTest#sendsRawBytesToHost", {
            "hostAddress": EMULATOR_HOST_ADDRESS, "hostPort": HOST_PORT, "totalMebibytes": arguments.total_mebibytes})
        connection, _ = listener.accept()
        received = 0
        while received < total_bytes:
            data = connection.recv(1 << 20)
            if not data:
                raise RuntimeError("device closed early")
            received += len(data)
        connection.sendall(b"\x01")
        output, _ = instrument.communicate(timeout=CELL_TIMEOUT_SECONDS)
        require_instrument_success(output)
        connection.close()
        return float(instrument_values(output, "report")[0])
    finally:
        listener.close()


def raw_host_to_device(device, arguments):
    total_bytes = arguments.total_mebibytes * 1024 * 1024
    device.run(["logcat", "-c"])
    instrument = device.start_instrument("RawTcpTest#receivesRawBytesFromHost", {
        "listenPort": DEVICE_PORT, "totalMebibytes": arguments.total_mebibytes})
    device.run(["forward", "tcp:%d" % HOST_PORT, "tcp:%d" % DEVICE_PORT])
    try:
        deadline = time.time() + 60
        while "listening=%d" % DEVICE_PORT not in device.run(["logcat", "-d", "-s", "S3:I"]):
            if time.time() > deadline:
                raise RuntimeError("the device did not start listening")
            time.sleep(0.3)
        connection = socket.create_connection(("127.0.0.1", HOST_PORT))
        block = bytes(64 * 1024)
        for _ in range(total_bytes // len(block)):
            connection.sendall(block)
        connection.recv(1)
        connection.close()
        output, _ = instrument.communicate(timeout=CELL_TIMEOUT_SECONDS)
        require_instrument_success(output)
        return float(instrument_values(output, "report")[0])
    finally:
        device.run(["forward", "--remove", "tcp:%d" % HOST_PORT])
        if instrument.poll() is None:
            instrument.kill()
            instrument.wait()


def raw(device, arguments):
    result = {"apiLevel": device.sdk_level, "totalMebibytes": arguments.total_mebibytes,
              "deviceToHostMebibytesPerSecond": raw_device_to_host(device, arguments),
              "hostToDeviceMebibytesPerSecond": raw_host_to_device(device, arguments)}
    with open(os.path.join(arguments.results_directory, "raw-tcp.json"), "w", encoding="utf-8") as results:
        json.dump(result, results)
    print(json.dumps(result))


def main():
    arguments = parse_arguments()
    os.makedirs(arguments.work_directory, exist_ok=True)
    os.makedirs(arguments.results_directory, exist_ok=True)
    device = Device()
    {"install": install, "matrix": matrix, "micro": micro, "raw": raw}[arguments.mode](device, arguments)


if __name__ == "__main__":
    main()
