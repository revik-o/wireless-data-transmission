CHUNK_BYTES = 8388608
CONTROL_STREAM_INDEX = 0
STORAGE_REASONS = {"insufficientStorage", "storageUnavailable"}
LISTING_RECORDS = ("manifestEntriesListed", "manifestEntriesReceived")
RESTART_RECORDS = ("entryRestarted", "entryRestartApplied")


class Report:
    def __init__(self):
        self.position = 0
        self.problems = []

    def require(self, field, expected, actual):
        if expected != actual:
            self.problems.append(f"step {self.position}: {field} is {actual!r}, the inputs give {expected!r}")


class SequenceState:
    def __init__(self, role_name, configuration):
        self.role_name = role_name
        self.configuration = configuration
        self.clear()

    def clear(self):
        self.streams, self.closed, self.control_session = {}, set(), None
        self.paths, self.sizes, self.kinds, self.restarts, self.restart_requests, self.outcomes = {}, {}, {}, {}, {}, {}
        self.listed = {}
        self.pauses = {"sender": [], "receiver": []}
        self.consumed, self.complete, self.decision, self.offer = 0, False, None, None
        self.created = set()

    def start(self, step_input):
        self.clear()
        for record in step_input.get("records", []):
            self.apply_record(record)
        self.offer = step_input.get("offer", self.offer)
        if "sessionIdentifier" in step_input:
            self.open_session(step_input["sessionIdentifier"], CONTROL_STREAM_INDEX)

    def open_session(self, session, stream_index):
        self.streams[session] = stream_index
        self.closed.discard(session)
        if stream_index == CONTROL_STREAM_INDEX:
            self.control_session = session

    def is_stale(self, step_input):
        return step_input["kind"] != "sessionOpened" and step_input.get("sessionIdentifier") in self.closed

    def apply_input(self, step_input):
        if step_input["kind"] == "sessionOpened":
            self.open_session(step_input["sessionIdentifier"], step_input["streamIndex"])
        if step_input["kind"] == "entryCreated" and step_input["result"] == "created":
            self.created.add(step_input["entryIndex"])

    def finish_step(self, step_input):
        if step_input["kind"] == "sessionClosed":
            self.closed.add(step_input["sessionIdentifier"])

    def apply_output(self, output):
        if output["kind"] == "closeSession":
            self.closed.add(output["sessionIdentifier"])
        for record in output.get("records", []):
            self.apply_record(record)

    def apply_record(self, record):
        kind = record["kind"]
        if kind in LISTING_RECORDS:
            for entry in record["entries"]:
                self.sizes[entry["entryIndex"]] = entry.get("sizeBytes", 0)
                self.kinds[entry["entryIndex"]] = entry["entryKind"]
                self.paths[entry["entryIndex"]] = entry.get("relativePath")
                self.listed[entry["entryIndex"]] = entry
            self.complete = self.complete or record.get("manifestComplete", record.get("listingComplete"))
        if kind in RESTART_RECORDS:
            self.restarts[record["entryIndex"]] = record["restartCount"]
            self.sizes[record["entryIndex"]] = record["sizeBytes"]
            self.listed[record["entryIndex"]] = {**self.listed[record["entryIndex"]], "sizeBytes": record["sizeBytes"], "modifiedAtEpochMilliseconds": record["modifiedAtEpochMilliseconds"]}
            self.restart_requests.pop(record["entryIndex"], None)
            self.created.discard(record["entryIndex"])
        if kind == "entryProgressLost":
            self.created.discard(record["entryIndex"])
        if kind == "entryRestartRequested":
            self.restart_requests[record["entryIndex"]] = record
        if kind in ("entryOutcomeRecorded", "entryOutcomeReceived"):
            self.outcomes[record["entryIndex"]] = record
            self.restart_requests.pop(record["entryIndex"], None)
        if kind in ("decisionSent", "decisionReceived"):
            self.decision = record["decision"]
        if kind in ("offerSent", "offerReceived"):
            self.offer = record["offer"]
        if kind == "pauseChanged":
            self.pauses[record["pausedBy"]] = list(record["reasons"])
        if kind == "retentionConsumed":
            self.consumed = record["retentionMilliseconds"]

    def chunk_count(self, entry_index):
        return max(1, -(-self.sizes[entry_index] // CHUNK_BYTES))

    def chunk_bytes(self, entry_index, chunk_index):
        return min(CHUNK_BYTES, self.sizes[entry_index] - chunk_index * CHUNK_BYTES)

    def storage_paused(self):
        return any(reason in STORAGE_REASONS for reason in self.pauses["receiver"])


def outputs_of(outputs, kind):
    return [output for output in outputs if output["kind"] == kind]


def records_of(outputs, kind):
    return [record for output in outputs_of(outputs, "commitJournal") for record in output["records"] if record["kind"] == kind]


def messages_of(outputs, message_type):
    return [output for output in outputs_of(outputs, "sendControlMessage") if output["message"]["type"] == message_type]


def traces_of(outputs, event):
    return [output for output in outputs_of(outputs, "emitTrace") if output["event"] == event]


def chunks_of_ranges(acknowledgements):
    return sorted((entry["entryIndex"], chunk) for entry in acknowledgements for first, last in entry["chunkIndexRanges"] for chunk in range(first, last + 1))


def is_named(chunk, acknowledgements):
    entry_index, chunk_index = chunk
    return any(entry["entryIndex"] == entry_index and first <= chunk_index <= last for entry in acknowledgements for first, last in entry["chunkIndexRanges"])


class FieldCheck:
    def __init__(self, state, report):
        self.state = state
        self.report = report

    def start(self, step_input):
        pass

    def before_outputs(self, step_input, outputs):
        pass

    def output(self, step_input, output):
        pass

    def after(self, step_input, outputs):
        pass
