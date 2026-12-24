from chunk_geometry import chunk_count
from ledger_part import LedgerPart, LedgerViolation

LISTED_RECORDS = {"sender": "manifestEntriesListed", "receiver": "manifestEntriesReceived"}
COMPLETE_FIELDS = {"sender": "listingComplete", "receiver": "manifestComplete"}
RESTART_RECORD_OF_ROLE = {"sender": "entryRestarted", "receiver": "entryRestartApplied"}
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
        message = step_input.get("message", {})
        if self.role_name != "receiver" or message.get("type") != "manifestBatch" or state not in ("receiving", "paused"):
            return {}
        return {"manifestBatch": "repeat" if self.is_repeated_batch(message) else "new"}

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
            if entry["kind"] == RESTART_RECORD_OF_ROLE[self.role_name]:
                self.apply_restart(entry)

    def observe_outputs(self, step_input, outputs, required):
        records = [entry for output in outputs if output["kind"] == "commitJournal" for entry in output["records"]]
        for entry in records:
            if self.role_name == "receiver" and entry["kind"] == LISTED_RECORDS["receiver"]:
                self.add_entries(entry["entries"], entry[COMPLETE_FIELDS["receiver"]])
            if entry["kind"] == RESTART_RECORD_OF_ROLE[self.role_name]:
                self.apply_restart(entry)
        self.check_chunk_outputs(outputs)

    def check_chunk_outputs(self, outputs):
        for output in outputs:
            if output["kind"] not in CHUNK_OUTPUT_KINDS:
                continue
            entry_index, chunk_index = output["entryIndex"], output["chunkIndex"]
            if self.kinds.get(entry_index) != "file" or not 0 <= chunk_index < chunk_count(self.sizes[entry_index]):
                raise LedgerViolation(f"{output['kind']} names chunk {chunk_index} of entry {entry_index}, which is no chunk of a listed file (size {self.sizes.get(entry_index)} after restarts)")
