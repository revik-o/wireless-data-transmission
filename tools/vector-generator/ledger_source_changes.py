from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import MAXIMUM_SIZE_SUM, RESTARTED_RECORD, RESTARTS_BEFORE_UNAVAILABLE, SENDING_STATES


class SourceChanges(LedgerPart):
    def __init__(self, role_name, manifest, report, requests):
        self.role_name = role_name
        self.manifest = manifest
        self.report = report
        self.requests = requests

    def restart_requested(self, step_input):
        kind = step_input["kind"]
        if kind == "sourceInspected":
            return "sizeBytes" in step_input and self.requests.is_current_inspection(step_input)
        if step_input.get("reason") != "sourceChanged":
            return False
        return kind == "chunkReadFailed" or kind == "chunkHashed" and self.report.is_current_hash(step_input)

    def required(self, step_input, state):
        if self.role_name != "sender" or state not in SENDING_STATES or not self.restart_requested(step_input):
            return {}
        if self.manifest.restarts.get(step_input["entryIndex"], 0) >= RESTARTS_BEFORE_UNAVAILABLE:
            return {"restart": "unavailable"}
        return {"restart": "limit" if self.manifest.sum_with(step_input["entryIndex"], step_input["sizeBytes"]) > MAXIMUM_SIZE_SUM else "restarts"}

    def observe_outputs(self, step_input, outputs, required):
        outcome = required.get("restart")
        if outcome is None:
            return
        records = [record for output in outputs if output["kind"] == "commitJournal" for record in output["records"]]
        unavailable = any(output["kind"] == "sendControlMessage" and output["message"]["type"] == "entryUnavailable" for output in outputs)
        limited = any(record["kind"] == "transferEnded" and record.get("errorCode") == "limitExceeded" for record in records)
        restarted = any(record["kind"] == RESTARTED_RECORD for record in records)
        actual = [name for name, happened in (("unavailable", unavailable), ("limit", limited), ("restarts", restarted)) if happened]
        if actual != [outcome]:
            raise LedgerViolation(f"a source change that is {outcome} has the outputs of {actual}")
