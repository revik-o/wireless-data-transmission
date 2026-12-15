#!/usr/bin/env python3
import argparse
import json
import signal
import socket
import struct
import sys
import threading
import time

GROUP_ADDRESS = "239.255.47.1"
BEACON_PREFIX = b"WDT-S2 "
QUERY_PAYLOAD = b"WDT-S2 ?"
MAXIMUM_DATAGRAM_BYTES = 1024


def parse_arguments():
    parser = argparse.ArgumentParser(description="WDT spike S2 host beacon peer")
    parser.add_argument("--listen-port", type=int, default=47001)
    parser.add_argument("--fingerprint", default="00112233445566cc")
    parser.add_argument("--device-name", default="host-peer")
    parser.add_argument("--tcp-port", type=int, default=47200)
    parser.add_argument("--interface-address", default="0.0.0.0")
    parser.add_argument("--push-unicast-port", type=int, default=0)
    parser.add_argument("--push-interval-seconds", type=float, default=0.5)
    parser.add_argument("--log-file", required=True)
    return parser.parse_args()


def build_beacon(arguments):
    body = json.dumps(
        {"deviceName": arguments.device_name, "fingerprint": arguments.fingerprint, "port": arguments.tcp_port},
        separators=(",", ":"),
    )
    return BEACON_PREFIX + body.encode("utf-8")


def open_listener(arguments):
    listener = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", arguments.listen_port))
    membership = struct.pack("4s4s", socket.inet_aton(GROUP_ADDRESS), socket.inet_aton(arguments.interface_address))
    listener.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
    listener.settimeout(0.2)
    return listener


def open_sender(arguments):
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sender.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    sender.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(arguments.interface_address))
    return sender


def classify(payload):
    if payload == QUERY_PAYLOAD:
        return "query", None
    if payload.startswith(BEACON_PREFIX):
        try:
            return "beacon", json.loads(payload[len(BEACON_PREFIX):].decode("utf-8"))
        except ValueError:
            return "malformed", None
    return "unknown", None


def write_log(log_lock, log_handle, record):
    with log_lock:
        log_handle.write(json.dumps(record) + "\n")
        log_handle.flush()


def push_loop(arguments, sender, beacon, stop_event, log_lock, log_handle):
    while not stop_event.is_set():
        sender.sendto(beacon, (GROUP_ADDRESS, arguments.listen_port))
        if arguments.push_unicast_port:
            sender.sendto(beacon, ("127.0.0.1", arguments.push_unicast_port))
        stop_event.wait(arguments.push_interval_seconds)


def serve(arguments):
    stop_event = threading.Event()
    signal.signal(signal.SIGTERM, lambda signal_number, frame: stop_event.set())
    signal.signal(signal.SIGINT, lambda signal_number, frame: stop_event.set())
    beacon = build_beacon(arguments)
    listener = open_listener(arguments)
    sender = open_sender(arguments)
    log_lock = threading.Lock()
    with open(arguments.log_file, "a", encoding="utf-8") as log_handle:
        write_log(log_lock, log_handle, {"event": "started", "listenPort": arguments.listen_port, "time": time.time()})
        pusher = threading.Thread(target=push_loop, args=(arguments, sender, beacon, stop_event, log_lock, log_handle))
        pusher.start()
        while not stop_event.is_set():
            try:
                payload, source = listener.recvfrom(MAXIMUM_DATAGRAM_BYTES)
            except socket.timeout:
                continue
            kind, body = classify(payload)
            if kind == "beacon" and body.get("fingerprint") == arguments.fingerprint:
                continue
            write_log(log_lock, log_handle, {"event": "received", "kind": kind, "source": list(source), "body": body, "time": time.time()})
            if kind == "query":
                listener.sendto(beacon, source)
                write_log(log_lock, log_handle, {"event": "answered", "destination": list(source), "time": time.time()})
        pusher.join()
        write_log(log_lock, log_handle, {"event": "stopped", "time": time.time()})
    listener.close()
    sender.close()


if __name__ == "__main__":
    serve(parse_arguments())
    sys.exit(0)
