import copy
import hashlib

MISSING = object()
TRANSFER_IDENTIFIER = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"
OTHER_IDENTIFIER = "a3f5c1d2-7e8b-4a9c-8d0e-2f3a4b5c6d7e"
FINGERPRINT = hashlib.sha256(b"WDT vector fingerprint").hexdigest()
DIGEST = hashlib.sha256(b"WDT vector digest").hexdigest()
SAS_COMMITMENT = hashlib.sha256(b"WDT vector commitment").hexdigest()
INITIATOR_NONCE = hashlib.sha256(b"WDT vector initiator nonce").hexdigest()
RESPONDER_NONCE = hashlib.sha256(b"WDT vector responder nonce").hexdigest()
PAIRING_TOKEN = "JBSWY3DPEHPK3PXPJBSWY3DPEE"
TOKEN_ENDINGS = "AEIMQUY4"
EPOCH_MILLISECONDS = 1766400000000


def file_item(item_index, display_name="photo.jpg", size_bytes=2048):
    return {"itemIndex": item_index, "displayName": display_name, "itemKind": "file", "sizeBytes": size_bytes}


def manifest_entry(entry_index, item_index=0, relative_path="photo.jpg", entry_kind="file", size_bytes=2048):
    return {
        "entryIndex": entry_index,
        "itemIndex": item_index,
        "relativePath": relative_path,
        "entryKind": entry_kind,
        "sizeBytes": size_bytes,
        "modifiedAtEpochMilliseconds": EPOCH_MILLISECONDS,
    }


def chunk_range_entry(entry_index, chunk_ranges):
    return {"entryIndex": entry_index, "chunkIndexRanges": chunk_ranges}


def entry_end(entry_index, size_bytes=0, chunk_count=1):
    return {"entryIndex": entry_index, "sizeBytes": size_bytes, "chunkCount": chunk_count, "entryDigest": DIGEST}


def partial_entry(entry_index, restart_count=0, chunk_ranges=()):
    return {"entryIndex": entry_index, "restartCount": restart_count, "verifiedChunkIndexRanges": [list(pair) for pair in chunk_ranges]}


def device_hello(maximum_parallel_streams=4):
    return {
        "type": "deviceHello",
        "deviceName": "Vector Laptop",
        "deviceKind": "laptop",
        "platform": "linux",
        "operatingSystemVersion": "Debian 13",
        "applicationVersion": "2.0.0",
        "protocolVersion": 1,
        "capabilities": ["transfer", "clipboard", "presence", "callEvents"],
        "maximumParallelStreams": maximum_parallel_streams,
    }


def identified(type_name, **members):
    return {"type": type_name, "transferIdentifier": TRANSFER_IDENTIFIER, **members}


MESSAGE_BASES = {
    "error": {"type": "error", "code": "unexpectedMessage"},
    "deviceHello": device_hello(),
    "pairingRequest": {"type": "pairingRequest"},
    "sasCommitment": {"type": "sasCommitment", "commitment": SAS_COMMITMENT},
    "sasNonce": {"type": "sasNonce", "initiatorNonce": INITIATOR_NONCE},
    "sasReveal": {"type": "sasReveal", "responderNonce": RESPONDER_NONCE},
    "pairingConfirmation": {"type": "pairingConfirmation", "sasConfirmed": True},
    "pairingResult": {"type": "pairingResult", "trusted": True},
    "transferOffer": identified(
        "transferOffer",
        title="Holiday photos",
        itemCount=2,
        items=[file_item(0, "a.jpg", 2048), file_item(1, "b.jpg", 4096)],
        totalBytesEstimate=6144,
        totalEntryCountEstimate=2,
        manifestStreaming=False,
        clipboardContentKind="none",
        sentAtEpochMilliseconds=EPOCH_MILLISECONDS,
    ),
    "transferDecision": identified("transferDecision", decision="accepted", trustSender=False, maximumParallelStreams=1),
    "manifestBatch": identified("manifestBatch", entries=[manifest_entry(0)], manifestComplete=True),
    "chunkAcknowledgementBatch": identified("chunkAcknowledgementBatch", acknowledgements=[chunk_range_entry(0, [[0, 3]])]),
    "chunkRejection": identified("chunkRejection", entryIndex=0, chunkIndex=2, reason="digestMismatch"),
    "entryEndBatch": identified("entryEndBatch", entries=[entry_end(0, 2048, 1)]),
    "entryCompletionBatch": identified("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "verified"}]),
    "entryRestart": identified(
        "entryRestart", entryIndex=0, reason="sourceChanged", restartCount=1, sizeBytes=4096, modifiedAtEpochMilliseconds=EPOCH_MILLISECONDS
    ),
    "entryRestartRequest": identified("entryRestartRequest", entryIndex=0, reason="entryDigestMismatch", restartCount=0),
    "entryUnavailable": identified("entryUnavailable", entryIndex=0, reason="sourceDeleted"),
    "transferPause": identified("transferPause", reason="userRequested"),
    "transferContinue": identified("transferContinue"),
    "transferResumeRequest": identified("transferResumeRequest"),
    "resumeState": identified(
        "resumeState",
        manifestEntryCount=5,
        completedEntryIndexRanges=[[0, 1]],
        failedEntryIndexRanges=[],
        partialEntries=[partial_entry(2, 0, [(0, 1)])],
        resumeStateComplete=True,
    ),
    "transferCancel": identified("transferCancel", reason="userRequested"),
    "transferCompleted": identified("transferCompleted", verifiedEntryCount=2, failedEntryCount=0, receivedBytes=6144),
    "clipboardItem": {
        "type": "clipboardItem",
        "clipboardItemIdentifier": OTHER_IDENTIFIER,
        "contentKind": "text",
        "createdAtEpochMilliseconds": EPOCH_MILLISECONDS,
        "sourceDeviceName": "Vector Phone",
        "text": "copied text",
    },
    "clipboardFilesRequest": {"type": "clipboardFilesRequest", "clipboardItemIdentifier": OTHER_IDENTIFIER, "transferIdentifier": TRANSFER_IDENTIFIER},
    "presenceStatus": {"type": "presenceStatus", "visibility": "everyone"},
    "callStateChanged": {
        "type": "callStateChanged",
        "callIdentifier": OTHER_IDENTIFIER,
        "callState": "ringing",
        "phoneNumber": "+15551230100",
        "contactDisplayName": "Vector Contact",
        "contactPhotoJpegBase64": "AAAA",
        "startedAtEpochMilliseconds": EPOCH_MILLISECONDS,
    },
    "callCommand": {"type": "callCommand", "callIdentifier": OTHER_IDENTIFIER, "command": "answer"},
    "callCommandResult": {"type": "callCommandResult", "callIdentifier": OTHER_IDENTIFIER, "command": "answer", "outcome": "done"},
    "phoneAlertState": {"type": "phoneAlertState", "callEventsShared": True, "messageEventsShared": True, "callCommandsAllowed": ["answer", "decline"]},
    "phoneAlertSubscription": {"type": "phoneAlertSubscription", "enabled": True},
    "phoneMessage": {
        "type": "phoneMessage",
        "messageIdentifier": OTHER_IDENTIFIER,
        "senderAddress": "+15551230100",
        "messageText": "hello",
        "textTruncated": False,
        "receivedAtEpochMilliseconds": EPOCH_MILLISECONDS,
    },
    "phoneAlertAcknowledgement": {"type": "phoneAlertAcknowledgement", "alertIdentifier": OTHER_IDENTIFIER},
    "capabilitiesUpdate": {"type": "capabilitiesUpdate", "capabilities": ["transfer", "clipboard"]},
}


def apply_changes(message, changes):
    result = copy.deepcopy(message)
    for dotted_path, value in changes.items():
        steps = [int(step) if step.isdigit() else step for step in dotted_path.split(".")]
        container = result
        for step in steps[:-1]:
            container = container[step]
        if value is MISSING:
            container.pop(steps[-1], None)
        else:
            container[steps[-1]] = value
    return result


def variant(type_name, changes=None):
    return apply_changes(MESSAGE_BASES[type_name], changes or {})
