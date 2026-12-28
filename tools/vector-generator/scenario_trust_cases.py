from message_bases import MESSAGE_BASES, OTHER_IDENTIFIER, TRANSFER_IDENTIFIER, variant
from reliability_messages import cancel, error_message, resume_page, simple
from scenario_builder import Scenario, peer_identity
from scenario_pairing_cases import request, requested

DEVICE = "remote device"
OTHER_DEVICE = "other device"
THIRD_DEVICE = "third device"
BINDING_DEADLINE_MILLISECONDS = 10000
ACCEPTED_TRANSFER = {"peer": DEVICE, "transferIdentifier": TRANSFER_IDENTIFIER, "status": "unfinished", "decision": "accepted", "manifestEntryCount": 2, "ageMilliseconds": 1000}
OFFER = variant("transferOffer")
PRESENCE_ONLY_TYPES = ("presenceStatus", "capabilitiesUpdate", "clipboardItem", "phoneAlertState", "phoneAlertSubscription", "phoneMessage", "phoneAlertAcknowledgement", "callStateChanged", "callCommand", "callCommandResult")
TRANSFER_TYPES = ("transferOffer", "transferDecision", "manifestBatch", "chunkAcknowledgementBatch", "chunkRejection", "entryEndBatch", "transferResumeRequest", "resumeState", "transferPause", "transferContinue")
PAIRING_TYPES = ("pairingRequest", "pairingConfirmation", "pairingResult")
EXCHANGE_TYPES = ("sasCommitment", "sasNonce", "sasReveal")


def setup(*labels, visibility="everyone", trust=(), transfers=(), pairing_screen_open=False, **changes):
    return {"visibility": visibility, "pairingScreenOpen": pairing_screen_open, "trustStore": [{"peer": label, "source": source} for label, source in trust], "peers": [peer_identity(label) for label in labels], "settings": {"automaticAccept": False}, "transfers": list(transfers), **changes}


def alive(scenario, label, session=None):
    scenario.peer(label, "ping", session).expect(label, session=session, pong=True)
    return scenario


def refused(scenario, label, session=None):
    return scenario.expect_error(label, "untrustedPeer", session=session).expect_closed(label, session=session)


def purpose_connection(scenario, label, purpose):
    if purpose == "transferData":
        return scenario.connect(label, purpose, transferIdentifier=TRANSFER_IDENTIFIER, streamIndex=1)
    return scenario.connect(label, purpose)


def allowed_connection(scenario, label, purpose):
    return scenario.open_presence(label) if purpose == "presence" else purpose_connection(scenario, label, purpose)


def row_case(row, purpose, allowed, identifier_suffix, **setup_changes):
    verb = "is allowed" if allowed else "is refused with untrustedPeer"
    scenario = Scenario(f"trust-{row}-{purpose}", f"Trust table, {identifier_suffix}: a {purpose} session {verb}", setup(DEVICE, **setup_changes))
    if allowed:
        return alive(allowed_connection(scenario, DEVICE, purpose), DEVICE)
    return refused(purpose_connection(scenario, DEVICE, purpose), DEVICE)


def table_cases():
    paired = {"trust": [(DEVICE, "pairing")], "transfers": [ACCEPTED_TRANSFER]}
    offered = {"trust": [(DEVICE, "incomingOffer")], "transfers": [ACCEPTED_TRANSFER]}
    unknown_everyone = {"transfers": []}
    unknown_pairing_screen = {"visibility": "trustedOnly", "pairing_screen_open": True, "transfers": []}
    hidden_pairing_screen = {"visibility": "hidden", "pairing_screen_open": True, "transfers": []}
    unknown_with_transfer = {"visibility": "trustedOnly", "transfers": [ACCEPTED_TRANSFER]}
    refused_everything = {"visibility": "trustedOnly", "transfers": []}
    cases = []
    for row, changes, allowed in (
        ("row-1-trusted-by-pairing", paired, {"control", "transferData", "presence"}),
        ("row-2-trusted-from-an-incoming-offer", offered, {"control", "transferData"}),
        ("row-3-unknown-visible-to-everyone", unknown_everyone, {"control"}),
        ("row-4-unknown-trusted-only-with-the-pairing-screen-open", unknown_pairing_screen, {"control"}),
        ("row-4-unknown-hidden-with-the-pairing-screen-open", hidden_pairing_screen, {"control"}),
        ("row-5-unknown-with-an-accepted-transfer", unknown_with_transfer, {"control"}),
        ("row-6-unknown-other-cases", refused_everything, set()),
    ):
        for purpose in ("control", "transferData", "presence"):
            cases.append(row_case(row, purpose, purpose in allowed, row.replace("-", " "), **changes))
    return cases


def first_message_cases():
    cases = []
    everyone = Scenario("trust-unknown-everyone-offer-and-resume-are-allowed", "An unknown device visible to everyone may offer and resume or cancel a transfer that this device accepted from it", setup(DEVICE, transfers=[ACCEPTED_TRANSFER]))
    everyone.connect(DEVICE, "control").send(DEVICE, simple("transferResumeRequest")).expect_message(DEVICE, resume_page(True, count=2))
    cases.append(everyone)
    offer = Scenario("trust-unknown-everyone-offer-asks-the-user", "An offer from an unknown device visible to everyone reaches the user", setup(DEVICE))
    offer.connect(DEVICE, "control").send(DEVICE, OFFER).code_exchange_with_the_device_as_responder(DEVICE).expect(DEVICE, noMessage=True).expect(localState={"pendingDecisions": 1})
    cases.append(offer)
    pairing = Scenario("trust-unknown-everyone-pairing-request-is-allowed", "An unknown device visible to everyone may send a pairing request", setup(DEVICE))
    requested(pairing.connect(DEVICE, "control"), DEVICE).expect(DEVICE, noMessage=True).expect(localState={"pairingAttempt": "waitingForUser"})
    cases.append(pairing)
    for visibility in ("trustedOnly", "hidden"):
        screen = {"visibility": visibility, "pairing_screen_open": True}
        allowed = Scenario(f"trust-unknown-{visibility}-with-the-pairing-screen-open-may-pair", f"An unknown device with the pairing screen open and visibility {visibility} may send a pairingRequest", setup(DEVICE, **screen))
        requested(allowed.connect(DEVICE, "control"), DEVICE).expect(DEVICE, noMessage=True).expect(localState={"pairingAttempt": "waitingForUser"})
        offer_refused = Scenario(f"trust-unknown-{visibility}-with-the-pairing-screen-open-cannot-offer", f"An unknown device with the pairing screen open and visibility {visibility} that sends a transferOffer gets untrustedPeer, and the session closes", setup(DEVICE, **screen))
        refused(offer_refused.connect(DEVICE, "control").send(DEVICE, OFFER), DEVICE)
        resumed = Scenario(f"trust-unknown-{visibility}-with-the-pairing-screen-open-may-resume", f"An unknown device with the pairing screen open and visibility {visibility} may resume a transfer that this device accepted from it", setup(DEVICE, transfers=[ACCEPTED_TRANSFER], **screen))
        resumed.connect(DEVICE, "control").send(DEVICE, simple("transferResumeRequest")).expect_message(DEVICE, resume_page(True, count=2))
        cases += [allowed, offer_refused, resumed]
    for label, first in (("new offer", OFFER), ("pairing request", request()), ("resume request of another transfer", simple("transferResumeRequest", transferIdentifier=OTHER_IDENTIFIER)), ("cancel of another transfer", cancel("userRequested") | {"transferIdentifier": OTHER_IDENTIFIER})):
        scenario = Scenario(f"trust-unknown-with-an-accepted-transfer-first-message-{label.replace(' ', '-')}", f"A device without trust and with an accepted transfer sends a {label} first: untrustedPeer, and the session closes", setup(DEVICE, visibility="trustedOnly", transfers=[ACCEPTED_TRANSFER]))
        refused(scenario.connect(DEVICE, "control").send(DEVICE, first), DEVICE)
        cases.append(scenario)
    moved = Scenario("trust-resume-and-cancel-after-visibility-changed-to-trusted-only", "A transfer accepted from an unknown sender can be resumed and cancelled after the receiver's visibility changed to trustedOnly", setup(DEVICE, transfers=[ACCEPTED_TRANSFER]))
    moved.local("setVisibility", visibility="trustedOnly")
    moved.connect(DEVICE, "control").send(DEVICE, simple("transferResumeRequest")).expect_message(DEVICE, resume_page(True, count=2))
    moved.send(DEVICE, cancel("userRequested")).expect_message(DEVICE, cancel("userRequested"))
    cases.append(moved)
    return cases


def binding_cases():
    silent = Scenario("trust-unbound-control-session-closes-after-10-seconds", "An unknown control session that sends nothing is closed at exactly 10,000 ms after the deviceHello exchange, and still open 1 ms before", setup(DEVICE), test_clock=True)
    silent.connect(DEVICE, "control").local("advanceTestClock", milliseconds=BINDING_DEADLINE_MILLISECONDS - 1)
    alive(silent, DEVICE).local("advanceTestClock", milliseconds=1)
    silent.expect_closed(DEVICE)
    pinged = Scenario("trust-ping-does-not-bind-a-control-session", "Ping records alone do not keep an unknown control session open: it is closed at exactly 10,000 ms", setup(DEVICE), test_clock=True)
    pinged.connect(DEVICE, "control")
    for number in range(4):
        alive(pinged, DEVICE).local("advanceTestClock", milliseconds=BINDING_DEADLINE_MILLISECONDS // 4)
    pinged.expect_closed(DEVICE)
    bound = Scenario("trust-a-bound-control-session-is-not-closed-by-the-deadline", "A control session that sent its first transfer message stays open past 10 seconds", setup(DEVICE), test_clock=True)
    bound.connect(DEVICE, "control").send(DEVICE, OFFER).code_exchange_with_the_device_as_responder(DEVICE).local("advanceTestClock", milliseconds=BINDING_DEADLINE_MILLISECONDS * 2)
    alive(bound, DEVICE)
    return [silent, pinged, bound]


def purpose_cases():
    cases = []
    rows = (
        ("presence", None, TRANSFER_TYPES + PAIRING_TYPES + EXCHANGE_TYPES, "presence"),
        ("pairing-bound-control", request(), PRESENCE_ONLY_TYPES + TRANSFER_TYPES, "control"),
        ("transfer-bound-control", OFFER, PRESENCE_ONLY_TYPES + PAIRING_TYPES, "control"),
    )
    for name, first, types, purpose in rows:
        scenario = Scenario(f"purpose-{name}-rejects-messages-of-other-purposes", f"A {name} session answers each message that its purpose does not carry with unexpectedMessage and stays open", setup(DEVICE, trust=[(DEVICE, "pairing")]))
        allowed_connection(scenario, DEVICE, purpose)
        if first:
            scenario.send(DEVICE, first)
            if first["type"] == "pairingRequest":
                scenario.code_exchange_with_the_device_as_responder(DEVICE)
            scenario.expect(DEVICE, noMessage=True)
        for type_name in types:
            if type_name == (first or {}).get("type"):
                continue
            scenario.send(DEVICE, MESSAGE_BASES[type_name] if type_name != "transferOffer" else variant("transferOffer", {"transferIdentifier": OTHER_IDENTIFIER}))
            scenario.expect_error(DEVICE, "unexpectedMessage")
        alive(scenario, DEVICE)
        cases.append(scenario)
    wrong_direction = Scenario("purpose-wrong-direction-is-unexpected", "A message that only the receiver sends, arriving from the sender on a transfer session, is unexpectedMessage", setup(DEVICE, trust=[(DEVICE, "pairing")]))
    wrong_direction.connect(DEVICE, "control").send(DEVICE, OFFER).send(DEVICE, variant("transferDecision", {"decision": "accepted", "maximumParallelStreams": 2}))
    wrong_direction.expect_error(DEVICE, "unexpectedMessage")
    second_transfer = Scenario("purpose-second-transfer-on-a-bound-control-session", "A transferOffer for another transfer on a bound control session is unexpectedMessage", setup(DEVICE, trust=[(DEVICE, "pairing")]))
    second_transfer.connect(DEVICE, "control").send(DEVICE, OFFER).send(DEVICE, variant("transferOffer", {"transferIdentifier": OTHER_IDENTIFIER}))
    second_transfer.expect_error(DEVICE, "unexpectedMessage")
    return [*cases, wrong_direction, second_transfer]


def all_sessions(scenario, label):
    scenario.open_presence(label, "presence").connect(label, "control", "control").connect(label, "transferData", "data", transferIdentifier=TRANSFER_IDENTIFIER, streamIndex=1)
    return scenario


def revocation_cases():
    removal = Scenario("trust-removing-a-device-closes-every-session-at-once", "Removing a trusted device ends its presence, control and transferData sessions at once: the control session of the unfinished transfer gets transferCancel first, a transferResumeRequest that the peer sends right after the removal is not answered, every session gets error untrustedPeer as its last record and is closed; queued phone alerts are dropped and the transfer ends as cancelled with userRequested", setup(DEVICE, trust=[(DEVICE, "pairing")], transfers=[ACCEPTED_TRANSFER], phoneAlertQueue=[{"peer": DEVICE, "count": 3}]))
    all_sessions(removal, DEVICE).send(DEVICE, simple("transferResumeRequest"), "control").expect_message(DEVICE, resume_page(True, count=2), session="control")
    removal.local("removeTrustedDevice", peer=DEVICE).send(DEVICE, simple("transferResumeRequest"), "control")
    removal.expect_message(DEVICE, cancel("userRequested"), session="control")
    for session in ("control", "presence", "data"):
        refused(removal, DEVICE, session)
    removal.expect(localState={"trust": {"peer": DEVICE, "source": "none"}, "phoneAlertQueue": {"peer": DEVICE, "count": 0}, "transfer": {"transferIdentifier": TRANSFER_IDENTIFIER, "outcome": "cancelled", "reason": "userRequested"}})
    reconnect = Scenario("trust-a-removed-device-cannot-resume", "A removed device that connects to resume is unknown, and no transfer remains for the unfinished-transfer rows: untrustedPeer", setup(DEVICE, visibility="trustedOnly", trust=[(DEVICE, "pairing")], transfers=[ACCEPTED_TRANSFER]))
    reconnect.local("removeTrustedDevice", peer=DEVICE)
    refused(reconnect.connect(DEVICE, "control").send(DEVICE, simple("transferResumeRequest")), DEVICE)
    reset = Scenario("trust-reset-identity-closes-the-sessions-of-two-peers", "Reset identity deletes every trust entry, then ends every session at once, a running pairing attempt included, with transferCancel where a transfer is unfinished, then error untrustedPeer and the close; every queue is dropped, every unfinished transfer ends as cancelled, and a presence connection of a formerly trusted device afterwards is refused as unknown", setup(DEVICE, OTHER_DEVICE, THIRD_DEVICE, pairing_screen_open=True, trust=[(DEVICE, "pairing"), (OTHER_DEVICE, "pairing")], transfers=[ACCEPTED_TRANSFER, {**ACCEPTED_TRANSFER, "peer": OTHER_DEVICE, "transferIdentifier": OTHER_IDENTIFIER}], phoneAlertQueue=[{"peer": DEVICE, "count": 2}, {"peer": OTHER_DEVICE, "count": 1}]))
    requested(reset.connect(THIRD_DEVICE, "control", "attempt"), THIRD_DEVICE, "attempt").expect(THIRD_DEVICE, session="attempt", noMessage=True)
    reset.open_presence(DEVICE, "presence").connect(OTHER_DEVICE, "control").send(OTHER_DEVICE, simple("transferResumeRequest", transferIdentifier=OTHER_IDENTIFIER)).expect_message(OTHER_DEVICE, resume_page(True, count=2) | {"transferIdentifier": OTHER_IDENTIFIER})
    reset.local("resetIdentity").expect_message(OTHER_DEVICE, cancel("userRequested") | {"transferIdentifier": OTHER_IDENTIFIER})
    refused(reset, OTHER_DEVICE)
    refused(reset, DEVICE, "presence")
    refused(reset.connect(DEVICE, "presence", "after the reset"), DEVICE, "after the reset")
    refused(reset, THIRD_DEVICE, "attempt")
    reset.expect(localState={"phoneAlertQueue": {"peer": DEVICE, "count": 0}, "transfer": {"transferIdentifier": TRANSFER_IDENTIFIER, "outcome": "cancelled", "reason": "userRequested"}})
    reset.expect(localState={"trust": {"peer": DEVICE, "source": "none"}}).expect(localState={"trust": {"peer": OTHER_DEVICE, "source": "none"}})
    reset.expect(localState={"phoneAlertQueue": {"peer": OTHER_DEVICE, "count": 0}, "transfer": {"transferIdentifier": OTHER_IDENTIFIER, "outcome": "cancelled", "reason": "userRequested"}})
    return [removal, reconnect, reset]


def scoping_cases():
    other_transfer = {"peer": OTHER_DEVICE, "transferIdentifier": TRANSFER_IDENTIFIER, "status": "unfinished", "decision": "accepted", "manifestEntryCount": 2, "ageMilliseconds": 1000, "kind": "image"}
    base = setup(DEVICE, OTHER_DEVICE, trust=[(DEVICE, "pairing"), (OTHER_DEVICE, "pairing")], transfers=[other_transfer])
    cases = []
    for label, message in (("cancel", cancel("userRequested")), ("resume request", simple("transferResumeRequest"))):
        scenario = Scenario(f"scope-{label.replace(' ', '-')}-for-a-transfer-of-another-peer", f"A trusted device's {label} for the identifier of another peer's transfer is answered as for an unknown transfer: transferNotFound, and the other transfer is unchanged", base)
        scenario.connect(DEVICE, "control").send(DEVICE, message).expect_message(DEVICE, error_message("transferNotFound"))
        scenario.expect(DEVICE, noMessage=True).expect(localState={"transfer": {"peer": OTHER_DEVICE, "transferIdentifier": TRANSFER_IDENTIFIER, "outcome": "unfinished"}})
        cases.append(scenario)
    data = Scenario("scope-transfer-data-session-for-a-transfer-of-another-peer", "A trusted device's transferData session for another peer's transfer gets error transferNotFound and closes", base)
    data.connect(DEVICE, "transferData", transferIdentifier=TRANSFER_IDENTIFIER, streamIndex=1).expect_error(DEVICE, "transferNotFound").expect_closed(DEVICE)
    twin = Scenario("scope-two-requesters-with-one-clipboard-request-identifier", "Two requesters that choose the same clipboardFilesRequest identifier at one source start two independent transfers", setup(DEVICE, OTHER_DEVICE, trust=[(DEVICE, "pairing"), (OTHER_DEVICE, "pairing")], settings={"clipboardSync": True, "syncCopiedFiles": True}, clipboardHistory=[{"clipboardItemIdentifier": OTHER_IDENTIFIER, "contentKind": "files", "topLevelItemCount": 1, "walkDurationMilliseconds": 5000, "locationsAvailable": True}]))
    request_message = variant("clipboardFilesRequest", {"clipboardItemIdentifier": OTHER_IDENTIFIER, "transferIdentifier": TRANSFER_IDENTIFIER})
    twin.open_presence(DEVICE).open_presence(OTHER_DEVICE).send(DEVICE, request_message).send(OTHER_DEVICE, request_message)
    twin.expect(DEVICE, noMessage=True).expect(localState={"clipboardRequests": {"count": 2, "independent": True}})
    return [*cases, data, twin]


def trust_scenarios():
    return [*table_cases(), *first_message_cases(), *binding_cases(), *purpose_cases(), *revocation_cases(), *scoping_cases()]
