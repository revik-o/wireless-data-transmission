import http.client
import json
import socket
import subprocess

from condition_waiting import wait_until

API_ADDRESS = "127.0.0.1"
API_PORT = 8474
READY_TIMEOUT_SECONDS = 10
READY_POLL_SECONDS = 0.05


class FaultError(Exception):
    pass


class Toxiproxy:
    def __init__(self, registry, binary):
        self.process = registry.start(
            [str(binary), "-host", API_ADDRESS, "-port", str(API_PORT)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.wait_until_ready()

    def wait_until_ready(self):
        if not wait_until(self._accepts_connections, READY_TIMEOUT_SECONDS, READY_POLL_SECONDS):
            raise FaultError("toxiproxy did not open its API port")

    def _accepts_connections(self):
        try:
            socket.create_connection((API_ADDRESS, API_PORT), READY_POLL_SECONDS).close()
            return True
        except OSError:
            return False

    def request(self, path, body):
        connection = http.client.HTTPConnection(API_ADDRESS, API_PORT, timeout=10)
        connection.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
        response = connection.getresponse()
        text = response.read().decode()
        connection.close()
        if response.status >= 300:
            raise FaultError(f"toxiproxy {path} answered {response.status}: {text}")

    def add_proxy(self, name, listen, upstream):
        self.request("/proxies", {"name": name, "listen": listen, "upstream": upstream, "enabled": True})

    def set_enabled(self, name, enabled):
        self.request(f"/proxies/{name}", {"enabled": enabled})

    def add_toxic(self, name, toxic_type, stream, attributes):
        self.request(f"/proxies/{name}/toxics", {"type": toxic_type, "stream": stream, "attributes": attributes})
