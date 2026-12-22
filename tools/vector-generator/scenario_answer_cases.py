from message_bases import TRANSFER_IDENTIFIER, variant
from reliability_messages import cancel, completed_message, decision, error_message, resume_page
from scenario_builder import Scenario, peer_identity

SENDER = "sender"
OTHER_PEER = "other sender"
SEVEN_DAYS_MILLISECONDS = 7 * 24 * 3600 * 1000
DECISION_FAILURE_CODES = {"declined": "transferDeclined", "busy": "busy", "insufficientStorage": "insufficientStorage"}
OFFER = variant("transferOffer")
RESUME_REQUEST = variant("transferResumeRequest")
CANCEL_REQUEST = cancel("userRequested")
REQUESTS = (("offer", OFFER), ("resume request", RESUME_REQUEST), ("cancel", CANCEL_REQUEST))


def stored_decision(name):
    return variant("transferDecision", {"decision": name, "maximumParallelStreams": 1, "trustSender": False, **({"requiredBytes": 134224000, "availableBytes": 1000} if name == "insufficientStorage" else {})})


def transfer_record(status, peer=SENDER, age_milliseconds=1000, **fields):
    return {"peer": peer, "transferIdentifier": TRANSFER_IDENTIFIER, "status": status, "ageMilliseconds": age_milliseconds, **fields}


def answer_setup(*records, **changes):
    return {"visibility": "everyone", "trustStore": [{"peer": SENDER, "source": "pairing"}], "peers": [peer_identity(SENDER), peer_identity(OTHER_PEER)], "settings": {"automaticAccept": False}, "transfers": list(records), **changes}


def asked(identifier, name, request, expected, *records, test_clock=False, **changes):
    scenario = Scenario(identifier, name, answer_setup(*records, **changes), test_clock=test_clock)
    scenario.connect(SENDER, "control").send(SENDER, request)
    expected(scenario)
    return scenario


def message_answer(message, closes=True):
    def expected(scenario):
        scenario.expect_message(SENDER, message)
        return scenario.expect_closed(SENDER) if closes else scenario
    return expected


def pending_decision(scenario):
    return scenario.expect(SENDER, noMessage=True).expect(localState={"pendingDecisions": 1})


def slug(text):
    return text.replace(" ", "-")


def decision_answers():
    cases = []
    for name, failure_code in DECISION_FAILURE_CODES.items():
        record = transfer_record("decided", decision=name, decisionMessage=stored_decision(name))
        for label, request in REQUESTS:
            expected = message_answer(stored_decision(name)) if label == "offer" else message_answer(error_message(failure_code))
            cases.append(asked(f"answer-{slug(name)}-transfer-{slug(label)}", f"A {label} for a transfer that was decided with {name} gets " + ("the same transferDecision again" if label == "offer" else f"error {failure_code}"), request, expected, record))
    return cases


def outcome_answers():
    unfinished = transfer_record("unfinished", decision="accepted", manifestEntryCount=2)
    completed = transfer_record("completed", decision="accepted", outcomeMessage=completed_message())
    cancelled = transfer_record("cancelled", decision="accepted", cancelReason="userRequested")
    expired = transfer_record("failed", decision="accepted", failureCode="transferExpired")
    broken = transfer_record("failed", decision="accepted", failureCode="internalError")
    stored_accept = decision("accepted", 2)
    cases = [
        asked("answer-unfinished-transfer-resume-request", "A resume request for an accepted unfinished transfer gets resumeState", RESUME_REQUEST, message_answer(resume_page(True, count=2), closes=False), unfinished),
        asked("answer-unfinished-transfer-offer", "A repeated offer for an accepted unfinished transfer gets the stored decision", OFFER, message_answer(stored_accept, closes=False), {**unfinished, "decisionMessage": stored_accept}),
        asked("answer-unfinished-transfer-cancel", "A cancel for an accepted unfinished transfer is answered with the same transferCancel and ends the transfer as cancelled", CANCEL_REQUEST, lambda scenario: scenario.expect_message(SENDER, cancel("userRequested")).expect_closed(SENDER).expect(localState={"transfer": {"transferIdentifier": TRANSFER_IDENTIFIER, "outcome": "cancelled", "reason": "userRequested"}}), unfinished),
    ]
    for label, request in REQUESTS:
        cases.append(asked(f"answer-completed-transfer-{slug(label)}", f"A {label} for a completed transfer gets transferCompleted again", request, message_answer(completed_message()), completed))
        expected = message_answer(error_message("cancelled")) if label != "cancel" else message_answer(cancel("userRequested"))
        cases.append(asked(f"answer-cancelled-transfer-{slug(label)}", f"A {label} for a cancelled transfer gets " + ("transferCancel with the stored reason" if label == "cancel" else "error cancelled"), request, expected, cancelled))
        cases.append(asked(f"answer-expired-transfer-{slug(label)}", f"A {label} for a transfer that expired gets error transferExpired", request, message_answer(error_message("transferExpired")), expired))
        cases.append(asked(f"answer-failed-transfer-{slug(label)}", f"A {label} for a transfer that failed with internalError gets that code", request, message_answer(error_message("internalError")), broken))
    return cases


def unknown_answers():
    cases = [
        asked("answer-unknown-transfer-resume-request", "A resume request for an unknown transfer gets error transferNotFound", RESUME_REQUEST, message_answer(error_message("transferNotFound"))),
        asked("answer-unknown-transfer-cancel", "A cancel for an unknown transfer gets error transferNotFound", CANCEL_REQUEST, message_answer(error_message("transferNotFound"))),
        asked("answer-unknown-transfer-offer-is-a-new-offer", "An offer for an unknown transfer is a new offer: the user is asked", OFFER, pending_decision),
        asked("answer-offer-of-a-transfer-of-another-peer-is-new", "An offer with an identifier that another peer's outcome record holds is a new offer of this peer, and the other record stays unchanged", OFFER, lambda scenario: pending_decision(scenario).expect(localState={"transfer": {"peer": OTHER_PEER, "transferIdentifier": TRANSFER_IDENTIFIER, "outcome": "completed"}}), transfer_record("completed", peer=OTHER_PEER, decision="accepted", outcomeMessage=completed_message())),
    ]
    for label, request in REQUESTS[1:]:
        cases.append(asked(f"answer-{slug(label)}-for-a-transfer-of-another-peer", f"A {label} for an identifier that only another peer holds gets the answer of an unknown transfer, and nothing is revealed", request, message_answer(error_message("transferNotFound")), transfer_record("completed", peer=OTHER_PEER, decision="accepted", outcomeMessage=completed_message())))
    return cases


def seven_day_answers():
    record = transfer_record("decided", decision="declined", decisionMessage=stored_decision("declined"), ageMilliseconds=SEVEN_DAYS_MILLISECONDS - 1000)
    within = Scenario("answer-repeated-offer-within-7-days", "A repeated offer 500 ms before the outcome record is 7 days old gets the stored decision, and the user is not asked", answer_setup(record), test_clock=True)
    within.local("advanceTestClock", milliseconds=500).connect(SENDER, "control").send(SENDER, OFFER)
    within.expect_message(SENDER, stored_decision("declined")).expect_closed(SENDER).expect(localState={"pendingDecisions": 0})
    after = Scenario("answer-repeated-offer-after-7-days", "A repeated offer at the moment the outcome record is exactly 7 days old is a new offer: the record is gone and the user is asked", answer_setup(record), test_clock=True)
    after.local("advanceTestClock", milliseconds=1000).connect(SENDER, "control").send(SENDER, OFFER)
    pending_decision(after)
    after_cancel = Scenario("answer-resume-after-the-record-expired", "A resume request at the moment the outcome record is exactly 7 days old gets error transferNotFound", answer_setup(transfer_record("failed", decision="accepted", failureCode="transferExpired", ageMilliseconds=SEVEN_DAYS_MILLISECONDS - 1000)), test_clock=True)
    after_cancel.local("advanceTestClock", milliseconds=1000).connect(SENDER, "control").send(SENDER, RESUME_REQUEST)
    after_cancel.expect_message(SENDER, error_message("transferNotFound")).expect_closed(SENDER)
    return [within, after, after_cancel]


def answer_scenarios():
    return [*decision_answers(), *outcome_answers(), *unknown_answers(), *seven_day_answers()]
