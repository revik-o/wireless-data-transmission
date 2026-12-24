from protocol_constants import SAFE_INTEGER_MAXIMUM
from tests.field_state import CONTROL_STREAM_INDEX, FieldCheck, messages_of, records_of, traces_of

STREAM_MESSAGES = ("chunkAcknowledgementBatch", "chunkRejection")
FREE_SPACE_MARGIN_BYTES = 134217728
TERMINAL_TRACES = {"completed": "transferCompleted", "cancelled": "transferCancelled", "failed": "transferFailed"}
RESTART_MEMBERS = ("entryIndex", "restartCount", "sizeBytes", "modifiedAtEpochMilliseconds", "reason")
END_MEMBERS = ("entryIndex", "sizeBytes", "chunkCount", "entryDigest")
REPORTED_RANGES = (("completedEntryIndexRanges", "verified"), ("failedEntryIndexRanges", "failed"))


def members(value, names):
    return {name: value.get(name) for name in names}


def members_without(value, excluded):
    return {name: item for name, item in value.items() if name != excluded}


def index_ranges(indexes):
    ranges = []
    for index in sorted(indexes):
        if ranges and ranges[-1][1] + 1 == index:
            ranges[-1][1] = index
        else:
            ranges.append([index, index])
    return ranges


class SessionAndTraceChecks(FieldCheck):
    def start(self, step_input):
        self.commits = {}

    def output(self, step_input, output):
        if output["kind"] == "commitJournal":
            self.commits[output["commitIdentifier"]] = output["records"]
        if output["kind"] == "sendControlMessage":
            self.check_message(step_input, output["sessionIdentifier"], output["message"])
        if output["kind"] == "emitTrace":
            self.check_trace(step_input, output)

    def check_message(self, step_input, session, message):
        message_type = message["type"]
        self.report.require(f"{message_type} on a closed session", False, session in self.state.closed)
        if "transferIdentifier" in message:
            self.report.require(f"{message_type} transferIdentifier", self.state.configuration["transferIdentifier"], message["transferIdentifier"])
        if step_input["kind"] == "sessionOpened" and message_type == "error":
            self.report.require("error sessionIdentifier", step_input["sessionIdentifier"], session)
        elif message_type not in STREAM_MESSAGES:
            self.report.require(f"{message_type} sessionIdentifier", self.state.control_session, session)

    def check_trace(self, step_input, trace):
        event, kind = trace["event"], step_input["kind"]
        if "transferIdentifier" in trace:
            self.report.require(f"{event} trace transferIdentifier", self.state.configuration["transferIdentifier"], trace["transferIdentifier"])
        if event == "sessionClosed" and kind in ("sessionClosed", "connectFailed"):
            stream = step_input["streamIndex"] if kind == "connectFailed" else self.state.streams[step_input["sessionIdentifier"]]
            self.report.require("sessionClosed trace", (stream, step_input["reason"]), (trace["streamIndex"], trace["reason"]))
        if event in ("chunkSent", "chunkVerified") and kind == event:
            expected = (self.state.streams[step_input["sessionIdentifier"]], step_input["entryIndex"], step_input["chunkIndex"], step_input["chunkLength"])
            self.report.require(f"{event} trace", expected, (trace["streamIndex"], trace["entryIndex"], trace["chunkIndex"], trace["byteCount"]))
        if event == "chunkRejected" and "sessionIdentifier" in step_input:
            source = step_input.get("message", step_input)
            session = step_input["sessionIdentifier"]
            expected = (self.state.streams[session], source["entryIndex"], source["chunkIndex"], source["reason"])
            self.report.require("chunkRejected trace", expected, (trace["streamIndex"], trace["entryIndex"], trace["chunkIndex"], trace["reason"]))
        if event == "journalCommitted":
            chunks = sum(len(record.get("chunks", [])) for record in self.commits.get(step_input["commitIdentifier"], []))
            self.report.require("journalCommitted chunkCount", chunks, trace["chunkCount"])
        if event == "storageChecked":
            self.report.require("storageChecked availableBytes", step_input["availableBytes"], trace["availableBytes"])

    def after(self, step_input, outputs):
        rejections = messages_of(outputs, "chunkRejection") if "sessionIdentifier" in step_input else []
        for message in rejections:
            self.report.require("chunkRejection session and chunk", (step_input["sessionIdentifier"], step_input["entryIndex"], step_input["chunkIndex"], step_input["reason"]), (message["sessionIdentifier"], message["message"]["entryIndex"], message["message"]["chunkIndex"], message["message"]["reason"]))
        for output in traces_of(outputs, "manifestBatchSent"):
            entries = [(batch["message"]["entries"][0]["entryIndex"], len(batch["message"]["entries"])) for batch in messages_of(outputs, "manifestBatch")]
            self.report.require("manifestBatchSent trace", True, (output["entryIndex"], output["batchEntryCount"]) in entries)


class ManifestChecks(FieldCheck):
    def output(self, step_input, output):
        if output["kind"] == "listManifestEntries":
            following = max(self.state.sizes, default=-1) + 1
            if step_input.get("message", {}).get("type") == "resumeState":
                report = step_input["message"]
                done = {entry for first, last in [*report["completedEntryIndexRanges"], *report["failedEntryIndexRanges"]] for entry in range(first, min(last + 1, following))}
                following = next((entry for entry in range(following) if entry not in done and entry not in self.state.outcomes), following)
            self.report.require("listManifestEntries fromEntryIndex", following, output["fromEntryIndex"])
        if output.get("message", {}).get("type") == "manifestBatch":
            entries = output["message"]["entries"]
            self.report.require("manifestBatch entries", [members_without(self.state.listed[entry["entryIndex"]], "sourceReference") for entry in entries], entries)
            last = entries[-1]["entryIndex"] == max(self.state.sizes) if entries else True
            self.report.require("manifestBatch manifestComplete", self.state.complete and last, output["message"]["manifestComplete"])

    def before_outputs(self, step_input, outputs):
        self.next_expected = max(self.state.sizes, default=-1) + 1

    def after(self, step_input, outputs):
        message = step_input.get("message", {})
        for record in records_of(outputs, "manifestEntriesListed"):
            self.report.require("manifestEntriesListed record", (step_input["entries"], step_input["listingComplete"]), (record["entries"], record["listingComplete"]))
        if message.get("type") != "manifestBatch":
            return
        new = [entry for entry in message["entries"] if entry["entryIndex"] >= self.next_expected]
        for record in records_of(outputs, "manifestEntriesReceived"):
            self.report.require("manifestEntriesReceived record", (new, message["manifestComplete"]), (record["entries"], record["manifestComplete"]))
            self.report.require("createEntry entryIndex", [entry["entryIndex"] for entry in new], [output["entryIndex"] for output in outputs if output["kind"] == "createEntry"])
        for trace in traces_of(outputs, "manifestBatchReceived"):
            first = new[0]["entryIndex"] if new else self.next_expected
            self.report.require("manifestBatchReceived trace", (first, len(new)), (trace["entryIndex"], trace["batchEntryCount"]))


class DecisionChecks(FieldCheck):
    def decision_of(self, step_input):
        made = step_input["kind"] == "decisionMade"
        value = step_input["decision"] if made else "declined" if step_input["kind"] == "userCommand" else "accepted"
        if step_input["kind"] == "freeSpaceChecked" and step_input["availableBytes"] < self.state.offer["totalBytesEstimate"] + FREE_SPACE_MARGIN_BYTES:
            value = "insufficientStorage"
        trusted = made and step_input["trustSender"]
        streams = self.state.configuration["maximumParallelStreams"] if self.state.configuration["senderTrust"] != "unknown" or trusted else 1
        decision = {"type": "transferDecision", "transferIdentifier": self.state.configuration["transferIdentifier"], "decision": value, "trustSender": trusted, "maximumParallelStreams": streams}
        if value == "insufficientStorage":
            decision.update(requiredBytes=min(self.state.offer["totalBytesEstimate"] + FREE_SPACE_MARGIN_BYTES, SAFE_INTEGER_MAXIMUM), availableBytes=0 if self.state.configuration["senderTrust"] == "unknown" else step_input["availableBytes"])
        return decision

    def after(self, step_input, outputs):
        for record in records_of(outputs, "decisionSent"):
            made_by = self.pending if step_input["kind"] == "journalCommitted" else step_input
            self.report.require("decisionSent decision", self.decision_of(made_by), record["decision"])
        for record in records_of(outputs, "decisionReceived"):
            self.report.require("decisionReceived decision", step_input["message"], record["decision"])
        for record in [*records_of(outputs, "offerSent"), *records_of(outputs, "offerReceived")]:
            self.report.require("offer record", step_input["offer"], record["offer"])
        for output in [*messages_of(outputs, "transferDecision")]:
            self.report.require("transferDecision message", self.state.decision, output["message"])
        for output in messages_of(outputs, "transferOffer"):
            self.report.require("transferOffer message", self.state.offer, output["message"])
        for trace in [*traces_of(outputs, "decisionSent"), *traces_of(outputs, "decisionReceived")]:
            self.report.require("decision trace", (self.state.decision or step_input["message"])["decision"], trace["decision"])


def first_by_entry(elements):
    first = {}
    for element in elements:
        first.setdefault(element["entryIndex"], element)
    return first


class EntryChecks(FieldCheck):
    def start(self, step_input):
        records = step_input.get("records", [])
        self.digests = {record["entryIndex"]: record["entryDigest"] for record in records if record["kind"] == "entryEndRecorded"}
        self.ended = {}
        self.listed_outcomes = {}

    def before_outputs(self, step_input, outputs):
        if step_input["kind"] == "entryDigestComputed":
            self.digests[step_input["entryIndex"]] = step_input["entryDigest"]

    def after(self, step_input, outputs):
        message = step_input.get("message", {})
        arrived = first_by_entry(message["entries"]) if message.get("type") == "entryEndBatch" else {}
        for record in records_of(outputs, "entryEndRecorded"):
            if record["entryIndex"] in arrived:
                self.ended[record["entryIndex"]] = arrived[record["entryIndex"]]
            self.report.require("entryEndRecorded record", members(self.ended[record["entryIndex"]], END_MEMBERS), members(record, END_MEMBERS))
        for output in messages_of(outputs, "entryEndBatch"):
            for entry in output["message"]["entries"]:
                expected = (self.state.sizes[entry["entryIndex"]], self.state.chunk_count(entry["entryIndex"]), self.digests[entry["entryIndex"]])
                self.report.require("entryEndBatch entry", expected, (entry["sizeBytes"], entry["chunkCount"], entry["entryDigest"]))
        self.check_restarts(step_input, outputs, message)
        self.check_outcomes(step_input, outputs, message)

    def check_restarts(self, step_input, outputs, message):
        for record in records_of(outputs, "entryRestartApplied"):
            self.report.require("entryRestartApplied record", members(message, RESTART_MEMBERS), members(record, RESTART_MEMBERS))
        for record in records_of(outputs, "entryRestarted"):
            entry = record["entryIndex"]
            if "sizeBytes" in step_input:
                self.report.require("entryRestarted sizes", (step_input["sizeBytes"], step_input["modifiedAtEpochMilliseconds"]), (record["sizeBytes"], record["modifiedAtEpochMilliseconds"]))
            self.report.require("entryRestarted restartCount", self.state.restarts[entry], record["restartCount"])
        for record in records_of(outputs, "entryRestartConfirmed"):
            self.report.require("entryRestartConfirmed restartCount", self.state.restarts[record["entryIndex"]], record["restartCount"])
        for record in records_of(outputs, "entryRestartRequested"):
            self.report.require("entryRestartRequested restartCount", self.state.restarts.get(record["entryIndex"], 0), record["restartCount"])
        for output in messages_of(outputs, "entryRestartRequest"):
            sent = output["message"]
            request = self.state.restart_requests[sent["entryIndex"]]
            self.report.require("entryRestartRequest message", members(request, ("restartCount", "reason")), members(sent, ("restartCount", "reason")))
        for output in messages_of(outputs, "entryRestart"):
            entry = output["message"]["entryIndex"]
            expected = (self.state.restarts[entry], self.state.sizes[entry], self.state.listed[entry]["modifiedAtEpochMilliseconds"])
            self.report.require("entryRestart message", expected, (output["message"]["restartCount"], output["message"]["sizeBytes"], output["message"]["modifiedAtEpochMilliseconds"]))
        for record in records_of(outputs, "entryUnavailableSent"):
            sent = [members(output["message"], ("entryIndex", "reason")) for output in messages_of(outputs, "entryUnavailable")]
            self.report.require("entryUnavailable message and record", True, not sent or members(record, ("entryIndex", "reason")) in sent)
        for trace in traces_of(outputs, "entryRestarted"):
            entry = trace["entryIndex"]
            self.report.require("entryRestarted trace count", self.state.restarts.get(entry, 0), trace["restartCount"])

    def check_outcomes(self, step_input, outputs, message):
        completions = first_by_entry(message["entries"]) if message.get("type") == "entryCompletionBatch" else {}
        if message.get("type") == "resumeState":
            self.list_outcomes(message)
            completions = self.listed_outcomes
        for record in records_of(outputs, "entryOutcomeReceived"):
            self.report.require("entryOutcomeReceived record", members(completions[record["entryIndex"]], ("outcome", "errorCode")), members(record, ("outcome", "errorCode")))
        for record in records_of(outputs, "entryOutcomeRecorded"):
            if record["outcome"] == "verified":
                self.report.require("entryOutcomeRecorded path", (step_input.get("entryIndex"), step_input.get("savedRelativePath")), (record["entryIndex"], record.get("savedRelativePath")))
        for output in messages_of(outputs, "entryCompletionBatch"):
            for entry in output["message"]["entries"]:
                self.check_completion(entry)
        for trace in [*traces_of(outputs, "entryCompleted"), *traces_of(outputs, "entryFailed")]:
            outcome = self.state.outcomes.get(trace["entryIndex"], {})
            self.report.require("entry outcome trace", (outcome.get("outcome"), outcome.get("errorCode")), ("verified" if trace["event"] == "entryCompleted" else "failed", trace.get("errorCode")))


    def list_outcomes(self, message):
        for name, outcome in REPORTED_RANGES:
            for first, last in message[name]:
                self.listed_outcomes.update({index: {"outcome": outcome} for index in range(first, last + 1)})

    def check_completion(self, entry):
        record = self.state.outcomes[entry["entryIndex"]]
        self.report.require("entryCompletionBatch entry", members(record, ("outcome", "errorCode")), members(entry, ("outcome", "errorCode")))
        renamed = record.get("savedRelativePath") not in (None, self.state.paths[entry["entryIndex"]])
        if renamed or "savedRelativePath" in entry:
            self.report.require("entryCompletionBatch savedRelativePath", record.get("savedRelativePath"), entry.get("savedRelativePath"))


def with_reason(reasons, reason):
    return reasons if reason in reasons else [*reasons, reason]


def without_reason(reasons, reason):
    return [other for other in reasons if other != reason]


class PauseChecks(FieldCheck):
    def before_outputs(self, step_input, outputs):
        self.before = {side: list(reasons) for side, reasons in self.state.pauses.items()}

    def change_of(self, step_input, side):
        kind, message = step_input["kind"], step_input.get("message", {})
        current = self.before[side]
        if message.get("type") == "transferPause":
            return with_reason(current, message["reason"])
        if message.get("type") == "transferContinue":
            return []
        if kind == "userCommand":
            return with_reason(current, "userRequested") if step_input["command"] == "pause" else without_reason(current, "userRequested")
        if kind == "freeSpaceChecked":
            return without_reason(current, "insufficientStorage")
        if kind == "partialEntriesChecked":
            return without_reason(current, "storageUnavailable")
        if step_input.get("result") in ("insufficientStorage", "storageUnavailable"):
            return with_reason(current, step_input["result"])
        if step_input.get("reason") in ("insufficientStorage", "storageUnavailable"):
            return with_reason(current, step_input["reason"])
        return with_reason(current, "storageUnavailable")

    def after(self, step_input, outputs):
        for record in records_of(outputs, "pauseChanged"):
            side = record["pausedBy"]
            self.report.require(f"pauseChanged reasons of the {side}", self.change_of(step_input, side), record["reasons"])
        for trace in traces_of(outputs, "transferPaused"):
            self.report.require("transferPaused trace", True, trace["reason"] in self.state.pauses[trace["pausedBy"]])
        for trace in traces_of(outputs, "transferContinued"):
            side = trace["pausedBy"]
            self.report.require("transferContinued trace", True, any(reason not in self.state.pauses[side] for reason in self.before[side]))
        for output in messages_of(outputs, "transferPause"):
            own = self.state.pauses[self.state.role_name]
            self.report.require("transferPause newest own reason", own[-1:], [output["message"]["reason"]])


class CompletionTraceChecks(FieldCheck):
    def after(self, step_input, outputs):
        message = step_input.get("message", {})
        if message.get("type") != "transferCompleted":
            return
        for trace in traces_of(outputs, "transferCompleted"):
            expected = (message["verifiedEntryCount"], message["failedEntryCount"])
            self.report.require("transferCompleted trace counts", expected, (trace["verifiedEntryCount"], trace["failedEntryCount"]))


class ResumeChecks(FieldCheck):
    def start(self, step_input):
        records = step_input.get("records", [])
        self.committed = {record["entryIndex"]: record["restartCount"] for record in records if record["kind"] == "entryRestartApplied"}
        self.committed_outcomes = {record["entryIndex"]: record["outcome"] for record in records if record["kind"] == "entryOutcomeRecorded"}
        self.open, self.open_outcomes = {}, {}

    def before_outputs(self, step_input, outputs):
        if step_input["kind"] == "journalCommitted":
            restarts = self.open.pop(step_input["commitIdentifier"], {})
            outcomes = self.open_outcomes.pop(step_input["commitIdentifier"], {})
            if step_input["result"] == "committed":
                self.committed.update(restarts)
                self.committed_outcomes.update(outcomes)

    def output(self, step_input, output):
        if output["kind"] == "commitJournal":
            self.open[output["commitIdentifier"]] = {record["entryIndex"]: record["restartCount"] for record in output["records"] if record["kind"] == "entryRestartApplied"}
            self.open_outcomes[output["commitIdentifier"]] = {record["entryIndex"]: record["outcome"] for record in output["records"] if record["kind"] == "entryOutcomeRecorded"}

    def after(self, step_input, outputs):
        pages = messages_of(outputs, "resumeState")
        for output in pages:
            self.check_page(output["message"])
            self.report.require("resumeState resumeStateComplete", output is pages[-1], output["message"]["resumeStateComplete"])

    def check_page(self, message):
        outcomes = self.committed_outcomes
        self.report.require("resumeState manifestEntryCount", max(self.state.sizes, default=-1) + 1, message["manifestEntryCount"])
        for name, outcome in (("completedEntryIndexRanges", "verified"), ("failedEntryIndexRanges", "failed")):
            self.report.require(f"resumeState {name}", index_ranges(entry for entry, recorded in outcomes.items() if recorded == outcome), message[name])
        for partial in message["partialEntries"]:
            entry = partial["entryIndex"]
            self.report.require("resumeState partial entry has no outcome", False, entry in outcomes)
            self.report.require("resumeState restartCount", self.committed.get(entry, 0), partial["restartCount"])


class EndChecks(FieldCheck):
    def start(self, step_input):
        records = step_input.get("records", [])
        self.ended = next((record for record in records if record["kind"] == "transferEnded"), None)
        self.cancel_reason = next((record["reason"] for record in records if record["kind"] == "cancelRequested"), None)

    def cause(self, step_input):
        message = step_input.get("message", {})
        if step_input["kind"] == "userCommand" and step_input["command"] == "cancel":
            return "reason", step_input.get("reason")
        if message.get("type") == "transferCancel":
            return "reason", message["reason"]
        if message.get("type") == "error" and message["code"] != "cancelled":
            return "errorCode", message["code"]
        if message.get("type") == "transferDecision":
            return "errorCode", {"declined": "transferDeclined"}.get(message["decision"], message["decision"])
        return None

    def output(self, step_input, output):
        self.ended = next((record for record in output.get("records", []) if record["kind"] == "transferEnded"), self.ended)
        if output["kind"] == "transferEnded":
            self.report.require("transferEnded output", members(self.ended, ("outcome", "errorCode", "reason")), members(output, ("outcome", "errorCode", "reason")))

    def after(self, step_input, outputs):
        for record in records_of(outputs, "cancelRequested"):
            self.cancel_reason = record["reason"]
            if step_input["kind"] == "userCommand":
                self.report.require("cancelRequested reason", step_input.get("reason"), record["reason"])
        for record in records_of(outputs, "transferEnded"):
            self.check_record(step_input, record)
        for event in TERMINAL_TRACES.values():
            for trace in traces_of(outputs, event):
                self.check_terminal_trace(event, trace)
        for output in messages_of(outputs, "transferCancel"):
            expected = self.ended.get("reason") if self.ended else self.cancel_reason
            self.report.require("transferCancel reason", expected, output["message"]["reason"])
        for output in messages_of(outputs, "transferCompleted"):
            self.report.require("transferCompleted counts", self.counts(), tuple(output["message"][name] for name in ("verifiedEntryCount", "failedEntryCount", "receivedBytes")))

    def check_record(self, step_input, record):
        cause = self.cause(step_input)
        if cause and record["outcome"] != "completed" and record.get(cause[0]) is not None:
            self.report.require(f"transferEnded record {cause[0]}", cause[1], record[cause[0]])
        self.report.require("transferEnded record has an errorCode", record["outcome"] == "failed", "errorCode" in record)
        if self.state.role_name == "receiver" and self.state.decision:
            self.report.require("transferEnded record decision", self.state.decision["decision"], record.get("decision"))

    def counts(self):
        verified = [entry for entry, record in self.state.outcomes.items() if record["outcome"] == "verified"]
        return len(verified), len(self.state.outcomes) - len(verified), sum(self.state.sizes[entry] for entry in verified if self.state.kinds[entry] == "file")

    def check_terminal_trace(self, event, trace):
        self.report.require("terminal trace event", TERMINAL_TRACES[self.ended["outcome"]], event)
        for name in ("errorCode", "reason"):
            if name in trace:
                self.report.require(f"terminal trace {name}", self.ended.get(name), trace[name])
        if event == "transferCompleted" and self.state.role_name == "receiver":
            self.report.require("transferCompleted trace counts", self.counts()[:2], (trace["verifiedEntryCount"], trace["failedEntryCount"]))
