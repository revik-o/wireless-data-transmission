from ledger_outputs import journal_records, sent
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import CONNECTED_STATES, ENTRY_END_RECORD, MISMATCH, OPEN_RECEIVER_STATES, OUTCOME_RECORDED, REQUEST_RECORD, RESTART_APPLIED_RECORD, STORAGE_RESULTS, UNAVAILABLE

DIGEST_REQUEST_REASON = "entryDigestMismatch"
ANSWER_CHECKS = ("creation", "digest", "publication")


class FileAnswers(LedgerPart):
    def __init__(self, role_name, manifest, settled, work, storage, discarded):
        self.role_name = role_name
        self.discarded = discarded
        self.manifest = manifest
        self.settled = settled
        self.work = work
        self.storage = storage
        self.clear()

    def clear(self):
        self.ends = {}
        self.mismatched = set()
        self.kept_code = None

    def creation_of(self, step_input):
        if step_input["entryIndex"] in self.settled.kept:
            return "kept"
        if self.work.is_overtaken(step_input):
            return "overtaken"
        return "paused" if self.storage.is_paused_by(step_input["result"]) else "current"

    def digest_of(self, step_input):
        entry_index, overtaken = step_input["entryIndex"], self.work.is_overtaken(step_input)
        if not overtaken and step_input["entryDigest"] == self.ends.get(entry_index):
            return "equal"
        if entry_index in self.settled.kept:
            return "kept"
        if overtaken:
            return "overtaken"
        return "differentAgain" if entry_index in self.mismatched else "different"

    def publication_of(self, step_input):
        if "savedRelativePath" in step_input:
            return "path"
        if step_input["entryIndex"] in self.settled.kept:
            return "kept"
        return "paused" if self.storage.is_paused_by(step_input["errorCode"]) else "error"

    def entry_state_of(self, step_input):
        if self.discarded.is_unacknowledged(step_input):
            return "discarded"
        if self.settled.is_settled(step_input["entryIndex"]):
            return "settled"
        if self.storage.is_paused_by(step_input["reason"]):
            return "paused"
        return "pausedWrite" if self.storage.is_third_write_failure_in_a_pause(step_input) else "open"

    def outcome_of(self, entry_index):
        if self.settled.is_settled(entry_index):
            return "has"
        return "working" if self.work.has_file_work(entry_index) else "none"

    def required_of_an_answer(self, step_input):
        answers = {"entryCreated": ("creation", self.creation_of), "entryDigestComputed": ("digest", self.digest_of), "entryPublished": ("publication", self.publication_of)}
        if step_input["kind"] not in answers:
            return {}
        key, value_of = answers[step_input["kind"]]
        return {key: value_of(step_input)}

    def required(self, step_input, state):
        if self.role_name != "receiver":
            return {}
        answer = self.required_of_an_answer(step_input) if state in OPEN_RECEIVER_STATES else {}
        if answer or state not in CONNECTED_STATES:
            return answer
        if step_input["kind"] == "chunkFailed":
            entry_state = self.entry_state_of(step_input)
            reason = "storageResult" if step_input["reason"] in STORAGE_RESULTS else step_input["reason"]
            return {"entryState": entry_state, **({"failureReason": reason} if entry_state == "open" else {})}
        message = step_input.get("message", {})
        if message.get("type") == UNAVAILABLE and self.manifest.kinds.get(message["entryIndex"]) == "file":
            return {"outcome": self.outcome_of(message["entryIndex"])}
        return {}

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.clear()
            self.observe_records(step_input["records"])
        self.kept_code = self.settled.kept.get(step_input.get("entryIndex"))

    def observe_records(self, records):
        for record in records:
            if record["kind"] == ENTRY_END_RECORD:
                self.ends[record["entryIndex"]] = record["entryDigest"]
            if record["kind"] == RESTART_APPLIED_RECORD:
                self.ends.pop(record["entryIndex"], None)
            if record["kind"] == REQUEST_RECORD and record["reason"] == DIGEST_REQUEST_REASON:
                self.mismatched.add(record["entryIndex"])

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "receiver":
            return
        failures = {record["entryIndex"]: record.get("errorCode") for record in journal_records(outputs, OUTCOME_RECORDED)}
        self.observe_records(journal_records(outputs))
        if required.get("outcome") == "working":
            self.keep(step_input["message"]["entryIndex"], step_input["message"]["reason"], failures)
        if required.get("entryState") == "open" and step_input["reason"] == MISMATCH:
            self.check_third_mismatch(step_input["entryIndex"], outputs, failures)
        if any(required.get(name) == "kept" for name in ANSWER_CHECKS) and failures.get(step_input["entryIndex"]) != self.kept_code:
            raise LedgerViolation(f"the answer of entry {step_input['entryIndex']} fails it with {failures.get(step_input['entryIndex'])} and the kept failure is {self.kept_code} (PROTOCOL.md 7.14, kept failure)")

    def keep(self, entry_index, error_code, failures):
        if entry_index in failures:
            raise LedgerViolation(f"entry {entry_index} fails while its file work is unanswered, and the failure is kept until the answer (PROTOCOL.md 7.14, kept failure)")
        self.settled.keep(entry_index, error_code)

    def check_third_mismatch(self, entry_index, outputs, failures):
        if sent(outputs, "chunkRejection"):
            return
        if self.work.has_file_work(entry_index):
            self.keep(entry_index, MISMATCH, failures)
        elif failures.get(entry_index) != MISMATCH:
            raise LedgerViolation(f"the third digestMismatch of entry {entry_index}, which has no unanswered file work, does not fail it")
