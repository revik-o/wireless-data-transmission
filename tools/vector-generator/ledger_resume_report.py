from chunk_geometry import chunk_count
from ledger_part import LedgerPart, LedgerViolation
from report_check_reference import broken_rules

CONTROL_STREAM_INDEX = 0
MAXIMUM_OUTSTANDING_HASHES = 4
DONE_RANGES = ("completedEntryIndexRanges", "failedEntryIndexRanges")


def chunks_of(entry_index, ranges):
    return [(entry_index, chunk_index) for first, last in ranges for chunk_index in range(first, last + 1)]


class ResumeReport(LedgerPart):
    def __init__(self, role_name):
        self.role_name = role_name
        self.clear()

    def clear(self):
        self.entries, self.restarts, self.pending = {}, {}, {}
        self.outcomes, self.journaled = set(), set()
        self.control_sessions = set()
        self.reported_entry_count = 0
        self.forget_session()

    def forget_session(self):
        self.pages, self.queue, self.outstanding = [], [], set()
        self.announced = set()
        self.expected = None

    def observe_input(self, step_input, state_before, sessions):
        if self.role_name != "sender":
            return
        kind, session = step_input["kind"], step_input.get("sessionIdentifier")
        self.expected = None
        if kind == "started":
            self.clear()
            for record in step_input["records"]:
                self.apply_record(record)
        if kind == "sessionOpened" and step_input["streamIndex"] == CONTROL_STREAM_INDEX:
            self.forget_session()
            self.control_sessions.add(session)
        if kind == "sessionClosed" and session in self.control_sessions:
            self.forget_session()
        if kind == "controlMessageReceived" and step_input["message"]["type"] == "resumeState" and state_before == "resuming":
            self.receive_page(step_input["message"])

    def required(self, step_input, state):
        if self.role_name != "sender" or step_input["kind"] != "chunkHashed" or state not in ("sending", "paused"):
            return {}
        chunk = step_input["entryIndex"], step_input["chunkIndex"]
        return {"hash": "outstanding" if chunk in self.outstanding else "notOutstanding"}

    def receive_page(self, message):
        journal = [self.entries[index] | {"restartCount": self.restarts.get(index, 0)} for index in sorted(self.entries)]
        broken = broken_rules(journal, self.pages, message)
        if broken:
            raise LedgerViolation(f"the driver refuses this resumeState page ({', '.join(broken)}), so the input is malformedMessageReceived (PROTOCOL.md 7.3 step 10)")
        self.pages.append(message)
        if message["resumeStateComplete"]:
            self.apply_report()

    def apply_report(self):
        reported_done = {index for page in self.pages for name in DONE_RANGES for first, last in page[name] for index in range(first, last + 1)}
        done = self.outcomes | reported_done
        partials = [partial for page in self.pages for partial in page["partialEntries"]]
        current = [partial for partial in partials if partial["entryIndex"] not in done and partial["restartCount"] == self.restarts.get(partial["entryIndex"], 0)]
        verified = sorted(chunk for partial in current for chunk in chunks_of(partial["entryIndex"], partial["verifiedChunkIndexRanges"]))
        counts = {partial["entryIndex"]: partial["restartCount"] for partial in partials}
        confirmed = sorted((index, count) for index, count in self.pending.items() if index in reported_done or counts.get(index, -1) >= count)
        unjournaled = [chunk for chunk in verified if chunk not in self.journaled]
        self.queue = unjournaled[MAXIMUM_OUTSTANDING_HASHES:]
        complete = [index for index in sorted(self.entries) if index not in done and self.is_complete(index, set(verified) & self.journaled)]
        self.reported_entry_count = self.pages[-1]["manifestEntryCount"]
        self.outcomes |= reported_done
        lowest = next((index for index in range(len(self.entries)) if index not in self.outcomes), len(self.entries))
        self.pages = []
        self.expected = {"hashChunk": unjournaled[:MAXIMUM_OUTSTANDING_HASHES], "computeEntryDigest": complete, "entryRestartConfirmed": confirmed, "listManifestEntries": [lowest]}

    def is_complete(self, entry_index, chunks):
        entry = self.entries[entry_index]
        if entry["entryKind"] == "directory":
            return False
        return all((entry_index, chunk_index) in chunks for chunk_index in range(chunk_count(entry["sizeBytes"])))

    def apply_record(self, record):
        kind = record["kind"]
        if kind == "manifestEntriesListed":
            self.entries.update({entry["entryIndex"]: entry for entry in record["entries"]})
        if kind == "chunksAcknowledged":
            self.journaled |= {(chunk["entryIndex"], chunk["chunkIndex"]) for chunk in record["chunks"]}
        if kind == "entryOutcomeReceived":
            self.outcomes.add(record["entryIndex"])
        if kind == "entryRestarted":
            index = record["entryIndex"]
            self.restarts[index] = self.pending[index] = record["restartCount"]
            self.entries[index] = self.entries[index] | {"sizeBytes": record["sizeBytes"]}
            self.journaled = {chunk for chunk in self.journaled if chunk[0] != index}
        if kind == "entryRestartConfirmed":
            self.pending.pop(record["entryIndex"], None)

    def next_hash(self):
        while self.queue:
            chunk = self.queue.pop(0)
            if chunk[0] not in self.outcomes and chunk not in self.journaled:
                return [chunk]
        return []

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "sender":
            return
        records = [record for output in outputs if output["kind"] == "commitJournal" for record in output["records"]]
        for record in records:
            self.apply_record(record)
        closes_control = any(output["kind"] == "closeSession" and output["sessionIdentifier"] in self.control_sessions for output in outputs)
        self.check_hashes(step_input, outputs, required, closes_control)
        if self.expected is not None:
            self.check_report_outputs(outputs, records)
        for output in outputs:
            self.check_readiness(output)
        if closes_control:
            self.forget_session()

    def check_hashes(self, step_input, outputs, required, closes_control):
        asked = [(output["entryIndex"], output["chunkIndex"]) for output in outputs if output["kind"] == "hashChunk"]
        expected = self.expected["hashChunk"] if self.expected is not None else []
        if step_input["kind"] == "chunkHashed" and required.get("hash") == "outstanding":
            self.outstanding.discard((step_input["entryIndex"], step_input["chunkIndex"]))
            expected = [] if closes_control else self.next_hash()
        elif step_input["kind"] == "chunkHashed" and outputs:
            raise LedgerViolation("a chunkHashed whose hashChunk is not outstanding is ignored")
        if asked != expected:
            raise LedgerViolation(f"hashChunk names {asked} and the rules of 7.14 give {expected}")
        self.outstanding |= set(asked)

    def check_report_outputs(self, outputs, records):
        actual = {
            "computeEntryDigest": [output["entryIndex"] for output in outputs if output["kind"] == "computeEntryDigest"],
            "entryRestartConfirmed": [(record["entryIndex"], record["restartCount"]) for record in records if record["kind"] == "entryRestartConfirmed"],
            "listManifestEntries": [output["fromEntryIndex"] for output in outputs if output["kind"] == "listManifestEntries"],
        }
        for name, value in actual.items():
            if value != self.expected[name]:
                raise LedgerViolation(f"after the last resumeState page {name} is {value} and the report gives {self.expected[name]}")

    def check_readiness(self, output):
        if output["kind"] == "sendControlMessage" and output["message"]["type"] == "manifestBatch":
            self.announced |= {entry["entryIndex"] for entry in output["message"]["entries"]}
        if output["kind"] != "startChunk":
            return
        index = output["entryIndex"]
        if index >= self.reported_entry_count and index not in self.announced:
            raise LedgerViolation(f"startChunk names entry {index}, of which the receiver has not been told (manifestEntryCount {self.reported_entry_count}, batches of this session {sorted(self.announced)})")
        if index in self.outcomes:
            raise LedgerViolation(f"startChunk names entry {index}, which is done")
