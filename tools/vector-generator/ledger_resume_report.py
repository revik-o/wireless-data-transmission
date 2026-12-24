from chunk_geometry import chunk_count
from ledger_done_entries import range_indexes
from ledger_outputs import sent
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONTROL_STREAM_INDEX, OUTCOME_ARRAYS, OUTCOME_RECEIVED
from report_check_reference import broken_rules

MAXIMUM_OUTSTANDING_HASHES = 4
CONFIRMED_RECORD = "entryRestartConfirmed"


def chunks_of(entry_index, ranges):
    return [(entry_index, chunk_index) for first, last in ranges for chunk_index in range(first, last + 1)]


class ResumeReport(LedgerPart):
    def __init__(self, role_name, done, work):
        self.role_name = role_name
        self.done = done
        self.work = work
        self.clear()

    def clear(self):
        self.entries, self.restarts, self.pending = {}, {}, {}
        self.journaled = set()
        self.control_sessions = set()
        self.reported_entry_count = 0
        self.verified = []
        self.restarts_to_send = None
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
        self.restarts_to_send = None
        if kind == "started":
            self.clear()
            for record in step_input["records"]:
                self.apply_record(record)
        if kind == "sessionOpened" and step_input["streamIndex"] == CONTROL_STREAM_INDEX:
            self.forget_session()
            self.control_sessions.add(session)
            self.restarts_to_send = sorted(self.pending)
        if kind == "sessionClosed" and session in self.control_sessions:
            self.forget_session()
        if kind == "controlMessageReceived" and step_input["message"]["type"] == "resumeState" and state_before == "resuming":
            self.receive_page(step_input["message"])

    def told_of(self, entry_index):
        return entry_index < self.reported_entry_count or entry_index in self.announced

    def required(self, step_input, state):
        if self.role_name != "sender" or step_input["kind"] != "chunkHashed" or state not in ("sending", "paused"):
            return {}
        if (step_input["entryIndex"], step_input["chunkIndex"]) not in self.outstanding:
            return {"hash": "notOutstanding"}
        if self.work.is_overtaken(step_input):
            return {"hash": "overtaken"}
        return {"hash": "outstanding", "entry": self.done.state_of(step_input["entryIndex"])}

    def is_current_hash(self, step_input):
        return (step_input["entryIndex"], step_input["chunkIndex"]) in self.outstanding and not self.work.is_overtaken(step_input)

    def outcomes_to_journal(self):
        listed = {index: outcome for page in reversed(self.pages) for name, outcome in OUTCOME_ARRAYS for first, last in page[name] for index in range(first, last + 1)}
        return [(index, listed[index], None) for index in sorted(listed) if index not in self.done.journaled]

    def receive_page(self, message):
        journal = [self.entries[index] | {"restartCount": self.restarts.get(index, 0)} for index in sorted(self.entries)]
        broken = broken_rules(journal, self.pages, message)
        if broken:
            raise LedgerViolation(f"the driver refuses this resumeState page ({', '.join(broken)}), so the input is malformedMessageReceived (PROTOCOL.md 7.3 step 10)")
        self.pages.append(message)
        if message["resumeStateComplete"]:
            self.apply_report()

    def apply_report(self):
        reported_done = set().union(*(range_indexes(page) for page in self.pages))
        done = self.done.outcomes()
        partials = [partial for page in self.pages for partial in page["partialEntries"]]
        current = [partial for partial in partials if partial["entryIndex"] not in done and partial["restartCount"] == self.restarts.get(partial["entryIndex"], 0)]
        verified = sorted(chunk for partial in current for chunk in chunks_of(partial["entryIndex"], partial["verifiedChunkIndexRanges"]))
        counts = {partial["entryIndex"]: partial["restartCount"] for partial in partials}
        confirmed = sorted((index, count) for index, count in self.pending.items() if index in reported_done or counts.get(index, -1) >= count)
        self.verified = verified
        unjournaled = [chunk for chunk in verified if chunk not in self.journaled]
        unanswered = [chunk for chunk in unjournaled if self.work.is_unanswered("hashChunk", *chunk)]
        fresh = [chunk for chunk in unjournaled if chunk not in unanswered]
        asked = fresh[:max(0, MAXIMUM_OUTSTANDING_HASHES - len(unanswered))]
        self.queue, self.outstanding = fresh[len(asked):], set(unanswered)
        complete = [index for index in sorted(self.entries) if index not in done and self.is_complete(index, set(verified) & self.journaled) and not self.work.is_unanswered("computeEntryDigest", index)]
        self.reported_entry_count = self.pages[-1]["manifestEntryCount"]
        lowest = next((index for index in range(len(self.entries)) if index not in done), len(self.entries))
        outcomes = self.outcomes_to_journal()
        self.pages = []
        self.expected = {"hashChunk": asked, "computeEntryDigest": complete, CONFIRMED_RECORD: confirmed, OUTCOME_RECEIVED: outcomes, "listManifestEntries": [lowest]}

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
        if kind == "entryRestarted":
            index = record["entryIndex"]
            self.restarts[index] = self.pending[index] = record["restartCount"]
            self.entries[index] = self.entries[index] | {"sizeBytes": record["sizeBytes"]}
            self.journaled = {chunk for chunk in self.journaled if chunk[0] != index}
        if kind == "entryRestartConfirmed":
            self.pending.pop(record["entryIndex"], None)

    def check_resent_restarts(self, outputs):
        if self.restarts_to_send is None or not sent(outputs, "transferResumeRequest"):
            return
        repeated = [message["entryIndex"] for message in sent(outputs, "entryRestart")]
        if repeated != self.restarts_to_send:
            raise LedgerViolation(f"the resume sends entryRestart for the entries {repeated} and the pending restarts are {self.restarts_to_send} (PROTOCOL.md 7.13 step 2)")

    def next_hash(self):
        while self.queue:
            chunk = self.queue.pop(0)
            if not self.done.is_done(chunk[0]) and chunk not in self.journaled:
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
        self.check_resent_restarts(outputs)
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
        elif step_input["kind"] == "chunkHashed" and required.get("hash") == "overtaken":
            chunk = step_input["entryIndex"], step_input["chunkIndex"]
            expected = [] if self.done.is_done(chunk[0]) or chunk in self.journaled else [chunk]
            self.outstanding.discard(chunk)
        elif step_input["kind"] == "chunkHashed" and outputs:
            raise LedgerViolation("a chunkHashed whose hashChunk is not outstanding is ignored")
        if asked != expected:
            raise LedgerViolation(f"hashChunk names {asked} and the rules of 7.14 give {expected}")
        self.outstanding |= set(asked)

    def check_report_outputs(self, outputs, records):
        kinds = [record["kind"] for record in records]
        commits = sum(1 for output in outputs if output["kind"] == "commitJournal")
        if commits != (1 if records else 0) or kinds != sorted(kinds, key=lambda kind: kind == OUTCOME_RECEIVED):
            raise LedgerViolation(f"the last resumeState page writes {commits} commits with {kinds}, and it writes one with the confirmations before the outcomes")
        actual = {
            "computeEntryDigest": [output["entryIndex"] for output in outputs if output["kind"] == "computeEntryDigest"],
            CONFIRMED_RECORD: [(record["entryIndex"], record["restartCount"]) for record in records if record["kind"] == CONFIRMED_RECORD],
            OUTCOME_RECEIVED: [(record["entryIndex"], record["outcome"], record.get("errorCode")) for record in records if record["kind"] == OUTCOME_RECEIVED],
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
