from chunk_geometry import chunk_count
from ledger_part import LedgerPart, LedgerViolation

RESUMING_STATE = "resuming"
RECEIVER_STATES = ("waitingForSender", "resuming", "receiving", "paused")
SENDER_STATES = ("sending", "paused", "cancelling")
RESTART_RECORDS = ("entryRestartApplied", "entryProgressLost", "entryRestarted")


class DigestRequests(LedgerPart):
    def __init__(self, role_name, manifest, batches, outcomes, owed, report, done):
        self.role_name = role_name
        self.manifest = manifest
        self.batches = batches
        self.outcomes = outcomes
        self.owed = owed
        self.report = report
        self.done = done
        self.clear()

    def clear(self):
        self.asked, self.acknowledged, self.owed_at_start = set(), set(), set()

    def files(self):
        return [index for index, kind in sorted(self.manifest.kinds.items()) if kind == "file"]

    def has_every_chunk(self, entry_index, chunks):
        return all((entry_index, chunk_index) in chunks for chunk_index in range(chunk_count(self.manifest.sizes[entry_index])))

    def is_ready(self, entry_index):
        if self.role_name == "sender":
            return not self.done.is_done(entry_index) and self.has_every_chunk(entry_index, self.acknowledged) and self.has_every_chunk(entry_index, self.report.journaled)
        if entry_index in self.outcomes.recorded or entry_index not in self.owed.ends or entry_index in self.owed.requests:
            return False
        return self.has_every_chunk(entry_index, self.batches.committed)

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.clear()
            if self.role_name == "receiver":
                self.owed_at_start = {index for index in self.files() if self.is_ready(index)}
        if kind == "partialEntriesChecked" and state_before == RESUMING_STATE:
            self.owed_at_start = set()
        last_page = kind == "controlMessageReceived" and step_input["message"]["type"] == "resumeState" and step_input["message"]["resumeStateComplete"]
        if self.role_name == "sender" and last_page and state_before == RESUMING_STATE:
            self.asked, self.acknowledged = set(), set(self.report.verified)

    def observe_outputs(self, step_input, outputs, required):
        for output in outputs:
            for record in output.get("records", []):
                self.observe_record(record)
            if output["kind"] == "computeEntryDigest":
                self.asked.add(output["entryIndex"])

    def observe_record(self, record):
        if record["kind"] == "chunksAcknowledged":
            self.acknowledged |= {(chunk["entryIndex"], chunk["chunkIndex"]) for chunk in record["chunks"]}
        if record["kind"] in RESTART_RECORDS:
            self.asked.discard(record["entryIndex"])
            self.acknowledged = {chunk for chunk in self.acknowledged if chunk[0] != record["entryIndex"]}

    def end_step(self, step_input, outputs, state_after, running):
        if state_after not in (SENDER_STATES if self.role_name == "sender" else RECEIVER_STATES):
            return
        for entry_index in self.files():
            if entry_index not in self.asked and entry_index not in self.owed_at_start and self.is_ready(entry_index):
                raise LedgerViolation(f"a wait stays open: entry {entry_index} has every chunk and its end and no computeEntryDigest was asked for (PROTOCOL.md 7.14 rule 6)")
