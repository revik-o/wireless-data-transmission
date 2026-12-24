from message_bases import DIGEST, variant, MISSING
from reliability_builder import CONTROL, SequenceBuilder, ended, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, OFFER, SECOND_ENTRY, decision, error_message, entry_ends, insufficient_storage_decision, manifest_batch, pause, simple
from protocol_constants import FREE_SPACE_RESERVE_BYTES

RECEIVER_CONFIGURATION = {"maximumParallelStreams": 4, "peerMaximumParallelStreams": 4, "senderTrust": "pairing", "automaticAccept": True, "retentionMilliseconds": 900000}
OFFER_WITHOUT_TOTAL = variant("transferOffer", {"totalBytesEstimate": MISSING})
RESERVE_BYTES = FREE_SPACE_RESERVE_BYTES
DECIDED = ("deciding", "receiving")


def receiver_builder(identifier, title, **configuration):
    return SequenceBuilder(identifier, "receiver", title, {**RECEIVER_CONFIGURATION, **configuration})


def committed(builder, commit_identifier, state, outputs=(), **step_options):
    return builder.step("journalCommitted", state, [trace("journalCommitted", chunkCount=0), *outputs], commitIdentifier=commit_identifier, result="committed", **step_options)


def retention_started(remaining_milliseconds=900000):
    return [start_timer("retention", remaining_milliseconds, "uptime"), start_timer("retentionPersist", 60000, "uptime")]


def accepted_decision(streams=4, trust_sender=False):
    return decision("accepted", streams, trust_sender)


def accept_automatically(builder, offer=OFFER_WITHOUT_TOTAL, streams=4):
    first, second = builder.commit(record("offerReceived", offer=offer)), None
    second = builder.commit(record("decisionSent", decision=accepted_decision(streams)))
    builder.step("started", "deciding", [first, trace("offerReceived"), second], via="without", records=[], offer=offer, sessionIdentifier=CONTROL)
    committed(builder, 1, "deciding")
    committed(builder, 2, "receiving", [send(accepted_decision(streams)), trace("decisionSent", decision="accepted")])
    return builder


def receive_manifest(builder, entries=(FIRST_ENTRY, SECOND_ENTRY), complete=True):
    outputs = [builder.commit(record("manifestEntriesReceived", entries=list(entries), manifestComplete=complete)), trace("manifestBatchReceived", entryIndex=entries[0]["entryIndex"], batchEntryCount=len(entries))]
    outputs += [plain("createEntry", entryIndex=entry["entryIndex"]) for entry in entries]
    builder.message(manifest_batch(entries, complete), "receiving", outputs, via="otherwise")
    committed(builder, builder.commits, "receiving")
    for entry in entries:
        builder.step("entryCreated", "receiving", [], entryIndex=entry["entryIndex"], result="created", via="a file")
    return builder


def verified_chunk(builder, entry_index, session=CONTROL, stream_index=0, length=2048, first_in_batch=True):
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=session, entryIndex=entry_index, chunkIndex=0, disposition="write")], sessionIdentifier=session, entryIndex=entry_index, chunkIndex=0)
    timer = [start_timer(f"acknowledgementBatch{stream_index}", 250)] if first_in_batch else []
    builder.step("chunkVerified", "receiving", [trace("chunkVerified", entryIndex=entry_index, chunkIndex=0, streamIndex=stream_index, byteCount=length), *timer], sessionIdentifier=session, entryIndex=entry_index, chunkIndex=0, chunkLength=length, chunkDigest=DIGEST)
    return builder


def durability_order():
    builder = accept_automatically(receiver_builder("receiver-durability-order", "A chunk is flushed, then journaled, then acknowledged, in that order, and the entry digest follows the acknowledgement"))
    receive_manifest(builder)
    verified_chunk(builder, 0)
    builder.step("timerFired", "receiving", [builder.flush(0)], timerName="acknowledgementBatch0")
    builder.step("filesFlushed", "receiving", [builder.commit(record("chunksVerified", chunks=[{"entryIndex": 0, "chunkIndex": 0, "chunkDigest": DIGEST}]))], flushIdentifier=1, result="flushed")
    builder.step("journalCommitted", "receiving", [
        trace("journalCommitted", chunkCount=1), send(simple("chunkAcknowledgementBatch", acknowledgements=[{"entryIndex": 0, "chunkIndexRanges": [[0, 0]]}])), trace("chunkAcknowledged", entryIndex=0, chunkIndex=0, streamIndex=0, byteCount=2048)],
        commitIdentifier=builder.commits, result="committed")
    return [builder]


def decision_cases():
    cases = []
    for identifier, title, trust_sender, streams, configuration in (
        ("receiver-decision-unknown-sender-one-stream", "An unknown sender whose user accepts without trust gets one stream", False, 1, {"senderTrust": "unknown", "automaticAccept": False}),
        ("receiver-decision-unknown-sender-trusted-four-streams", "An unknown sender whose user chose Trust this device gets four streams", True, 4, {"senderTrust": "unknown", "automaticAccept": False}),
        ("receiver-decision-paired-sender-four-streams", "A paired sender whose user accepts gets four streams without trust", False, 4, {"senderTrust": "pairing", "automaticAccept": False}),
    ):
        builder = receiver_builder(identifier, title, **configuration)
        builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=OFFER)), trace("offerReceived"), plain("checkFreeSpace")], records=[], offer=OFFER, sessionIdentifier=CONTROL)
        builder.step("freeSpaceChecked", "deciding", [plain("requestDecision")], availableBytes=10**12, via="otherwise")
        sent = decision("accepted", streams, trust_sender)
        builder.step("decisionMade", "deciding", [builder.commit(record("decisionSent", decision=sent))], decision="accepted", trustSender=trust_sender)
        committed(builder, 1, "deciding")
        committed(builder, 2, "receiving", [send(sent), trace("decisionSent", decision="accepted")])
        cases.append(builder)
    return cases


def automatic_accept_with_estimate():
    builder = receiver_builder("receiver-decision-automatic-accept-after-free-space-check", "A paired sender with automatic accept: the free space check comes first, then the decision without asking")
    builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=OFFER)), trace("offerReceived"), plain("checkFreeSpace")], records=[], offer=OFFER, sessionIdentifier=CONTROL)
    sent = accepted_decision()
    builder.step("freeSpaceChecked", "deciding", [builder.commit(record("decisionSent", decision=sent))], availableBytes=10**12, via="automaticAccept")
    committed(builder, 1, "deciding")
    committed(builder, 2, "receiving", [send(sent), trace("decisionSent", decision="accepted")])
    return [accept_automatically(receiver_builder("receiver-decision-automatic-accept", "A paired sender with automatic accept and no size estimate is accepted at once")), builder]


def refused_decisions():
    cases = []
    for identifier, title, how in (
        ("receiver-decision-declined-by-user", "The user declines: both sides fail with transferDeclined", "declined"),
        ("receiver-decision-busy-by-policy", "The driver answers busy: failed with busy", "busy"),
        ("receiver-cancel-while-deciding", "A cancel while deciding is a decline", "cancel"),
    ):
        builder = receiver_builder(identifier, title, senderTrust="unknown", automaticAccept=False)
        builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=OFFER_WITHOUT_TOTAL)), trace("offerReceived"), plain("requestDecision")], records=[], offer=OFFER_WITHOUT_TOTAL, sessionIdentifier=CONTROL, via="otherwise")
        name, code = ("busy", "busy") if how == "busy" else ("declined", "transferDeclined")
        sent = decision(name, 1)
        outputs = [builder.commit(record("decisionSent", decision=sent), record("transferEnded", outcome="failed", errorCode=code, decision=name))]
        if how == "cancel":
            builder.step("userCommand", "deciding", outputs, command="cancel", reason="userRequested")
        else:
            builder.step("decisionMade", "deciding", outputs, decision=name, trustSender=False)
        committed(builder, 1, "deciding")
        committed(builder, 2, "failed", [send(sent), trace("decisionSent", decision=name), trace("transferFailed", errorCode=code), ended("failed", code)])
        cases.append(builder)
    return cases


def insufficient_storage():
    builder = receiver_builder("receiver-decision-insufficient-storage", "Free space below the total plus the 128 MiB reserve: insufficientStorage with both byte fields, failed on both sides", senderTrust="unknown", automaticAccept=False)
    builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=OFFER)), trace("offerReceived"), plain("checkFreeSpace")], records=[], offer=OFFER, sessionIdentifier=CONTROL)
    sent = insufficient_storage_decision(6144 + RESERVE_BYTES, 1000)
    builder.step("freeSpaceChecked", "deciding", [builder.commit(record("decisionSent", decision=sent), record("transferEnded", outcome="failed", errorCode="insufficientStorage", decision="insufficientStorage"))], availableBytes=1000, via="below")
    committed(builder, 1, "deciding")
    committed(builder, 2, "failed", [send(sent), trace("decisionSent", decision="insufficientStorage"), trace("transferFailed", errorCode="insufficientStorage"), ended("failed", "insufficientStorage")])
    return [builder]


def repeated_offer_and_default():
    builder = receiver_builder("receiver-repeated-offer-and-default-reactions", "A repeated offer while deciding and after the decision, a message that needs an accepted transfer while deciding, and a message in flight after the state changed", senderTrust="unknown", automaticAccept=False)
    builder.step("started", "deciding", [builder.commit(record("offerReceived", offer=OFFER_WITHOUT_TOTAL)), trace("offerReceived"), plain("requestDecision")], records=[], offer=OFFER_WITHOUT_TOTAL, sessionIdentifier=CONTROL, via="otherwise")
    builder.message(OFFER_WITHOUT_TOTAL, "deciding", [])
    for message in (manifest_batch([FIRST_ENTRY]), entry_ends((0, 2048)), simple("entryUnavailable", entryIndex=0, reason="sourceDeleted"), pause(), simple("transferContinue"), simple("transferResumeRequest")):
        builder.message(message, "deciding", [send(error_message("unexpectedMessage", False))])
    builder.message(simple("entryRestart"), "deciding", [send(error_message("unexpectedMessage", False))])
    sent = decision("accepted", 1)
    builder.step("decisionMade", "deciding", [builder.commit(record("decisionSent", decision=sent))], decision="accepted", trustSender=False)
    committed(builder, 1, "deciding")
    committed(builder, 2, "receiving", [send(sent), trace("decisionSent", decision="accepted")])
    builder.message(OFFER_WITHOUT_TOTAL, "receiving", [send(sent)])
    builder.message(simple("transferContinue"), "receiving", [])
    return [builder]


def receiver_builders():
    return [*durability_order(), *decision_cases(), *automatic_accept_with_estimate(), *refused_decisions(), *insufficient_storage(), *repeated_offer_and_default()]
