from ledger_part import LedgerPart, LedgerViolation

CONNECTED_STATES = ("receiving", "paused")
STORAGE_PAUSE_STATES = ("waitingForSender", "resuming", "receiving", "paused")
SPACE_REASON = "insufficientStorage"
END_RECORD = "transferEnded"
COMPLETION_TIMER = "entryBatch"
ANSWERS = {"partialEntriesChecked": "checkPartialEntries", "freeSpaceChecked": "checkFreeSpace"}


class ReceiverWaits(LedgerPart):
    def __init__(self, role_name, batches, manifest, outcomes, commits):
        self.role_name = role_name
        self.batches = batches
        self.manifest = manifest
        self.outcomes = outcomes
        self.commits = commits
        self.clear()

    def clear(self):
        self.asked = set()
        self.unannounced = set()
        self.awaiting_creation = {}
        self.end_commit = None

    def observe_input(self, step_input, state_before, sessions):
        kind = step_input["kind"]
        if kind == "started":
            self.clear()
        self.asked.discard(ANSWERS.get(kind))
        if kind == "journalCommitted" and step_input["commitIdentifier"] == self.end_commit:
            self.end_commit = None

    def observe_outputs(self, step_input, outputs, required):
        self.check_created(step_input, outputs)
        for output in outputs:
            self.observe_output(output)
        if step_input["kind"] == "journalCommitted" and step_input["result"] == "committed":
            self.unannounced |= self.outcomes_of(step_input["commitIdentifier"])

    def outcomes_of(self, commit_identifier):
        return {record["entryIndex"] for record in self.commits.commits.get(commit_identifier, []) if record["kind"] == "entryOutcomeRecorded"}

    def observe_output(self, output):
        kind = output["kind"]
        if kind in ANSWERS.values():
            self.asked.add(kind)
        if kind == "commitJournal" and any(record["kind"] == END_RECORD for record in output["records"]):
            self.end_commit = output["commitIdentifier"]
        if kind == "setChunkDisposition" and output["disposition"] == "wait" and not self.batches.in_flight((output["entryIndex"], output["chunkIndex"])):
            self.awaiting_creation.setdefault(output["entryIndex"], set()).add(output["sessionIdentifier"])
        if kind == "closeSession":
            self.forget_session(output["sessionIdentifier"])
        if kind == "sendControlMessage":
            self.announce(output["message"])

    def announce(self, message):
        if message["type"] == "entryCompletionBatch":
            self.unannounced -= {entry["entryIndex"] for entry in message["entries"]}
        if message["type"] == "resumeState":
            self.unannounced = set()

    def forget_session(self, session):
        for sessions in self.awaiting_creation.values():
            sessions.discard(session)

    def check_created(self, step_input, outputs):
        if step_input["kind"] == "sessionClosed":
            self.forget_session(step_input["sessionIdentifier"])
        if step_input["kind"] != "entryCreated":
            return
        waiting = self.awaiting_creation.pop(step_input["entryIndex"], set())
        given = {output["sessionIdentifier"] for output in outputs if output["kind"] == "setChunkDisposition"}
        if not waiting <= given:
            raise LedgerViolation(f"entryCreated leaves the chunks of {sorted(waiting - given)} waiting (PROTOCOL.md 7.14 rule 6)")

    def require(self, condition, wait):
        if not condition:
            raise LedgerViolation(f"a wait stays open: {wait} (PROTOCOL.md 7.14 rule 6)")

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "receiver":
            return
        if state_after == "resuming":
            self.require("checkPartialEntries" in self.asked, "resuming without an unanswered checkPartialEntries")
        if state_after == "ending":
            self.require(self.end_commit is not None or "freeSpaceCheck" in running, "ending without an open commit of transferEnded or its retry timer")
        if state_after in STORAGE_PAUSE_STATES and SPACE_REASON in self.commits.reasons:
            self.require("freeSpaceCheck" in running or "checkFreeSpace" in self.asked, "a full storage without the free space check")
        if state_after in CONNECTED_STATES:
            self.check_connected(running)

    def check_connected(self, running):
        for stream, batch in self.batches.open_batches.items():
            self.require(not batch or f"acknowledgementBatch{stream}" in running, f"the open batch of stream {stream} has no timer")
        self.require(not self.unannounced or COMPLETION_TIMER in running, f"the completions of the entries {sorted(self.unannounced)} are pending without the entryBatch timer")
        finished = self.manifest.complete and all(index in self.outcomes.committed for index in range(self.manifest.next_expected))
        self.require(not finished or bool(self.unannounced), "every entry has a committed outcome and the transfer does not end")
