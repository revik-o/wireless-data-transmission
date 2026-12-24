from chunk_geometry import chunk_count
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONTROL_STREAM_INDEX

LISTING_RECORD = "manifestEntriesReceived"
REFUSAL_REASON = "protocolViolation"
CHUNK_RESULT_KINDS = ("chunkVerified", "chunkFailed")


class RecordChecks(LedgerPart):
    def __init__(self, role_name, manifest):
        self.role_name = role_name
        self.manifest = manifest
        self.clear()

    def clear(self):
        self.waiting = {}
        self.accepted_after_waiting = set()
        self.owed_closes = []

    def refused_by_the_entry(self, entry_index, chunk_index):
        return self.manifest.kinds[entry_index] == "directory" or chunk_index >= chunk_count(self.manifest.sizes[entry_index])

    def check_input(self, step_input):
        if not self.owed_closes:
            return
        owed = self.owed_closes[0]
        given = (step_input["kind"], step_input.get("sessionIdentifier"), step_input.get("reason"))
        if given != ("sessionClosed", owed, REFUSAL_REASON):
            raise LedgerViolation(f"the driver refuses the waiting record of {owed} first: its sessionClosed with {REFUSAL_REASON} is the next input (PROTOCOL.md section 5), not {given}")
        self.owed_closes.pop(0)

    def observe_input(self, step_input, state_before, sessions):
        if self.role_name != "receiver":
            return
        kind = step_input["kind"]
        if kind == "started":
            self.clear()
        if kind == "chunkStarted":
            self.observe_chunk(step_input, sessions[step_input["sessionIdentifier"]])
        if kind == "sessionClosed":
            self.forget_session(step_input["sessionIdentifier"])
        if kind in CHUNK_RESULT_KINDS:
            self.accepted_after_waiting.discard((step_input["sessionIdentifier"], step_input["entryIndex"], step_input["chunkIndex"]))

    def observe_chunk(self, step_input, stream_index):
        session, entry_index, chunk_index = step_input["sessionIdentifier"], step_input["entryIndex"], step_input["chunkIndex"]
        if session in self.waiting:
            raise LedgerViolation(f"the driver takes no later record of {session} while its record waits (PROTOCOL.md section 5)")
        if (session, entry_index, chunk_index) in self.accepted_after_waiting:
            raise LedgerViolation(f"the machine got chunkStarted for the waiting record of {session} already and gets no other one (PROTOCOL.md section 5)")
        listed = entry_index in self.manifest.sizes
        unlisted_waits = stream_index != CONTROL_STREAM_INDEX and not self.manifest.complete
        refused = self.refused_by_the_entry(entry_index, chunk_index) if listed else not unlisted_waits
        if refused:
            raise LedgerViolation(f"the driver refuses the chunk {chunk_index} of entry {entry_index} on stream {stream_index}, so the machine gets sessionClosed and no chunkStarted (PROTOCOL.md section 5)")
        if not listed:
            self.waiting[session] = (stream_index, entry_index, chunk_index)

    def forget_session(self, session):
        self.waiting.pop(session, None)
        self.accepted_after_waiting = {chunk for chunk in self.accepted_after_waiting if chunk[0] != session}

    def observe_outputs(self, step_input, outputs, required):
        for output in outputs:
            if output["kind"] == "closeSession":
                self.forget_session(output["sessionIdentifier"])
        if any(record["kind"] == LISTING_RECORD for output in outputs if output["kind"] == "commitJournal" for record in output["records"]):
            self.check_waiting_records_again()

    def check_waiting_records_again(self):
        for session, (_, entry_index, chunk_index) in sorted(self.waiting.items(), key=lambda item: item[1][0]):
            listed = entry_index in self.manifest.sizes
            if not listed and not self.manifest.complete:
                continue
            del self.waiting[session]
            if not listed or self.refused_by_the_entry(entry_index, chunk_index):
                self.owed_closes.append(session)
            else:
                self.accepted_after_waiting.add((session, entry_index, chunk_index))

    def finish(self):
        if self.owed_closes:
            raise LedgerViolation(f"the sequence ends before the sessionClosed of the refused records of {self.owed_closes}")
