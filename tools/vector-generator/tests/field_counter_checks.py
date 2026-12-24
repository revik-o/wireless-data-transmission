from tests.field_state import FieldCheck

BACKOFF_FIRST_BASE = 1000
BACKOFF_LAST_BASE = 30000
NO_JITTER_PERMILLE = 200
FIXED_DELAYS = {"sessionStable": 60000, "entryBatch": 250, "growthWindow": 4000, "freeSpaceCheck": 10000, "outcomeRetry": 10000, "retentionPersist": 60000}
INDEXED_DELAYS = {"acknowledgementBatch": 250, "streamProgress": 30000}
READ_RETRY_DELAYS = (1000, 3000, 6000)
UPTIME_TIMERS = ("retention", "retentionPersist")
BACKOFF_RESETTING_INPUTS = ("peerSeen", "networkChanged", "userCommand")


def backoff_delay(base, step_input):
    jitter_permille = NO_JITTER_PERMILLE if step_input["kind"] == "sourceInspected" else step_input["jitterPermille"]
    return base * (800 + jitter_permille) // 1000


class CounterChecks(FieldCheck):
    def start(self, step_input):
        self.commits, self.flushes = 0, 0

    def output(self, step_input, output):
        if output["kind"] == "commitJournal":
            self.commits += 1
            self.report.require("commitIdentifier", self.commits, output["commitIdentifier"])
        if output["kind"] == "flushFiles":
            self.flushes += 1
            self.report.require("flushIdentifier", self.flushes, output["flushIdentifier"])


class TimerChecks(FieldCheck):
    def start(self, step_input):
        self.base, self.attempt, self.delay = BACKOFF_FIRST_BASE, 0, None
        self.stream_bases, self.read_retries = {}, {}
        self.retention_started_at, self.consumed_before = None, 0

    def before_outputs(self, step_input, outputs):
        kind = step_input["kind"]
        waited = kind in BACKOFF_RESETTING_INPUTS and any(output.get("timerName") == "timedWindow" and output["kind"] == "startTimer" for output in outputs)
        if waited or (kind == "timerFired" and step_input["timerName"] == "sessionStable"):
            self.base, self.attempt = BACKOFF_FIRST_BASE, 0
        if step_input.get("reason") == "sourceUnreadable" and kind in ("chunkReadFailed", "chunkHashed"):
            self.read_retries[step_input["entryIndex"]] = self.read_retries.get(step_input["entryIndex"], 0) + 1

    def output(self, step_input, output):
        if output["kind"] == "startTimer":
            name = output["timerName"]
            self.report.require(f"delayMilliseconds of {name}", self.expected_delay(step_input, name), output["delayMilliseconds"])
            self.report.require(f"clock of {name}", "uptime" if name in UPTIME_TIMERS else "monotonic", output["clock"])
        if output.get("event") == "reconnectScheduled":
            self.report.require("trace attempt", self.attempt, output["attempt"])
            self.report.require("trace delayMilliseconds", self.delay, output["delayMilliseconds"])
        for record in output.get("records", []):
            if record["kind"] == "retentionConsumed":
                total = self.consumed_before + step_input["uptimeMilliseconds"] - self.retention_started_at
                self.report.require("retentionMilliseconds", total, record["retentionMilliseconds"])

    def expected_delay(self, step_input, name):
        if name == "timedWindow":
            return self.state.configuration["timedWindowMilliseconds"]
        if name == "retention":
            self.retention_started_at, self.consumed_before = step_input["uptimeMilliseconds"], self.state.consumed
            return self.state.configuration["retentionMilliseconds"] - self.state.consumed
        if name == "reconnect":
            self.delay, self.base, self.attempt = backoff_delay(self.base, step_input), min(2 * self.base, BACKOFF_LAST_BASE), self.attempt + 1
            return self.delay
        prefix = name.rstrip("0123456789")
        index = name[len(prefix):]
        if prefix == "streamReconnect":
            base = self.stream_bases.get(index, BACKOFF_FIRST_BASE)
            self.stream_bases[index] = min(2 * base, BACKOFF_LAST_BASE)
            return backoff_delay(base, step_input)
        if prefix == "sourceReadRetry":
            return READ_RETRY_DELAYS[self.read_retries[int(index)] - 1]
        return INDEXED_DELAYS.get(prefix) if index else FIXED_DELAYS.get(name)
