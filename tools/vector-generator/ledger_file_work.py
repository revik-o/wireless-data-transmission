from ledger_part import LedgerPart, LedgerViolation

REQUESTS = ("createEntry", "computeEntryDigest", "publishEntry", "inspectSource", "hashChunk")
ANSWERS = {"entryCreated": "createEntry", "entryDigestComputed": "computeEntryDigest", "entryPublished": "publishEntry", "sourceInspected": "inspectSource", "chunkHashed": "hashChunk"}
RECEIVER_WORK = ("createEntry", "computeEntryDigest", "publishEntry")
CONTENT_REQUESTS = ("createEntry", "computeEntryDigest")
OVERTAKING_RECORDS = {"entryRestarted": ("computeEntryDigest", "inspectSource", "hashChunk"), "entryRestartApplied": CONTENT_REQUESTS, "entryProgressLost": CONTENT_REQUESTS}


def request_key(kind, item):
    return kind, item["entryIndex"], item.get("chunkIndex")


class FileWork(LedgerPart):
    def __init__(self):
        self.unanswered = {}

    def answer_key(self, step_input):
        kind = ANSWERS.get(step_input["kind"])
        return None if kind is None else request_key(kind, step_input)

    def is_unanswered(self, kind, entry_index, chunk_index=None):
        return (kind, entry_index, chunk_index) in self.unanswered

    def is_overtaken(self, step_input):
        return self.unanswered.get(self.answer_key(step_input), False)

    def has_file_work(self, entry_index):
        return any(self.is_unanswered(kind, entry_index) for kind in RECEIVER_WORK)

    def overtake(self, entry_index, kinds):
        for key in self.unanswered:
            if key[0] in kinds and key[1] == entry_index:
                self.unanswered[key] = True

    def observe_input(self, step_input, state_before, sessions):
        if step_input["kind"] == "started":
            self.unanswered = {}
        key = self.answer_key(step_input)
        if key is not None and self.unanswered.pop(key, None) is None:
            raise LedgerViolation(f"{step_input['kind']} answers no unanswered {key[0]} of entry {key[1]}, and the driver answers each output exactly once (PROTOCOL.md 7.14 rule 6)")

    def observe_outputs(self, step_input, outputs, required):
        for output in outputs:
            if output["kind"] in REQUESTS:
                key = request_key(output["kind"], output)
                if key in self.unanswered:
                    raise LedgerViolation(f"{output['kind']} of entry {key[1]} is written while an earlier one is unanswered (PROTOCOL.md 7.14, one at a time)")
                self.unanswered[key] = False
            for record in output.get("records", []):
                if record["kind"] in OVERTAKING_RECORDS:
                    self.overtake(record["entryIndex"], OVERTAKING_RECORDS[record["kind"]])
