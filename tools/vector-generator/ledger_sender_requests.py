from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import RESTARTED_RECORD, RESTARTS_BEFORE_UNAVAILABLE, RESTART_REQUEST, SENDING_STATES, UNAVAILABLE

ENDING_RECORDS = ("entryOutcomeReceived", "entryUnavailableSent")


class SenderRequests(LedgerPart):
    def __init__(self, role_name, manifest, done, report, work):
        self.role_name = role_name
        self.manifest = manifest
        self.done = done
        self.report = report
        self.work = work
        self.kept = {}

    def is_current_inspection(self, step_input):
        return step_input["entryIndex"] in self.kept and not self.work.is_overtaken(step_input)

    def case_of_a_request(self, message):
        entry_index = message["entryIndex"]
        own_count = self.manifest.restarts.get(entry_index, 0)
        if self.done.is_done(entry_index) or message["restartCount"] != own_count:
            return "ignored"
        if own_count >= RESTARTS_BEFORE_UNAVAILABLE:
            return "limit"
        return "inspecting" if self.work.is_unanswered("inspectSource", entry_index) else "inspect"

    def case_of_an_inspection(self, step_input):
        if step_input["entryIndex"] not in self.kept:
            return "unkept"
        return "overtaken" if self.work.is_overtaken(step_input) else "current"

    def case_of_a_digest(self, step_input):
        if self.done.is_done(step_input["entryIndex"]):
            return "done"
        return "overtaken" if self.work.is_overtaken(step_input) else "current"

    def required(self, step_input, state):
        if self.role_name != "sender" or state not in SENDING_STATES:
            return {}
        if step_input["kind"] == "sourceInspected":
            return {"inspection": self.case_of_an_inspection(step_input)}
        if step_input["kind"] == "entryDigestComputed":
            return {"answer": self.case_of_a_digest(step_input)}
        message = step_input.get("message", {})
        if message.get("type") != RESTART_REQUEST or not self.report.told_of(message["entryIndex"]) or self.manifest.kinds.get(message["entryIndex"]) == "directory":
            return {}
        return {"request": self.case_of_a_request(message)}

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.kept = {}

    def observe_outputs(self, step_input, outputs, required):
        if self.role_name != "sender":
            return
        if required.get("request") in ("inspect", "inspecting"):
            self.kept[step_input["message"]["entryIndex"]] = step_input["message"]["reason"]
        for output in outputs:
            for record in output.get("records", []):
                self.observe_record(step_input, record, required)
            if output["kind"] == "sendControlMessage" and output["message"]["type"] == UNAVAILABLE:
                self.kept.pop(output["message"]["entryIndex"], None)

    def observe_record(self, step_input, record, required):
        if record["kind"] == RESTARTED_RECORD:
            reason = self.kept.pop(record["entryIndex"], None)
            if required.get("inspection") == "current" and record["reason"] != reason:
                raise LedgerViolation(f"the entry restarts with the reason {record['reason']} and the kept request has {reason} (PROTOCOL.md 7.14 sourceInspected)")
        if record["kind"] in ENDING_RECORDS:
            self.kept.pop(record["entryIndex"], None)

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "sender" or step_input["kind"] != "sourceInspected" or state_after not in SENDING_STATES:
            return
        entry_index = step_input["entryIndex"]
        if entry_index in self.kept and not self.work.is_unanswered("inspectSource", entry_index):
            raise LedgerViolation(f"a wait stays open: entry {entry_index} has a kept restart request and no inspectSource (PROTOCOL.md 7.14 rule 6)")
