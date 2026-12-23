from chunk_geometry import chunk_count
from ledger_part import LedgerPart, LedgerViolation

MAXIMUM_SIZE_SUM = 2**53 - 1
RESTARTS_BEFORE_UNAVAILABLE = 3
SENDER_RESTART_STATES = ("sending", "paused")
LISTED_RECORDS = {"sender": "manifestEntriesListed", "receiver": "manifestEntriesReceived"}
COMPLETE_FIELDS = {"sender": "listingComplete", "receiver": "manifestComplete"}
RESTART_RECORDS = {"sender": "entryRestarted", "receiver": "entryRestartApplied"}
CHUNK_OUTPUT_KINDS = ("startChunk", "hashChunk")


class ManifestSizes(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.sizes = {}
        self.kinds = {}
        self.restarts = {}
        self.next_expected = 0
        self.complete = False

    def add_entries(self, entries, complete):
        for entry in entries:
            self.sizes[entry["entryIndex"]] = entry.get("sizeBytes", 0)
            self.kinds[entry["entryIndex"]] = entry.get("entryKind")
        self.next_expected = max([self.next_expected, *[entry["entryIndex"] + 1 for entry in entries]])
        self.complete = self.complete or complete

    def apply_restart(self, entry):
        self.restarts[entry["entryIndex"]] = entry["restartCount"]
        self.sizes[entry["entryIndex"]] = entry["sizeBytes"]

    def sum_with(self, entry_index, size_bytes):
        return sum(self.sizes.values()) - self.sizes.get(entry_index, 0) + size_bytes

    def is_repeated_batch(self, message):
        no_new_entry = all(entry["entryIndex"] < self.next_expected for entry in message["entries"])
        return no_new_entry and not (message["manifestComplete"] and not self.complete)

    def required(self, step_input, state):
        if self.role_name == "receiver":
            return self.receiver_required(step_input, state)
        return self.sender_required(step_input, state)

    def receiver_required(self, step_input, state):
        if step_input["kind"] != "controlMessageReceived":
            return {}
        message = step_input["message"]
        if message["type"] == "manifestBatch" and state in ("receiving", "paused"):
            return {"manifestBatch": "repeat" if self.is_repeated_batch(message) else "new"}
        if message["type"] == "entryRestart" and state == "waitingForSender":
            if message["restartCount"] <= self.restarts.get(message["entryIndex"], 0):
                return {"entryRestart": "stale"}
            return {"entryRestart": "limit" if self.sum_with(message["entryIndex"], message["sizeBytes"]) > MAXIMUM_SIZE_SUM else "applied"}
        return {}

    def sender_restart_requested(self, step_input):
        if step_input["kind"] in ("chunkReadFailed", "chunkHashed"):
            return step_input.get("reason") == "sourceChanged"
        return step_input["kind"] == "sourceInspected" and "sizeBytes" in step_input

    def sender_required(self, step_input, state):
        if state not in SENDER_RESTART_STATES or not self.sender_restart_requested(step_input):
            return {}
        if self.restarts.get(step_input["entryIndex"], 0) >= RESTARTS_BEFORE_UNAVAILABLE:
            return {"restart": "unavailable"}
        return {"restart": "limit" if self.sum_with(step_input["entryIndex"], step_input["sizeBytes"]) > MAXIMUM_SIZE_SUM else "restarts"}

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.reset(step_input["records"])
        if step_input["kind"] == "manifestEntriesListed":
            self.add_entries(step_input["entries"], step_input["listingComplete"])

    def reset(self, records):
        self.sizes, self.kinds, self.restarts, self.next_expected, self.complete = {}, {}, {}, 0, False
        for entry in records:
            if entry["kind"] == LISTED_RECORDS[self.role_name]:
                self.add_entries(entry["entries"], entry[COMPLETE_FIELDS[self.role_name]])
            if entry["kind"] == RESTART_RECORDS[self.role_name]:
                self.apply_restart(entry)

    def observe_outputs(self, step_input, outputs, required):
        records = [entry for output in outputs if output["kind"] == "commitJournal" for entry in output["records"]]
        self.check_restart(outputs, records, required.get("restart"))
        for entry in records:
            if self.role_name == "receiver" and entry["kind"] == LISTED_RECORDS["receiver"]:
                self.add_entries(entry["entries"], entry[COMPLETE_FIELDS["receiver"]])
            if entry["kind"] == RESTART_RECORDS[self.role_name]:
                self.apply_restart(entry)
        self.check_chunk_outputs(outputs)

    def check_chunk_outputs(self, outputs):
        for output in outputs:
            if output["kind"] not in CHUNK_OUTPUT_KINDS:
                continue
            entry_index, chunk_index = output["entryIndex"], output["chunkIndex"]
            if self.kinds.get(entry_index) != "file" or not 0 <= chunk_index < chunk_count(self.sizes[entry_index]):
                raise LedgerViolation(f"{output['kind']} names chunk {chunk_index} of entry {entry_index}, which is no chunk of a listed file (size {self.sizes.get(entry_index)} after restarts)")

    def check_restart(self, outputs, records, outcome):
        if outcome is None:
            return
        unavailable = any(output["kind"] == "sendControlMessage" and output["message"]["type"] == "entryUnavailable" for output in outputs)
        limited = any(entry["kind"] == "transferEnded" and entry.get("errorCode") == "limitExceeded" for entry in records)
        restarted = any(entry["kind"] == RESTART_RECORDS["sender"] for entry in records)
        actual = [name for name, happened in (("unavailable", unavailable), ("limit", limited), ("restarts", restarted)) if happened]
        if actual != [outcome]:
            raise LedgerViolation(f"a source change that is {outcome} has the outputs of {actual}")
