from message_bases import PAIRING_TOKEN
from scenario_builder import Scenario, peer_identity

FIRST = "first device"
SECOND = "second device"
THIRD = "third device"
WRONG_TOKEN = "JBSWY3DPEHPK3PXPJBSWY3DPEA"
TOKEN_VALID_MILLISECONDS = 120000
ATTEMPT_MILLISECONDS = 120000
BINDING_REQUESTS_PER_FINGERPRINT = 3
BINDING_REQUESTS_IN_TOTAL = 10


def request(token=None):
    return {"type": "pairingRequest", **({"pairingToken": token} if token else {})}


def confirmation(confirmed):
    return {"type": "pairingConfirmation", "sasConfirmed": confirmed}


def result(trusted, reason=None):
    return {"type": "pairingResult", "trusted": trusted, **({"failureReason": reason} if reason else {})}


def trust_state(label, source):
    return {"trust": {"peer": label, "source": source}}


def setup(*labels, qr_code=True, **changes):
    return {"visibility": "everyone", "pairingScreenOpen": True, "peers": [peer_identity(label) for label in labels], "trustStore": [], **({"qrCode": {"token": PAIRING_TOKEN}} if qr_code else {}), **changes}


def opened(identifier, name, *labels, test_clock=False, **changes):
    scenario = Scenario(identifier, name, setup(*labels, **changes), test_clock=test_clock)
    scenario.connect(labels[0], "control")
    return scenario


def qr_cases():
    success = opened("pairing-qr-success", "A scanner with the shown token is trusted: the showing device answers trusted true, the scanner answers with its own result, and the token is used up", FIRST, SECOND)
    success.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(True))
    success.send(FIRST, result(True)).expect(localState=trust_state(FIRST, "pairing"))
    success.connect(SECOND, "control").send(SECOND, request(PAIRING_TOKEN)).expect_message(SECOND, result(False, "pairingRejected"))
    wrong = opened("pairing-qr-wrong-token-leaves-the-token-valid", "A wrong token gets pairingRejected and does not use up the shown token: the right token works afterwards", FIRST, SECOND)
    wrong.send(FIRST, request(WRONG_TOKEN)).expect_message(FIRST, result(False, "pairingRejected"))
    wrong.send(FIRST, result(False, "pairingRejected")).expect(localState=trust_state(FIRST, "none"))
    wrong.connect(SECOND, "control").send(SECOND, request(PAIRING_TOKEN)).expect_message(SECOND, result(True))
    wrong.expect(localState=trust_state(SECOND, "pairing"))
    expired = opened("pairing-qr-expired-token", "A token read exactly 120,000 ms after it was shown has expired: pairingRejected", FIRST, test_clock=True)
    expired.local("advanceTestClock", milliseconds=TOKEN_VALID_MILLISECONDS)
    expired.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(False, "pairingRejected"))
    fresh = opened("pairing-qr-token-just-before-expiry", "A token that is 1 ms short of 120 seconds old is still valid", FIRST, test_clock=True)
    fresh.local("advanceTestClock", milliseconds=TOKEN_VALID_MILLISECONDS - 1)
    fresh.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(True))
    confirmation_case = opened("pairing-qr-confirmation-is-unexpected", "A pairingConfirmation in QR pairing is unexpectedMessage", FIRST)
    confirmation_case.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(True))
    confirmation_case.send(FIRST, confirmation(True)).expect_error(FIRST, "unexpectedMessage")
    return [success, wrong, expired, fresh, confirmation_case]


def sas_cases():
    remote_first = opened("pairing-sas-success-remote-confirms-first", "SAS pairing where the other device confirms before the local user: both confirmations, then trusted true on both sides", FIRST)
    remote_first.send(FIRST, request()).send(FIRST, confirmation(True))
    remote_first.local("answerPairing", codesMatch=True)
    remote_first.expect_message(FIRST, confirmation(True)).expect_message(FIRST, result(True))
    remote_first.send(FIRST, result(True)).expect(localState=trust_state(FIRST, "pairing"))
    local_first = opened("pairing-sas-success-local-confirms-first", "SAS pairing where the local user confirms before the other device", FIRST)
    local_first.send(FIRST, request()).local("answerPairing", codesMatch=True)
    local_first.expect_message(FIRST, confirmation(True))
    local_first.send(FIRST, confirmation(True)).expect_message(FIRST, result(True))
    local_first.send(FIRST, result(True)).expect(localState=trust_state(FIRST, "pairing"))
    remote_mismatch = opened("pairing-sas-mismatch-from-the-other-device", "The other device answers that the codes do not match: sasMismatch, nothing stored", FIRST)
    remote_mismatch.send(FIRST, request()).send(FIRST, confirmation(False)).expect_message(FIRST, result(False, "sasMismatch"))
    remote_mismatch.expect(localState=trust_state(FIRST, "none"))
    local_mismatch = opened("pairing-sas-mismatch-from-the-local-user", "The local user answers that the codes do not match: pairingConfirmation false, then sasMismatch", FIRST)
    local_mismatch.send(FIRST, request()).local("answerPairing", codesMatch=False)
    local_mismatch.expect_message(FIRST, confirmation(False)).expect_message(FIRST, result(False, "sasMismatch"))
    local_mismatch.expect(localState=trust_state(FIRST, "none"))
    early = opened("pairing-sas-result-before-both-confirmations", "A pairingResult true before both confirmations is unexpectedMessage, and the attempt ends with pairingResult false cancelled", FIRST)
    early.send(FIRST, request()).send(FIRST, result(True)).expect_error(FIRST, "unexpectedMessage")
    early.expect_message(FIRST, result(False, "cancelled")).expect(localState=trust_state(FIRST, "none"))
    return [remote_first, local_first, remote_mismatch, local_mismatch, early]


def cancel_and_timeout_cases():
    remote = opened("pairing-cancel-by-the-other-device", "A pairingResult false cancelled before the local result is answered with the same result", FIRST)
    remote.send(FIRST, request()).send(FIRST, result(False, "cancelled")).expect_message(FIRST, result(False, "cancelled"))
    remote.expect(localState=trust_state(FIRST, "none"))
    local = opened("pairing-cancel-by-the-local-user", "The local user cancels an incoming attempt: pairingResult false cancelled", FIRST)
    local.send(FIRST, request()).local("cancelPairing").expect_message(FIRST, result(False, "cancelled"))
    local.send(FIRST, result(False, "cancelled")).expect(localState=trust_state(FIRST, "none"))
    before = opened("pairing-timeout-before-the-result", "The pairing timer fires at 120,000 ms, before the local result: pairingResult false pairingTimedOut", FIRST, test_clock=True)
    before.send(FIRST, request()).local("advanceTestClock", milliseconds=ATTEMPT_MILLISECONDS)
    before.expect_message(FIRST, result(False, "pairingTimedOut")).expect(localState=trust_state(FIRST, "none"))
    after = opened("pairing-timeout-after-the-result", "The timer fires at 120,000 ms, after the local result was sent and the other result never came: the attempt ends, the session closes, and the trust that was stored stays", FIRST, test_clock=True)
    after.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(True))
    after.local("advanceTestClock", milliseconds=ATTEMPT_MILLISECONDS)
    after.expect_closed(FIRST).expect(localState=trust_state(FIRST, "pairing"))
    boundary = opened("pairing-result-read-at-the-timer-counts-as-after-it", "A pairingResult that is read exactly 120,000 ms after the request is read after the timer fired: the side has sent pairingTimedOut, and the late result changes nothing", FIRST, test_clock=True)
    boundary.send(FIRST, request()).local("advanceTestClock", milliseconds=ATTEMPT_MILLISECONDS)
    boundary.send(FIRST, result(False, "cancelled")).expect_message(FIRST, result(False, "pairingTimedOut")).expect(FIRST, noMessage=True)
    boundary.expect(localState=trust_state(FIRST, "none"))
    return [remote, local, before, after, boundary]


def concurrency_cases():
    busy = opened("pairing-busy-for-a-second-attempt", "A request without a token while another attempt waits for the local user gets pairingResult false busy and no trust, and the running attempt goes on", FIRST, SECOND)
    busy.send(FIRST, request()).connect(SECOND, "control").send(SECOND, request()).expect_message(SECOND, result(False, "busy"))
    busy.expect(localState=trust_state(SECOND, "none"))
    busy.local("answerPairing", codesMatch=True).expect_message(FIRST, confirmation(True))
    takeover = opened("pairing-takeover-by-a-valid-token", "A request with the valid shown token takes over an incoming SAS attempt that the local user has not answered: the old initiator gets busy", FIRST, SECOND)
    takeover.send(FIRST, request()).connect(SECOND, "control").send(SECOND, request(PAIRING_TOKEN))
    takeover.expect_message(FIRST, result(False, "busy")).expect_message(SECOND, result(True))
    takeover.expect(localState=trust_state(SECOND, "pairing"))
    answered = opened("pairing-no-takeover-after-the-local-answer", "A valid token does not take over an attempt whose local user has already answered: busy", FIRST, SECOND)
    answered.send(FIRST, request()).local("answerPairing", codesMatch=True).expect_message(FIRST, confirmation(True))
    answered.connect(SECOND, "control").send(SECOND, request(PAIRING_TOKEN)).expect_message(SECOND, result(False, "busy"))
    return [busy, takeover, answered]


def trust_state_cases():
    one_sided = opened("pairing-one-sided-trust-after-a-lost-session", "The session is lost after the local trusted true: the local side keeps the other device trusted", FIRST)
    one_sided.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(True))
    one_sided.peer(FIRST, "close").expect(localState=trust_state(FIRST, "pairing"))
    late = opened("pairing-late-false-result-removes-new-trust", "A pairingResult false after the local side stored trust restores the earlier state: an unknown device is unknown again", FIRST)
    late.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(True))
    late.expect(localState=trust_state(FIRST, "pairing")).send(FIRST, result(False, "cancelled")).expect(localState=trust_state(FIRST, "none"))
    kept = opened("pairing-late-false-result-keeps-earlier-trust", "A pairingResult false after trust was stored, for a device that was trusted from an incoming offer before: it stays trusted with its earlier source", FIRST, trustStore=[{"peer": FIRST, "source": "incomingOffer"}])
    kept.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(True))
    kept.expect(localState=trust_state(FIRST, "pairing")).send(FIRST, result(False, "cancelled")).expect(localState=trust_state(FIRST, "incomingOffer"))
    kept_pairing = opened("pairing-late-false-result-keeps-trust-by-pairing", "The same for a device that was trusted by pairing before", FIRST, trustStore=[{"peer": FIRST, "source": "pairing"}])
    kept_pairing.send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(True))
    kept_pairing.send(FIRST, result(False, "cancelled")).expect(localState=trust_state(FIRST, "pairing"))
    return [one_sided, late, kept, kept_pairing]


def reset_token_cases():
    reset = Scenario("pairing-reset-identity-invalidates-the-shown-token", "Reset identity invalidates every pairing token that the device showed: the request with the token of the shown QR code is answered with pairingRejected afterwards", setup(FIRST))
    reset.local("resetIdentity")
    reset.connect(FIRST, "control").send(FIRST, request(PAIRING_TOKEN)).expect_message(FIRST, result(False, "pairingRejected"))
    reset.expect(localState=trust_state(FIRST, "none"))
    return [reset]


def rate_cases():
    single = opened("pairing-request-rate-per-fingerprint", "The 4th request within a minute from one unknown device is answered with error rateLimited, and the session closes", FIRST, test_clock=True)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        single.send(FIRST, request(WRONG_TOKEN)).expect_message(FIRST, result(False, "pairingRejected"))
        single.send(FIRST, result(False, "pairingRejected")).peer(FIRST, "close").connect(FIRST, "control")
    single.send(FIRST, request(WRONG_TOKEN)).expect_error(FIRST, "rateLimited").expect_closed(FIRST)
    labels = [f"requester {number}" for number in range(6)]
    total = Scenario("pairing-request-rate-in-total", "The 11th request within a minute from unknown devices, three from each of the first three and one from a fourth, is answered with error rateLimited", setup(*labels), test_clock=True)
    wrong_requests_in_total(total, labels)
    total.connect(labels[4], "control").send(labels[4], request(WRONG_TOKEN)).expect_error(labels[4], "rateLimited").expect_closed(labels[4])
    valid = Scenario("pairing-valid-token-is-never-limited-or-counted", "After 10 wrong-token requests within a minute, a request with the valid shown token is checked first and succeeds although the rate is used up, and it does not count: the next wrong-token request is still answered with error rateLimited", setup(*labels), test_clock=True)
    wrong_requests_in_total(valid, labels)
    valid.connect(labels[4], "control").send(labels[4], request(PAIRING_TOKEN)).expect_message(labels[4], result(True))
    valid.send(labels[4], result(True)).expect(localState=trust_state(labels[4], "pairing"))
    valid.connect(labels[5], "control").send(labels[5], request(WRONG_TOKEN)).expect_error(labels[5], "rateLimited").expect_closed(labels[5])
    return [single, total, valid]


def wrong_requests_in_total(scenario, labels):
    sent = 0
    for label in labels[:4]:
        for _ in range(BINDING_REQUESTS_PER_FINGERPRINT):
            if sent == BINDING_REQUESTS_IN_TOTAL:
                return
            scenario.connect(label, "control").send(label, request(WRONG_TOKEN)).expect_message(label, result(False, "pairingRejected"))
            scenario.send(label, result(False, "pairingRejected")).peer(label, "close")
            sent += 1


def initiator_cases():
    scanning = Scenario("pairing-device-under-test-scans-a-qr-code", "The device under test scans the code of the harness device: it checks the fingerprint, sends the token, and answers trusted true after the showing device's result, and closes the session as the initiator", setup(FIRST, qr_code=False))
    scanning.local("startPairing", peer=FIRST, qrToken=PAIRING_TOKEN)
    scanning.peer(FIRST, "listen", connectionPurpose="control").expect_message(FIRST, request(PAIRING_TOKEN))
    scanning.send(FIRST, result(True)).expect_message(FIRST, result(True)).expect_closed(FIRST).expect(localState=trust_state(FIRST, "pairing"))
    cancelled = Scenario("pairing-device-under-test-cancels-its-own-sas-attempt", "The user of the initiating device cancels: pairingResult false cancelled, and the other side's answer ends the attempt, after which the initiator closes the session", setup(FIRST, qr_code=False))
    cancelled.local("startPairing", peer=FIRST)
    cancelled.peer(FIRST, "listen", connectionPurpose="control").expect_message(FIRST, request())
    cancelled.local("cancelPairing").expect_message(FIRST, result(False, "cancelled"))
    cancelled.send(FIRST, result(False, "cancelled")).expect_closed(FIRST).expect(localState=trust_state(FIRST, "none"))
    timed = Scenario("pairing-device-under-test-times-out-its-own-attempt", "The pairing timer of the initiating device fires before any result: pairingTimedOut", setup(FIRST, qr_code=False), test_clock=True)
    timed.local("startPairing", peer=FIRST)
    timed.peer(FIRST, "listen", connectionPurpose="control").expect_message(FIRST, request())
    timed.local("advanceTestClock", milliseconds=ATTEMPT_MILLISECONDS).expect_message(FIRST, result(False, "pairingTimedOut"))
    return [scanning, cancelled, timed]


def pairing_scenarios():
    return [*qr_cases(), *sas_cases(), *cancel_and_timeout_cases(), *concurrency_cases(), *trust_state_cases(), *rate_cases(), *reset_token_cases(), *initiator_cases()]
