from message_bases import OTHER_IDENTIFIER, TRANSFER_IDENTIFIER, variant
from reliability_messages import cancel, insufficient_storage_decision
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
    files.expect_message(SOURCE, insufficient_storage_decision(2048 + RESERVE_BYTES, AVAILABLE_BYTES, 4), session="offer")
    files.expect(localState={"clipboardCache": {"transferCount": 0}})
    image = Scenario("clipboard-image-offer-with-too-little-storage", "An image offer whose totals do not fit in the free space is answered with insufficientStorage, and nothing is written", receiver_setup())
    image.connect(SOURCE, "control").send(SOURCE, image_offer())
    image.expect_message(SOURCE, insufficient_storage_decision(1000 + RESERVE_BYTES, AVAILABLE_BYTES, 4))
    image.expect(localState={"clipboardCache": {"transferCount": 0}})
    return [files, image]


def pending_request_cases():
    source = source_setup(clipboardHistory=[{"clipboardItemIdentifier": OTHER_IDENTIFIER, "contentKind": "files", "topLevelItemCount": 1, "walkDurationMilliseconds": 5000, "locationsAvailable": True}])
    cancelled = Scenario("clipboard-cancel-of-a-pending-request-ends-it-without-an-answer", "A transferCancel that names a pending clipboard request ends that request: no answer, and no offer follows when the walk would have ended", source, test_clock=True)
    cancelled.open_presence(REQUESTER).send(REQUESTER, files_request())
    cancelled.send(REQUESTER, variant("transferCancel", {"transferIdentifier": TRANSFER_IDENTIFIER, "reason": "userRequested"}))
    cancelled.expect(REQUESTER, noMessage=True).local("advanceTestClock", milliseconds=6000)
    cancelled.expect(REQUESTER, noMessage=True).expect(localState={"clipboardRequests": {"pending": 0, "served": 0}})
    requester_side = Scenario("clipboard-files-offer-after-the-request-was-cancelled", "A user cancel of a pending request on a control session opened for it sends transferCancel userRequested with the request's identifier and closes that session; a files offer that answers the request afterwards is declined", receiver_setup(), test_clock=True)
    request_files(requester_side, SOURCE)
    requester_side.local("cancelClipboardFilesRequest", transferIdentifier=TRANSFER_IDENTIFIER)
    requester_side.expect_message(SOURCE, cancel("userRequested"), session="request").expect_closed(SOURCE, session="request")
    requester_side.connect(SOURCE, "control", "offer").send(SOURCE, files_offer(), "offer")
    requester_side.expect_message(SOURCE, declined_decision(), session="offer")
    on_presence = Scenario("clipboard-cancel-of-a-pending-request-on-a-presence-session", "A user cancel of a pending request that travelled on a presence session sends transferCancel userRequested on that session, which stays open; a files offer that answers the request afterwards is declined", receiver_setup(), test_clock=True)
    on_presence.open_presence(SOURCE, "presence")
    on_presence.local("sendClipboardFilesRequest", toPeer=SOURCE, clipboardItemIdentifier=OTHER_IDENTIFIER, transferIdentifier=TRANSFER_IDENTIFIER)
    on_presence.expect_message(SOURCE, files_request(), session="presence")
    on_presence.local("cancelClipboardFilesRequest", transferIdentifier=TRANSFER_IDENTIFIER)
    on_presence.expect_message(SOURCE, cancel("userRequested"), session="presence")
    on_presence.peer(SOURCE, "ping", "presence").expect(SOURCE, session="presence", pong=True)
    on_presence.connect(SOURCE, "control", "offer").send(SOURCE, files_offer(), "offer")
    on_presence.expect_message(SOURCE, declined_decision(), session="offer")
    started = Scenario("clipboard-cancel-of-a-request-whose-transfer-started", "A user cancel of a request whose transfer has started ends that transfer as cancelled: transferCancel userRequested on the transfer's session and on the request's control session, and both sessions close", receiver_setup(), test_clock=True)
    request_files(started, SOURCE)
    started.connect(SOURCE, "control", "offer").send(SOURCE, files_offer(), "offer")
    started.expect_message(SOURCE, accepted_decision(), session="offer")
    started.local("cancelClipboardFilesRequest", transferIdentifier=TRANSFER_IDENTIFIER)
    started.expect_message(SOURCE, cancel("userRequested"), session="request").expect_closed(SOURCE, session="request")
    started.expect_message(SOURCE, cancel("userRequested"), session="offer").expect_closed(SOURCE, session="offer")
    started.expect(localState={"transfer": {"peer": SOURCE, "transferIdentifier": TRANSFER_IDENTIFIER, "outcome": "cancelled", "reason": "userRequested"}})
    return [cancelled, requester_side, on_presence, started]


def declined_decision():
    return variant("transferDecision", {"decision": "declined", "trustSender": False, "maximumParallelStreams": 4})


def accepted_decision():
    return variant("transferDecision", {"decision": "accepted", "trustSender": False, "maximumParallelStreams": 4})


def clipboard_extra_scenarios():
    return [*short_storage_cases(), *pending_request_cases()]
