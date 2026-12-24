from message_bases import TRANSFER_IDENTIFIER

CONTROL = "control-1"
DATA_SESSIONS = {1: "data-1", 2: "data-2", 3: "data-3"}
SECOND_DATA = DATA_SESSIONS[2]
STEP_MILLISECONDS = 1
UPTIME_OFFSET_MILLISECONDS = 500000
NO_IDENTIFIER_EVENTS = ("sessionOpened", "handshakeCompleted", "sessionClosed", "networkChanged")


def trace(event, **fields):
    base = {} if event in NO_IDENTIFIER_EVENTS else {"transferIdentifier": TRANSFER_IDENTIFIER}
    return {"kind": "emitTrace", "event": event, **base, **fields}


def record(kind, **fields):
    return {"kind": kind, **fields}


def open_session(stream_index):
    return {"kind": "openSession", "streamIndex": stream_index}


def close_session(session, mode="abort", reason="superseded"):
    return {"kind": "closeSession", "sessionIdentifier": session, "mode": mode, "reason": reason}


def send(message, session=CONTROL):
    return {"kind": "sendControlMessage", "sessionIdentifier": session, "message": message}


def start_timer(timer_name, delay_milliseconds, clock="monotonic"):
    return {"kind": "startTimer", "timerName": timer_name, "clock": clock, "delayMilliseconds": delay_milliseconds}


def cancel_timer(timer_name):
    return {"kind": "cancelTimer", "timerName": timer_name}


def plain(kind, **fields):
    return {"kind": kind, **fields}


def completed_record(verified=2, failed=0, received_bytes=6144, **fields):
    return record("transferEnded", outcome="completed", verifiedEntryCount=verified, failedEntryCount=failed, receivedBytes=received_bytes, **fields)


def ended(outcome, error_code=None, reason=None):
    return {"kind": "transferEnded", "outcome": outcome, **({"errorCode": error_code} if error_code else {}), **({"reason": reason} if reason else {})}


class SequenceBuilder:
    def __init__(self, identifier, role_name, title, configuration):
        self.identifier = identifier
        self.title = title
        self.role_name = role_name
        self.configuration = {"transferIdentifier": TRANSFER_IDENTIFIER, **configuration}
        self.steps = []
        self.time = 1000
        self.commits = 0
        self.flushes = 0
        self.uptime_offset = UPTIME_OFFSET_MILLISECONDS
        self.timer_dues = {}

    def commit(self, *records):
        self.commits += 1
        return {"kind": "commitJournal", "commitIdentifier": self.commits, "records": list(records)}

    def flush(self, *entry_indexes):
        self.flushes += 1
        return {"kind": "flushFiles", "flushIdentifier": self.flushes, "entryIndexes": list(entry_indexes)}

    def due_time(self, timer_name):
        clock, due = self.timer_dues.pop(timer_name)
        return due if clock == "monotonic" else due - self.uptime_offset

    def track_timers(self, outputs):
        for output in outputs:
            if output["kind"] == "startTimer":
                reading = self.time if output["clock"] == "monotonic" else self.time + self.uptime_offset
                self.timer_dues[output["timerName"]] = (output["clock"], reading + output["delayMilliseconds"])
            if output["kind"] == "cancelTimer":
                self.timer_dues.pop(output["timerName"], None)

    def step(self, kind, state, outputs=(), via=None, after=STEP_MILLISECONDS, **fields):
        self.time = max(self.time + after, self.due_time(fields["timerName"])) if kind == "timerFired" else self.time + after
        step_input = {"kind": kind, "monotonicMilliseconds": self.time, **fields}
        if self.role_name == "receiver":
            if "uptimeMilliseconds" in fields:
                self.uptime_offset = fields["uptimeMilliseconds"] - self.time
            step_input.setdefault("uptimeMilliseconds", self.time + self.uptime_offset)
        self.track_timers(outputs)
        self.steps.append({"input": step_input, "expectedOutputs": list(outputs), "state": state, "via": via})
        return self

    def message(self, message, state, outputs=(), via=None, session=CONTROL, **fields):
        return self.step("controlMessageReceived", state, outputs, via, sessionIdentifier=session, message=message, **fields)
