import threading


class Observations:
    def __init__(self, total_bytes):
        self.total_bytes = total_bytes
        self.events = {"sender": [], "receiver": []}
        self.acknowledged_bytes = 0
        self.finished = False
        self.condition = threading.Condition()

    def record(self, role, event):
        with self.condition:
            self.events[role].append(event)
            if role == "sender" and event["event"] == "chunkAcknowledged":
                self.acknowledged_bytes += event["byteCount"]
            self.condition.notify_all()

    def finish(self):
        with self.condition:
            self.finished = True
            self.condition.notify_all()

    def wait_for(self, predicate, timeout_seconds):
        with self.condition:
            self.condition.wait_for(lambda: self.finished or predicate(self), timeout_seconds)
            return not self.finished and predicate(self)

    def wait_seconds(self, seconds):
        with self.condition:
            self.condition.wait_for(lambda: self.finished, seconds)
            return not self.finished

    def reached_percent(self, percent):
        return self.acknowledged_bytes * 100 >= percent * self.total_bytes

    def has_event(self, role, name):
        return any(event["event"] == name for event in self.events[role])
