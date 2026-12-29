from message_bases import PAIRING_TOKEN
from pairing_rules import OWN_SESSION
from pairing_script import EXCHANGE_WAIT_MILLISECONDS, PairingScript

DEVICE = "first device"
OTHER_DEVICE = "second device"
ROLES = ("responder", "initiator")
EXCHANGE_STEPS = ("pairingRequest", "sasCommitment", "sasNonce", "sasReveal")


def initiating(rules, identifier, name, test_clock=False):
    script = PairingScript(rules, identifier, name, [DEVICE], test_clock=test_clock)
    return script.start(DEVICE).listen(DEVICE)


def initiator_cases(rules):
    success = initiating(rules, "pairing-exchange-initiator-success", "SAS pairing with the device under test as the initiator: the three messages, the code, both confirmations and both results, after which the device closes the session")
    success.initiator_exchange(DEVICE).succeed(DEVICE, OWN_SESSION).trust(DEVICE)
    wrong = initiating(rules, "pairing-exchange-initiator-wrong-reveal", "A sasReveal that does not open the sasCommitment gets pairingResult false sasMismatch: no code is shown and nothing is stored")
    wrong.commitment(DEVICE, wrong.scenario.next_nonce()).reveal(DEVICE, wrong.scenario.next_nonce())
    wrong.result(DEVICE, False, "sasMismatch", OWN_SESSION).no_code(DEVICE, OWN_SESSION).trust(DEVICE)
    early = initiating(rules, "pairing-exchange-initiator-reveal-before-its-nonce", "A sasReveal before the device has sent its sasNonce is unexpectedMessage, and the exchange then runs as usual")
    nonce = early.scenario.next_nonce()
    early.reveal(DEVICE, nonce).commitment(DEVICE, nonce).reveal(DEVICE, nonce)
    second = initiating(rules, "pairing-exchange-initiator-second-commitment", "A second sasCommitment with another value is unexpectedMessage and the first one counts: the reveal of the first one passes and the code is shown")
    first = second.scenario.next_nonce()
    second.commitment(DEVICE, first).commitment(DEVICE, second.scenario.next_nonce()).reveal(DEVICE, first).succeed(DEVICE, OWN_SESSION).trust(DEVICE)
    commitment = initiating(rules, "pairing-exchange-initiator-no-commitment-for-10-seconds", "No sasCommitment for 10,000 ms after the own pairingRequest: still waiting 1 ms before, then pairingResult false pairingTimedOut", test_clock=True)
    commitment.advance(EXCHANGE_WAIT_MILLISECONDS - 1).quiet(DEVICE, OWN_SESSION).advance(1).result(DEVICE, False, "pairingTimedOut", OWN_SESSION).trust(DEVICE)
    reveal = initiating(rules, "pairing-exchange-initiator-no-reveal-for-10-seconds", "No sasReveal for 10,000 ms after the own sasNonce: still waiting 1 ms before, then pairingResult false pairingTimedOut", test_clock=True)
    reveal.commitment(DEVICE, reveal.scenario.next_nonce()).advance(EXCHANGE_WAIT_MILLISECONDS - 1).quiet(DEVICE, OWN_SESSION).advance(1)
    reveal.result(DEVICE, False, "pairingTimedOut", OWN_SESSION).no_code(DEVICE, OWN_SESSION)
    return [success, wrong, early, second, commitment, reveal]


def responder_cases(rules):
    silent = PairingScript(rules, "pairing-exchange-responder-no-nonce-for-10-seconds", "No sasNonce for 10,000 ms after the own sasCommitment: still waiting 1 ms before, then pairingResult false pairingTimedOut and no code", [DEVICE], test_clock=True)
    silent.attempt(DEVICE).advance(EXCHANGE_WAIT_MILLISECONDS - 1).quiet(DEVICE).advance(1).result(DEVICE, False, "pairingTimedOut").no_code(DEVICE)
    misplaced = PairingScript(rules, "pairing-exchange-responder-nonce-before-the-request-and-twice", "A sasNonce before any pairingRequest is unexpectedMessage, and so is a second one after the code: the code stays and the pairing completes", [DEVICE])
    misplaced.connect(DEVICE).nonce(DEVICE).request(DEVICE).nonce(DEVICE).nonce(DEVICE).succeed(DEVICE).trust(DEVICE)
    confirmed = PairingScript(rules, "pairing-exchange-responder-confirmation-before-the-nonce", "A pairingConfirmation before the sasNonce is unexpectedMessage, and the attempt goes on to the code and the trust", [DEVICE])
    confirmed.attempt(DEVICE).confirm(DEVICE).nonce(DEVICE).succeed(DEVICE).trust(DEVICE)
    malformed = PairingScript(rules, "pairing-exchange-responder-malformed-nonce", "A malformed sasNonce is answered with malformedMessage and ignored: the valid one after it gives the reveal and the code", [DEVICE])
    malformed.attempt(DEVICE)
    malformed.scenario.send(DEVICE, {"type": "sasNonce", "initiatorNonce": "00"}).expect_error(DEVICE, "malformedMessage")
    malformed.nonce(DEVICE)
    return [silent, misplaced, confirmed, malformed]


def trust_without_a_comparison_cases(rules):
    at_once = initiating(rules, "pairing-exchange-initiator-trusted-result-right-after-the-request", "A pairingResult true right after the own pairingRequest of a SAS pairing is unexpectedMessage: pairingResult false cancelled, no code and no trust")
    at_once.result(DEVICE, True, session=OWN_SESSION).no_code(DEVICE, OWN_SESSION).trust(DEVICE)
    with_code = initiating(rules, "pairing-exchange-initiator-trusted-result-before-the-users-answer", "A pairingResult true after the code and before the user has answered is unexpectedMessage: pairingResult false cancelled and no trust")
    with_code.initiator_exchange(DEVICE).result(DEVICE, True, session=OWN_SESSION).trust(DEVICE)
    return [at_once, with_code]


def trust_after_a_refusal_cases(rules):
    words = "After the user says that the codes do not match, a pairingConfirmation true is unexpectedMessage and a pairingResult true changes nothing"
    responder = PairingScript(rules, "pairing-exchange-responder-trust-after-the-users-refusal", f"{words}, with the device under test as the responder", [DEVICE])
    responder.shown(DEVICE).answer(DEVICE, False).confirm(DEVICE).result(DEVICE).quiet(DEVICE).trust(DEVICE)
    initiator = initiating(rules, "pairing-exchange-initiator-trust-after-the-users-refusal", f"{words}, and the device under test as the initiator closes the session")
    initiator.initiator_exchange(DEVICE).answer(DEVICE, False, OWN_SESSION).confirm(DEVICE, session=OWN_SESSION).result(DEVICE, session=OWN_SESSION).trust(DEVICE)
    return [responder, initiator]


def nonce_of_a_dead_attempt_cases(rules):
    late = PairingScript(rules, "pairing-exchange-responder-nonce-after-the-timeout", "A sasNonce that was held back until the attempt has timed out is unexpectedMessage: no sasReveal and no code", [DEVICE], test_clock=True)
    late.attempt(DEVICE).advance(EXCHANGE_WAIT_MILLISECONDS).nonce(DEVICE).no_code(DEVICE).result(DEVICE, False, "pairingTimedOut").trust(DEVICE)
    busy = PairingScript(rules, "pairing-exchange-responder-second-nonce-after-busy-once-the-place-is-free", "An attempt that got busy at its sasNonce is over: another sasNonce after the place is free again is unexpectedMessage, with no sasReveal and no code", [DEVICE, OTHER_DEVICE])
    busy.attempt(DEVICE).shown(OTHER_DEVICE).nonce(DEVICE).give_up(OTHER_DEVICE).nonce(DEVICE).no_code(DEVICE)
    return [late, busy]


def responder_close(rules, step):
    name = f"The other device closes the session after {step}, with the device under test as the responder: nothing is stored"
    name += ", and no code was shown before it existed" if step in ("pairingRequest", "sasCommitment") else ""
    script = PairingScript(rules, f"pairing-exchange-responder-close-after-{step}", name, [DEVICE])
    if step == "pairingRequest":
        script.connect(DEVICE)
        script.scenario.send(DEVICE, {"type": "pairingRequest"})
    else:
        script.attempt(DEVICE)
    if step == "sasNonce":
        script.scenario.send_exchange_value(DEVICE, "sasNonce", script.scenario.next_nonce())
    if step == "sasReveal":
        script.nonce(DEVICE)
    script.scenario.peer(DEVICE, "close")
    if step in ("pairingRequest", "sasCommitment"):
        script.no_code(DEVICE)
    return script.trust(DEVICE)


def initiator_close(rules, step):
    name = f"The other device closes the session after {step}, with the device under test as the initiator: nothing is stored"
    name += ", and no code was shown before it existed" if step != "sasReveal" else ""
    script = initiating(rules, f"pairing-exchange-initiator-close-after-{step}", name)
    nonce = script.scenario.next_nonce()
    if step == "sasCommitment":
        script.scenario.send_exchange_value(DEVICE, "sasCommitment", nonce, OWN_SESSION)
    if step == "sasNonce":
        script.commitment(DEVICE, nonce)
    if step == "sasReveal":
        script.commitment(DEVICE, nonce).reveal(DEVICE, nonce)
    script.scenario.peer(DEVICE, "close", OWN_SESSION)
    if step != "sasReveal":
        script.no_code(DEVICE, OWN_SESSION)
    return script.trust(DEVICE)


def repeated_attempt_cases(rules):
    responder = PairingScript(rules, "pairing-exchange-responder-two-attempts", "Two incoming attempts in a row: each has a commitment and a reveal of its own, so the device sends no value twice", [DEVICE])
    for session in ("first", "second"):
        responder.shown(DEVICE, session).cancel(DEVICE, session).give_up(DEVICE, session=session)
    initiator = PairingScript(rules, "pairing-exchange-initiator-two-attempts", "Two attempts that the user starts in a row: each has a sasNonce of its own, so the device sends no value twice", [DEVICE])
    for _ in range(2):
        initiator.start(DEVICE).listen(DEVICE).initiator_exchange(DEVICE).cancel(DEVICE, OWN_SESSION).result(DEVICE, False, "cancelled", OWN_SESSION)
    return [responder, initiator]


def qr_pairing_cases(rules):
    showing = PairingScript(rules, "pairing-exchange-qr-nonce-to-the-showing-device", "In QR pairing a sasNonce to the showing device is unexpectedMessage", [DEVICE], token=True)
    showing.attempt(DEVICE, token=PAIRING_TOKEN).nonce(DEVICE).result(DEVICE).trust(DEVICE)
    scanner = PairingScript(rules, "pairing-exchange-qr-commitment-to-the-scanner", "In QR pairing a sasCommitment to the scanning device is unexpectedMessage, and the pairing completes", [DEVICE])
    scanner.start(DEVICE, PAIRING_TOKEN).listen(DEVICE, PAIRING_TOKEN).commitment(DEVICE, scanner.scenario.next_nonce()).result(DEVICE, session=OWN_SESSION).trust(DEVICE)
    return [showing, scanner]


def exchange_scripts(rules):
    closes = [responder_close(rules, step) for step in EXCHANGE_STEPS] + [initiator_close(rules, step) for step in EXCHANGE_STEPS]
    refused = [*trust_without_a_comparison_cases(rules), *trust_after_a_refusal_cases(rules), *nonce_of_a_dead_attempt_cases(rules)]
    return [*initiator_cases(rules), *responder_cases(rules), *refused, *closes, *repeated_attempt_cases(rules), *qr_pairing_cases(rules)]
