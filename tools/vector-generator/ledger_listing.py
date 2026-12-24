from ledger_outputs import journal_records, sent
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import SENDING_STATE, SENDING_STATES, TRANSFER_END_RECORD

LISTED_RECORD = "manifestEntriesListed"
MAXIMUM_OPEN_LISTINGS = 2
ENTRIES_WITHOUT_OUTCOME_BEFORE_LISTING_STOPS = 768


class Listing(LedgerPart):
    def __init__(self, role_name, done, schedule, manifest):
        self.role_name = role_name
        self.done = done
        self.schedule = schedule
        self.manifest = manifest
        self.clear()

    def clear(self):
        self.listings = []
        self.outstanding = None
        self.next_index = 0
        self.complete = False
        self.reported = False
        self.accepted, self.to_send = False, []

    def observe_input(self, step_input, state_before, sessions):
        if self.role_name != "sender":
            return
        kind = step_input["kind"]
        self.reported = False
        self.accepted, self.to_send = False, []
        if kind == "started":
            self.clear()
            for record in step_input["records"]:
                if record["kind"] == LISTED_RECORD:
                    self.note_entries(record["entries"], record["listingComplete"])
        if kind == LISTED_RECORD and state_before in SENDING_STATES:
            self.accept(step_input)
        if kind == "controlMessageReceived" and step_input["message"]["type"] == "resumeState" and state_before == "resuming" and step_input["message"]["resumeStateComplete"]:
            self.listings, self.outstanding, self.reported = [], None, True

    def accept(self, step_input):
        entries = step_input["entries"]
        if self.outstanding is None or (entries and entries[0]["entryIndex"] != self.outstanding):
            return
        self.outstanding = None
        self.accepted = True
        self.to_send = [entry["entryIndex"] for entry in entries if entry["entryIndex"] >= self.schedule.report.reported_entry_count]
        self.listings.append([entry["entryIndex"] for entry in entries])
        self.note_entries(entries, step_input["listingComplete"])

    def note_entries(self, entries, complete):
        self.next_index = entries[-1]["entryIndex"] + 1 if entries else self.next_index
        self.complete = complete

    def holds_the_listing_open(self, entry_index):
        if self.manifest.kinds[entry_index] == "directory" or entry_index in self.done.unavailable:
            return entry_index not in self.done.outcomes()
        return not self.done.is_done(entry_index) and bool(self.schedule.never_started(entry_index) or self.schedule.chunks.held.get(entry_index))

    def open_listings(self):
        return sum(1 for listing in self.listings if any(self.holds_the_listing_open(entry_index) for entry_index in listing))

    def has_room(self):
        without_outcome = self.manifest.kinds.keys() - self.done.outcomes()
        return sum(1 for entry_index in without_outcome if entry_index < self.next_index) < ENTRIES_WITHOUT_OUTCOME_BEFORE_LISTING_STOPS

    def is_due(self, state):
        return state == SENDING_STATE and not self.complete and self.outstanding is None and self.open_listings() < MAXIMUM_OPEN_LISTINGS and self.has_room()

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "sender":
            return
        recorded = journal_records(outputs, LISTED_RECORD)
        ends_the_transfer = bool(journal_records(outputs, TRANSFER_END_RECORD))
        if self.accepted and not ends_the_transfer and len(recorded) != 1:
            raise LedgerViolation("an accepted listing is journaled (PROTOCOL.md 7.14 manifestEntriesListed)")
        batched = [entry["entryIndex"] for message in sent(outputs, "manifestBatch") for entry in message["entries"]]
        if self.accepted and not ends_the_transfer and batched != self.to_send:
            raise LedgerViolation(f"the listed entries {self.to_send} are sent in manifestBatch messages, not {batched} (PROTOCOL.md 7.14 manifestEntriesListed)")
        asked = [output["fromEntryIndex"] for output in outputs if output["kind"] == "listManifestEntries"]
        if self.reported:
            self.outstanding = asked[0] if asked else None
            return
        expected = [self.next_index] if self.is_due(state_after) else []
        if asked != expected:
            raise LedgerViolation(f"listManifestEntries asks from {asked} and the open listings give {expected} (PROTOCOL.md 7.14 schedule (3))")
        if asked:
            self.outstanding = asked[0]
