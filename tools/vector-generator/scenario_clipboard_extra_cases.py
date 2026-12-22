from message_bases import OTHER_IDENTIFIER, TRANSFER_IDENTIFIER, variant
from reliability_messages import insufficient_storage_decision
from scenario_builder import Scenario, peer_identity
from scenario_clipboard_cases import REQUESTER, SOURCE_SETTINGS, files_request, files_offer, image_offer, request_files, source_setup

RESERVE_BYTES = 134217728
AVAILABLE_BYTES = 1000
SOURCE = "source"


def receiver_setup():
    return {"visibility": "everyone", "trustStore": [{"peer": SOURCE, "source": "pairing"}], "peers": [peer_identity(SOURCE)], "settings": dict(SOURCE_SETTINGS), "pendingClipboardRequests": [], "storageFreeBytes": AVAILABLE_BYTES}


def short_storage_cases():
    files = Scenario("clipboard-files-offer-with-too-little-storage", "A files offer that answers a request, whose totals do not fit in the free space with the reserve of 7.6, is answered with insufficientStorage and its byte fields", receiver_setup(), test_clock=True)
    request_files(files, SOURCE)
    files.connect(SOURCE, "control", "offer").send(SOURCE, files_offer(), "offer")
    files.expect_message(SOURCE, insufficient_storage_decision(2048 + RESERVE_BYTES, AVAILABLE_BYTES), session="offer")
    files.expect(localState={"clipboardCache": {"transferCount": 0}})
    image = Scenario("clipboard-image-offer-with-too-little-storage", "An image offer whose totals do not fit in the free space is answered with insufficientStorage, and nothing is written", receiver_setup())
    image.connect(SOURCE, "control").send(SOURCE, image_offer())
    image.expect_message(SOURCE, insufficient_storage_decision(1000 + RESERVE_BYTES, AVAILABLE_BYTES))
    image.expect(localState={"clipboardCache": {"transferCount": 0}})
    return [files, image]


def pending_request_cases():
    source = source_setup(clipboardHistory=[{"clipboardItemIdentifier": OTHER_IDENTIFIER, "contentKind": "files", "topLevelItemCount": 1, "walkDurationMilliseconds": 5000, "locationsAvailable": True}])
    cancelled = Scenario("clipboard-cancel-of-a-pending-request-ends-it-without-an-answer", "A transferCancel that names a pending clipboard request ends that request: no answer, and no offer follows when the walk would have ended", source, test_clock=True)
    cancelled.connect(REQUESTER, "presence").send(REQUESTER, files_request())
    cancelled.send(REQUESTER, variant("transferCancel", {"transferIdentifier": TRANSFER_IDENTIFIER, "reason": "userRequested"}))
    cancelled.expect(REQUESTER, noMessage=True).local("advanceTestClock", milliseconds=6000)
    cancelled.expect(REQUESTER, noMessage=True).expect(localState={"clipboardRequests": {"pending": 0, "served": 0}})
    requester_side = Scenario("clipboard-files-offer-after-the-request-was-cancelled", "A files offer that answers a request that the receiver's user cancelled is declined", receiver_setup(), test_clock=True)
    request_files(requester_side, SOURCE)
    requester_side.local("cancelClipboardFilesRequest", transferIdentifier=TRANSFER_IDENTIFIER)
    requester_side.connect(SOURCE, "control", "offer").send(SOURCE, files_offer(), "offer")
    requester_side.expect_message(SOURCE, variant("transferDecision", {"decision": "declined", "trustSender": False, "maximumParallelStreams": 4}), session="offer")
    return [cancelled, requester_side]


def clipboard_extra_scenarios():
    return [*short_storage_cases(), *pending_request_cases()]
