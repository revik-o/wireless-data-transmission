import json
import os
import signal
import subprocess
import threading

STOP_GRACE_SECONDS = 5


class ProcessRegistry:
    def __init__(self):
        self.started = []

    def start(self, command, **options):
        process = subprocess.Popen(command, **options)
        self.started.append(process)
        return process

    def kill(self, process):
        if process.poll() is None:
            process.kill()
        process.wait()

    def stop(self, process):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(STOP_GRACE_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
        process.wait()
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream:
                stream.close()

    def stop_all(self):
        while self.started:
            self.stop(self.started.pop())


class TraceReader:
    def __init__(self, fifo_path, copy_path, on_event):
        self.fifo_path = fifo_path
        self.copy_path = copy_path
        self.on_event = on_event
        self.malformed_lines = []
        os.mkfifo(fifo_path)
        self.thread = threading.Thread(target=self.read_until_end, daemon=True)
        self.thread.start()

    def read_until_end(self):
        with open(self.fifo_path) as source, open(self.copy_path, "w") as copy:
            for line in source:
                copy.write(line)
                copy.flush()
                try:
                    self.on_event(json.loads(line))
                except ValueError:
                    self.malformed_lines.append(line)

    def finish(self):
        try:
            os.close(os.open(self.fifo_path, os.O_WRONLY | os.O_NONBLOCK))
        except OSError:
            pass
        self.thread.join()
        os.unlink(self.fifo_path)


def raise_on_termination():
    def terminate(signal_number, frame):
        raise SystemExit(128 + signal_number)

    for signal_number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(signal_number, terminate)


def drain(stream, first_line, path):
    def copy():
        with open(path, "w") as destination:
            destination.write(first_line)
            for line in stream:
                destination.write(line)

    thread = threading.Thread(target=copy, daemon=True)
    thread.start()
    return thread
