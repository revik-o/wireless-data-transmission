from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import ACKNOWLEDGEMENT, ACKNOWLEDGEMENT_STATES, CONNECTED_STATES, REJECTION, RESTART_REQUEST, SENDER, SENDING_STATES, UNAVAILABLE

COMPLETION = "entryCompletionBatch"
ENTRY_ENDS = "entryEndBatch"
ENTRY_STATES = {COMPLETION: ("sender", ACKNOWLEDGEMENT_STATES), RESTART_REQUEST: ("sender", SENDING_STATES), ENTRY_ENDS: ("receiver", CONNECTED_STATES), UNAVAILABLE: ("receiver", CONNECTED_STATES)}
END_MEMBERS = ("entryIndex", "sizeBytes", "chunkCount", "entryDigest")
COMPLETION_TRACES = {"verified": "entryCompleted", "failed": "entryFailed"}


def first_of_each_entry(elements):
    first = {}
    for element in elements:
        first.setdefault(element["entryIndex"], element)
    return list(first.values())


def members(item, names):
    return tuple(item.get(name) for name in names)


class MessageNames(LedgerPart):
    def __init__(self, role_name, chunks, done, report, manifest, outcomes, owed):
        self.role_name = role_name
        self.chunks = chunks
        self.done = done
        self.report = report
        self.manifest = manifest
        self.outcomes = outcomes
        self.owed = owed
        self.clear()

    def clear(self):
        self.message_type = None
        self.counted = None
        self.named = None

    def counts(self, message_type, entry_index):
        if message_type == COMPLETION:
            return self.report.told_of(entry_index) and entry_index not in self.done.outcomes()
        if message_type == RESTART_REQUEST:
            return self.report.told_of(entry_index)
        if message_type == ENTRY_ENDS:
            return entry_index in self.manifest.sizes and entry_index not in self.outcomes.recorded and entry_index not in self.owed.ends
        return entry_index in self.manifest.sizes

    def elements_of(self, step_input, state):
        if step_input["kind"] != "controlMessageReceived":
            return None
        message = step_input["message"]
        role_name, states = ENTRY_STATES.get(message["type"], (None, ()))
        if role_name != self.role_name or state not in states:
            return None
        return message["entries"] if "entries" in message else [message]

    def names_a_directory(self, step_input, state):
        elements = self.elements_of(step_input, state)
        if elements is None or step_input["message"]["type"] == COMPLETION:
            return False
        message_type = step_input["message"]["type"]
        return any(self.manifest.kinds.get(element["entryIndex"]) == "directory" and (message_type != RESTART_REQUEST or self.report.told_of(element["entryIndex"])) for element in elements)

    def counted_entries(self, step_input, state):
        elements = self.elements_of(step_input, state)
        if elements is None or self.names_a_directory(step_input, state):
            return None
        return [element for element in first_of_each_entry(elements) if self.counts(step_input["message"]["type"], element["entryIndex"])]

    def named_chunks(self, step_input, state):
        if self.role_name != SENDER or step_input["kind"] != "controlMessageReceived":
            return None
        message, session = step_input["message"], step_input["sessionIdentifier"]
        if message["type"] == ACKNOWLEDGEMENT and state in ACKNOWLEDGEMENT_STATES:
            return self.chunks.named_by(message, session)
        if message["type"] == REJECTION and state in SENDING_STATES:
            chunk = (message["entryIndex"], message["chunkIndex"])
            return [chunk] if chunk in self.chunks.unacknowledged_on(session) else []
        return None

    def required(self, step_input, state):
        required = {}
        for key, found in (("named", self.named_chunks(step_input, state)), ("counted", self.counted_entries(step_input, state))):
            if found is not None:
                required[key] = "some" if found else "none"
        if self.names_a_directory(step_input, state):
            required["counted"] = "directory"
        return required

    def observe_input(self, step_input, state_before, sessions):
        self.message_type = step_input.get("message", {}).get("type")
        self.counted = self.counted_entries(step_input, state_before)
        self.named = self.named_chunks(step_input, state_before) if self.message_type == ACKNOWLEDGEMENT else None

    def observe_outputs(self, step_input, outputs, required):
        records = [record for output in outputs if output["kind"] == "commitJournal" for record in output["records"]]
        if self.named is not None:
            self.check_acknowledged(outputs, records)
        if self.counted is not None and self.message_type == COMPLETION:
            self.check_completions(outputs, records)
        ends_the_transfer = any(record["kind"] == "transferEnded" for record in records)
        if self.counted is not None and self.message_type == ENTRY_ENDS and not ends_the_transfer:
            self.check_entry_ends(outputs, records)

    def check_acknowledged(self, outputs, records):
        traced = [(output["entryIndex"], output["chunkIndex"]) for output in outputs if output["kind"] == "emitTrace" and output["event"] == "chunkAcknowledged"]
        recorded = [(chunk["entryIndex"], chunk["chunkIndex"]) for record in records if record["kind"] == "chunksAcknowledged" for chunk in record["chunks"]]
        if traced != self.named or recorded != self.named:
            raise LedgerViolation(f"the acknowledgement traces {traced} and records {recorded}, and the chunks unacknowledged on its stream that it names are {self.named}")

    def check_completions(self, outputs, records):
        recorded = [members(record, ("entryIndex", "outcome", "errorCode")) for record in records if record["kind"] == "entryOutcomeReceived"]
        expected = [members(element, ("entryIndex", "outcome", "errorCode")) for element in self.counted]
        if recorded != expected:
            raise LedgerViolation(f"entryCompletionBatch journals the outcomes {recorded} and the elements that count are {expected} (PROTOCOL.md 7.14, names in messages)")
        traced = [(output["event"], output["entryIndex"]) for output in outputs if output["kind"] == "emitTrace" and output["event"] in COMPLETION_TRACES.values()]
        if traced != [(COMPLETION_TRACES[element["outcome"]], element["entryIndex"]) for element in self.counted]:
            raise LedgerViolation(f"entryCompletionBatch traces {traced} and the elements that count are {expected} (PROTOCOL.md 7.14, names in messages)")

    def check_entry_ends(self, outputs, records):
        recorded = [members(record, END_MEMBERS) for record in records if record["kind"] == "entryEndRecorded"]
        expected = [members(element, END_MEMBERS) for element in self.counted]
        traced = [output["entryIndex"] for output in outputs if output["kind"] == "emitTrace" and output["event"] == "entryEnded"]
        if recorded != expected or traced != [element["entryIndex"] for element in self.counted]:
            raise LedgerViolation(f"entryEndBatch records {recorded} and traces the entries {traced}, and the elements that count are {expected} (PROTOCOL.md 7.14, names in messages)")
