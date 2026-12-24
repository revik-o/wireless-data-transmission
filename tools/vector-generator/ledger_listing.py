from ledger_part import LedgerPart, LedgerViolation

LISTED_RECORD = "manifestEntriesListed"
ACCEPTING_STATES = ("sending", "paused")
SENDING_STATE = "sending"
MAXIMUM_OPEN_LISTINGS = 2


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

    def observe_input(self, step_input, state_before, sessions):
        if self.role_name != "sender":
            return
        kind = step_input["kind"]
        self.reported = False
        if kind == "started":
            self.clear()
            for record in step_input["records"]:
                if record["kind"] == LISTED_RECORD:
                    self.note_entries(record["entries"], record["listingComplete"])
        if kind == LISTED_RECORD and state_before in ACCEPTING_STATES:
            self.accept(step_input)
        if kind == "controlMessageReceived" and step_input["message"]["type"] == "resumeState" and state_before == "resuming" and step_input["message"]["resumeStateComplete"]:
            self.listings, self.outstanding, self.reported = [], None, True

    def accept(self, step_input):
        entries = step_input["entries"]
        if self.outstanding is None or (entries and entries[0]["entryIndex"] != self.outstanding):
            return
        self.outstanding = None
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

    def is_due(self, state):
        return state == SENDING_STATE and not self.complete and self.outstanding is None and self.open_listings() < MAXIMUM_OPEN_LISTINGS

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "sender":
            return
        asked = [output["fromEntryIndex"] for output in outputs if output["kind"] == "listManifestEntries"]
        if self.reported:
            self.outstanding = asked[0] if asked else None
            return
        expected = [self.next_index] if self.is_due(state_after) else []
        if asked != expected:
            raise LedgerViolation(f"listManifestEntries asks from {asked} and the open listings give {expected} (PROTOCOL.md 7.14 schedule (3))")
        if asked:
            self.outstanding = asked[0]
