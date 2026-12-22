from message_bases import OTHER_IDENTIFIER, TRANSFER_IDENTIFIER, file_item, variant
from protocol_constants import CONTROL_JSON_MAXIMUM_BYTES, FILES_CLIPBOARD_MAXIMUM_ENTRIES
from scenario_builder import Scenario, peer_identity

REQUESTER = "requester"
SOURCE_SETTINGS = {"clipboardSync": True, "syncCopiedFiles": True}
SECOND_REQUEST_IDENTIFIER = "b4c6d2e3-8f9c-4bad-9e1f-3a4b5c6d7e8f"
OTHER_REQUESTER_IDENTIFIER = "c5d7e3f4-9a0d-4cbe-8f2a-4b5c6d7e8f9a"
REQUEST_TIMEOUT_MILLISECONDS = 30000
FILES_PER_MINUTE = 10


def source_setup(**changes):
    settings = {**SOURCE_SETTINGS, **changes.pop("settings", {})}
    return {"visibility": "everyone", "trustStore": [{"peer": REQUESTER, "source": "pairing"}], "peers": [peer_identity(REQUESTER)], "settings": settings, "clipboardHistory": [{"clipboardItemIdentifier": OTHER_IDENTIFIER, "contentKind": "files", "topLevelItemCount": 2, "totalBytes": 4096, "locationsAvailable": True}], **changes}


def files_request(transfer_identifier=TRANSFER_IDENTIFIER, item=OTHER_IDENTIFIER):
    return {"type": "clipboardFilesRequest", "clipboardItemIdentifier": item, "transferIdentifier": transfer_identifier}


def request_scenario(identifier, name, expected_reason, transfer_identifier=TRANSFER_IDENTIFIER, item=OTHER_IDENTIFIER, **setup_changes):
    scenario = Scenario(identifier, name, source_setup(**setup_changes))
    scenario.connect(REQUESTER, "presence")
    scenario.send(REQUESTER, files_request(transfer_identifier, item))
    scenario.expect_message(REQUESTER, variant("transferCancel", {"transferIdentifier": transfer_identifier, "reason": expected_reason}))
    return scenario


def source_checks():
    unknown_item = request_scenario("clipboard-request-item-not-in-history", "A request for an item that is not in the clipboard history is cancelled with clipboardItemUnavailable", "clipboardItemUnavailable", item="d6e8f4a5-0b1e-4dcf-9a3b-5c6d7e8f9a0b")
    unpaired = request_scenario("clipboard-request-requester-not-paired", "A requester that is trusted only from an incoming offer is cancelled with clipboardItemUnavailable", "clipboardItemUnavailable", trustStore=[{"peer": REQUESTER, "source": "incomingOffer"}])
    unpaired.steps[0] = {"peer": {"name": REQUESTER, "action": "connect", "connectionPurpose": "control"}}
    sync_off = request_scenario("clipboard-request-sync-off", "Clipboard sync turned off: clipboardSyncDisabled", "clipboardSyncDisabled", settings={"clipboardSync": False})
    files_off = request_scenario("clipboard-request-sync-copied-files-off", "The setting Sync copied files turned off: clipboardSyncDisabled", "clipboardSyncDisabled", settings={"syncCopiedFiles": False})
    gone = Scenario("clipboard-request-location-gone", "A copied location that was deleted: clipboardItemUnavailable", source_setup())
    gone.local("deleteCopiedLocation", clipboardItemIdentifier=OTHER_IDENTIFIER, itemIndex=0)
    gone.connect(REQUESTER, "presence").send(REQUESTER, files_request())
    gone.expect_message(REQUESTER, variant("transferCancel", {"transferIdentifier": TRANSFER_IDENTIFIER, "reason": "clipboardItemUnavailable"}))
    too_many = request_scenario("clipboard-request-over-the-files-limit", "A walk that passes the 10,000 entries of the files limit: limitExceeded", "limitExceeded", clipboardHistory=[{"clipboardItemIdentifier": OTHER_IDENTIFIER, "contentKind": "files", "topLevelItemCount": 1, "walkEntryCount": FILES_CLIPBOARD_MAXIMUM_ENTRIES + 1, "locationsAvailable": True}])
    return [unknown_item, unpaired, sync_off, files_off, gone, too_many]


def request_flow():
    superseded = Scenario("clipboard-second-request-supersedes-the-first", "A newer request from the same requester stops the running walk: the first request gets transferCancel superseded", source_setup(clipboardHistory=[{"clipboardItemIdentifier": OTHER_IDENTIFIER, "contentKind": "files", "topLevelItemCount": 1, "walkDurationMilliseconds": 5000, "locationsAvailable": True}]))
    superseded.connect(REQUESTER, "presence")
    superseded.send(REQUESTER, files_request())
    superseded.send(REQUESTER, files_request(SECOND_REQUEST_IDENTIFIER))
    superseded.expect_message(REQUESTER, variant("transferCancel", {"transferIdentifier": TRANSFER_IDENTIFIER, "reason": "superseded"}))
    limited = Scenario("clipboard-eleventh-request-in-a-minute-is-ignored", "The 11th request within one minute gets no answer", source_setup(settings={"clipboardSync": False}), test_clock=True)
    limited.connect(REQUESTER, "presence")
    limited.local("setSettings", clipboardSync=True)
    for number in range(FILES_PER_MINUTE + 1):
        limited.send(REQUESTER, files_request(f"e{number:07d}-0000-4000-8000-000000000000", "d6e8f4a5-0b1e-4dcf-9a3b-5c6d7e8f9a0b"))
    for number in range(FILES_PER_MINUTE):
        limited.expect_message(REQUESTER, variant("transferCancel", {"transferIdentifier": f"e{number:07d}-0000-4000-8000-000000000000", "reason": "clipboardItemUnavailable"}))
    limited.expect(REQUESTER, noMessage=True)
    return [superseded, limited]


def request_files(scenario, source_label):
    scenario.local("sendClipboardFilesRequest", toPeer=source_label, clipboardItemIdentifier=OTHER_IDENTIFIER, transferIdentifier=TRANSFER_IDENTIFIER)
    scenario.peer(source_label, "listen", "request", connectionPurpose="control")
    return scenario.expect_message(source_label, files_request(), session="request")


def files_offer():
    return variant("transferOffer", {"clipboardContentKind": "files", "itemCount": 1, "items": [file_item(0, "doc.txt", 2048)], "totalBytesEstimate": 2048, "totalEntryCountEstimate": 1})


def decision_scenario(identifier, name, expected, steps, offerer="source"):
    scenario = Scenario(identifier, name, {"visibility": "everyone", "trustStore": [{"peer": "source", "source": "pairing"}, {"peer": "stranger", "source": "pairing"}], "peers": [peer_identity("source"), peer_identity("stranger")], "settings": dict(SOURCE_SETTINGS), "pendingClipboardRequests": []}, test_clock=True)
    steps(scenario)
    scenario.expect_message(offerer, variant("transferDecision", {"decision": expected, "trustSender": False, "maximumParallelStreams": 4}), session="offer")
    return scenario


def receiver_decisions():
    def request_then_offer(delay_milliseconds=0, offerer="source"):
        def steps(scenario):
            request_files(scenario, "source")
            scenario.local("advanceTestClock", milliseconds=delay_milliseconds)
            scenario.connect(offerer, "control", "offer").send(offerer, files_offer(), "offer")
        return steps
    accepted = decision_scenario("clipboard-files-offer-answers-a-request", "A files offer that answers a request sent less than 30 seconds ago is accepted without asking the user", "accepted", request_then_offer(REQUEST_TIMEOUT_MILLISECONDS - 1))
    unrequested = decision_scenario("clipboard-files-offer-without-a-request", "A files offer that answers no request is declined", "declined", lambda scenario: scenario.connect("source", "control", "offer").send("source", files_offer(), "offer"))
    late = decision_scenario("clipboard-files-offer-after-the-request-timeout", "A files offer that arrives 30 seconds after the request is declined", "declined", request_then_offer(REQUEST_TIMEOUT_MILLISECONDS))
    other = decision_scenario("clipboard-files-offer-from-another-fingerprint", "A files offer from a fingerprint that the request was not sent to is declined", "declined", request_then_offer(0, "stranger"), "stranger")
    return [accepted, unrequested, late, other]


def image_offer():
    return variant("transferOffer", {"clipboardContentKind": "image", "itemCount": 1, "items": [file_item(0, "image.png", 1000)], "totalBytesEstimate": 1000, "totalEntryCountEstimate": 1})


def image_decision(identifier, name, expected, trust_source, clipboard_sync):
    setup = {"visibility": "everyone", "trustStore": [{"peer": "source", "source": trust_source}], "peers": [peer_identity("source")], "settings": {**SOURCE_SETTINGS, "clipboardSync": clipboard_sync}}
    scenario = Scenario(identifier, name, setup)
    scenario.connect("source", "control").send("source", image_offer())
    scenario.expect_message("source", variant("transferDecision", {"decision": expected, "trustSender": False, "maximumParallelStreams": 4}))
    return scenario.expect(localState={"clipboardCache": {"transferCount": 0 if expected == "declined" else 1}})


def image_decisions():
    return [
        image_decision("clipboard-image-offer-from-a-paired-sender", "An image offer from a sender trusted by pairing, with clipboard sync on and the offer within the limits, is accepted without asking the user", "accepted", "pairing", True),
        image_decision("clipboard-image-offer-from-a-sender-trusted-by-an-offer", "An image offer from a sender trusted only from an incoming offer is declined and nothing is written (Q-64)", "declined", "incomingOffer", True),
        image_decision("clipboard-image-offer-with-clipboard-sync-off", "An image offer while the receiver's clipboard sync is off is declined and nothing is written", "declined", "pairing", False),
    ]


def large_text():
    scenario = Scenario("clipboard-text-over-the-limit-is-not-synced", "Text whose clipboardItem would pass the control JSON limit is not sent; the history shows it as not synced and offers Send (Q-63)", {"visibility": "everyone", "trustStore": [{"peer": REQUESTER, "source": "pairing"}], "peers": [peer_identity(REQUESTER)], "settings": dict(SOURCE_SETTINGS), "presenceSessions": [REQUESTER]})
    scenario.local("copyText", utf8Bytes=CONTROL_JSON_MAXIMUM_BYTES)
    scenario.expect(REQUESTER, noMessage=True)
    scenario.expect(localState={"clipboardHistoryEntry": {"contentKind": "text", "synced": False, "reason": "tooLarge", "sendOffered": True}})
    return [scenario]


def clipboard_scenarios():
    return [*source_checks(), *request_flow(), *receiver_decisions(), *image_decisions(), *large_text()]
