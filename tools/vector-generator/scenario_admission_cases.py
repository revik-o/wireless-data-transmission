from message_bases import PAIRING_TOKEN
from responder_admission_reference import BINDING_DEADLINE_MILLISECONDS, DECISION_DEADLINE_MILLISECONDS, PAIRING_TIMER_MILLISECONDS, TOKEN_VALID_MILLISECONDS, UNKNOWN_SESSIONS_IN_TOTAL
from scenario_admission_script import OFFER, AdmissionScript
from scenario_pairing_cases import TRUSTED_DEVICE, WRONG_TOKEN

UNKNOWN_LABELS = tuple(f"unknown {number}" for number in range(1, UNKNOWN_SESSIONS_IN_TOTAL + 2))
FILLING_LABELS = UNKNOWN_LABELS[:UNKNOWN_SESSIONS_IN_TOTAL]
EXTRA_LABEL = UNKNOWN_LABELS[UNKNOWN_SESSIONS_IN_TOTAL]
SCANNER = "scanner"
SECOND_SCANNER = "second scanner"
RACER = "racing device"
PING_INTERVAL_MILLISECONDS = 30000
FREQUENT_PING_INTERVAL_MILLISECONDS = 10000


def token_script(identifier, name, *extra_labels):
    return AdmissionScript(identifier, name, *UNKNOWN_LABELS, SCANNER, *extra_labels, shown_token=PAIRING_TOKEN)


def token_admission_cases():
    beyond = token_script("pairing-token-admits-beyond-the-unknown-session-limit", "With all 4 unknown-session slots taken, a session whose connectionIntent carries the valid shown token is admitted and not counted: a 5th ordinary session still gets limitExceeded, and after one ordinary session closes a new one is admitted beside the token holder; the token holder then pairs with the same token")
    beyond.fill_unknown_slots(FILLING_LABELS).connect(SCANNER, token=PAIRING_TOKEN).connect(EXTRA_LABEL)
    beyond.close(FILLING_LABELS[0]).connect(EXTRA_LABEL, session="again").expect_alive(SCANNER)
    beyond.pair(SCANNER, PAIRING_TOKEN)
    other = token_script("pairing-token-admitted-session-with-another-token-in-its-request", "A session admitted beyond the full unknown-session slots by its token sends a pairingRequest with another token: pairingRejected, and the shown token stays valid for the next scanner", SECOND_SCANNER)
    other.fill_unknown_slots(FILLING_LABELS).connect(SCANNER, token=PAIRING_TOKEN).pair(SCANNER, WRONG_TOKEN)
    other.connect(SECOND_SCANNER, token=PAIRING_TOKEN).pair(SECOND_SCANNER, PAIRING_TOKEN)
    wrong = token_script("pairing-wrong-token-in-the-intent-gets-the-unknown-session-limit", "With all 4 unknown-session slots taken, a connectionIntent with a token that this device never showed gets error limitExceeded as the only record, then the close")
    wrong.fill_unknown_slots(FILLING_LABELS).connect(SCANNER, token=WRONG_TOKEN)
    expired = token_script("pairing-expired-token-in-the-intent-gets-the-unknown-session-limit", "A connectionIntent with the shown token at exactly 120,000 ms, with all 4 unknown-session slots taken: the token has expired, so limitExceeded, then the close")
    expired.advance(TOKEN_VALID_MILLISECONDS).fill_unknown_slots(FILLING_LABELS).connect(SCANNER, token=PAIRING_TOKEN)
    fresh = token_script("pairing-token-1-ms-before-expiry-admits-beyond-the-limit", "A connectionIntent with the shown token at 119,999 ms, with all 4 unknown-session slots taken, is admitted")
    fresh.advance(TOKEN_VALID_MILLISECONDS - 1).fill_unknown_slots(FILLING_LABELS).connect(SCANNER, token=PAIRING_TOKEN)
    used = token_script("pairing-used-token-in-the-intent-gets-the-unknown-session-limit", "After the shown token was used by a successful pairing, a second scanner with the same token in its connectionIntent and all 4 unknown-session slots taken gets limitExceeded", SECOND_SCANNER)
    used.connect(SCANNER, token=PAIRING_TOKEN).pair(SCANNER, PAIRING_TOKEN).fill_unknown_slots(FILLING_LABELS).connect(SECOND_SCANNER, token=PAIRING_TOKEN)
    counted = token_script("pairing-wrong-token-in-the-intent-takes-a-slot", "A connectionIntent with a wrong token is admitted into a free unknown-session slot and counted: with 3 other unknown sessions the next one gets limitExceeded, and its pairingRequest with the wrong token gets pairingRejected")
    counted.fill_unknown_slots(FILLING_LABELS[:-1]).connect(SCANNER, token=WRONG_TOKEN).connect(FILLING_LABELS[-1]).pair(SCANNER, WRONG_TOKEN)
    return [script.scenario for script in (beyond, other, wrong, expired, fresh, used, counted)]


def token_expiry_cases():
    expired = AdmissionScript("pairing-qr-expired-token", "A token read exactly 120,000 ms after it was shown has expired: the device shows the code, the clock advances, then the scanner connects and its request gets pairingRejected", SCANNER, shown_token=PAIRING_TOKEN)
    expired.advance(TOKEN_VALID_MILLISECONDS).connect(SCANNER).pair(SCANNER, PAIRING_TOKEN)
    fresh = AdmissionScript("pairing-qr-token-just-before-expiry", "A token that is 1 ms short of 120 seconds old is still valid: the device shows the code, the clock advances by 119,999 ms, then the scanner connects and is trusted", SCANNER, shown_token=PAIRING_TOKEN)
    fresh.advance(TOKEN_VALID_MILLISECONDS - 1).connect(SCANNER).pair(SCANNER, PAIRING_TOKEN)
    return [expired.scenario, fresh.scenario]


def token_session_cases():
    offer_first = token_script("pairing-token-session-that-sends-an-offer-first-is-refused", "A token-admitted session is for pairing only: a transferOffer as its first message gets error untrustedPeer and the close, and the shown token stays valid for the next scanner", SECOND_SCANNER)
    offer_first.connect(SCANNER, token=PAIRING_TOKEN).send_non_pairing_message(SCANNER, OFFER).connect(SECOND_SCANNER, token=PAIRING_TOKEN).pair(SECOND_SCANNER, PAIRING_TOKEN)
    offer_later = token_script("pairing-token-session-that-sends-an-offer-during-its-attempt-is-refused", "A token-admitted session that sends a transferOffer after the responder's pairingResult true and before its own result gets error untrustedPeer and the close; the responder keeps the trust it stored")
    offer_later.connect(SCANNER, token=PAIRING_TOKEN).pair(SCANNER, PAIRING_TOKEN, answer_result=False).send_non_pairing_message(SCANNER, OFFER).expect_trust(SCANNER, "pairing")
    single = token_script("pairing-one-token-session-per-valid-token", "The reserved slot holds one token-admitted session per valid token: a second scanner with the same token gets limitExceeded although ordinary slots are free; after the first session's pairingResult false the responder closes it at once, and the second scanner is then admitted and pairs, after which the responder closes its session once both results are exchanged", SECOND_SCANNER)
    single.connect(SCANNER, token=PAIRING_TOKEN).connect(SECOND_SCANNER, token=PAIRING_TOKEN).pair(SCANNER, WRONG_TOKEN)
    single.connect(SECOND_SCANNER, session="again", token=PAIRING_TOKEN).pair(SECOND_SCANNER, PAIRING_TOKEN, session="again")
    silent = token_script("pairing-token-session-closes-at-the-binding-deadline", "A token-admitted session that sends nothing is still open 9,999 ms after the deviceHello exchange and closed at exactly 10,000 ms")
    silent.connect(SCANNER, token=PAIRING_TOKEN).advance(BINDING_DEADLINE_MILLISECONDS - 1).expect_alive(SCANNER).advance(1)
    timer = token_script("pairing-token-session-request-at-9999-ms-moves-to-the-pairing-timer", "A token-admitted session whose pairingRequest arrives at 9,999 ms is not closed at 10,000 ms: the pairing timer takes over, and the responder, which sent pairingResult true, closes the session when the timer fires at exactly 120,000 ms after the request, still open 1 ms before, and keeps the trust it stored")
    timer.connect(SCANNER, token=PAIRING_TOKEN).advance(BINDING_DEADLINE_MILLISECONDS - 1).pair(SCANNER, PAIRING_TOKEN, answer_result=False)
    timer.advance(1).expect_alive(SCANNER).advance(PAIRING_TIMER_MILLISECONDS - 2).expect_alive(SCANNER).advance(1).expect_trust(SCANNER, "pairing")
    return [script.scenario for script in (offer_first, offer_later, single, silent, timer)]


def unknown_limit_cases():
    total = AdmissionScript("trust-fifth-unknown-session-gets-limitExceeded", "Four unknown control sessions are admitted; the 5th gets error limitExceeded as its only record after the responder check, then the close; the first four stay open, and after one closes the 5th device is admitted", *UNKNOWN_LABELS)
    total.fill_unknown_slots(FILLING_LABELS).connect(EXTRA_LABEL).expect_alive(FILLING_LABELS[0])
    total.close(FILLING_LABELS[0]).connect(EXTRA_LABEL, session="again")
    per_device = AdmissionScript("trust-second-session-of-one-unknown-device-gets-limitExceeded", "A second control session from an unknown device that already holds one gets error limitExceeded as its only record, then the close, and the first session stays open; after the first closes, the device's next session is admitted", UNKNOWN_LABELS[0])
    per_device.connect(UNKNOWN_LABELS[0], session="first").connect(UNKNOWN_LABELS[0], session="second").expect_alive(UNKNOWN_LABELS[0], session="first")
    per_device.close(UNKNOWN_LABELS[0], session="first").connect(UNKNOWN_LABELS[0], session="third")
    trusted = AdmissionScript("trust-a-trusted-device-is-not-limited-by-the-unknown-session-slots", "With all 4 unknown-session slots taken, a trusted device still opens a presence session", *FILLING_LABELS, TRUSTED_DEVICE, trusted=[TRUSTED_DEVICE])
    trusted.fill_unknown_slots(FILLING_LABELS).connect(TRUSTED_DEVICE, purpose="presence")
    return [script.scenario for script in (total, per_device, trusted)]


def identity_generation_cases():
    reset = AdmissionScript("trust-reset-identity-closes-every-session-and-a-raced-handshake", "Reset identity closes every open session at once with error untrustedPeer and the close, a trusted device's presence session and an unknown device's pairing session included; a handshake that started before the reset and sends message 3 after it is closed at the responder check with error untrustedPeer, although an unknown control session is otherwise allowed; a new handshake of that device after the reset is admitted", TRUSTED_DEVICE, UNKNOWN_LABELS[0], RACER, trusted=[TRUSTED_DEVICE])
    reset.connect(TRUSTED_DEVICE, purpose="presence").connect(UNKNOWN_LABELS[0]).pair(UNKNOWN_LABELS[0]).begin_handshake(RACER)
    reset.reset_identity().finish_handshake(RACER).connect(RACER, session="after the reset")
    reset.expect_trust(TRUSTED_DEVICE, "none").expect_trust(UNKNOWN_LABELS[0], "none")
    paused = AdmissionScript("trust-a-paused-handshake-without-a-reset-is-admitted", "A handshake that waits before message 3 and finishes without a reset in between is admitted", RACER)
    paused.begin_handshake(RACER).finish_handshake(RACER)
    return [reset.scenario, paused.scenario]


def decision_deadline_cases():
    offerer = UNKNOWN_LABELS[0]
    waiting = AdmissionScript("trust-an-unknown-offer-gets-busy-at-the-decision-deadline", "An offer from an unknown device that waits for the user's decision is still open 119,999 ms after it arrived; at exactly 120,000 ms the device answers transferDecision busy, removes the prompt and closes the session. The harness pings every 30,000 ms so that no silence timeout applies", offerer)
    waiting.connect(offerer).offer(offerer).advance_with_pings(offerer, DECISION_DEADLINE_MILLISECONDS - 1, PING_INTERVAL_MILLISECONDS).advance(1)
    pinged = AdmissionScript("trust-pings-do-not-keep-a-bound-unknown-session-open", "Ping records every 10,000 ms do not extend the decision deadline of a bound unknown session: busy and the close at exactly 120,000 ms after the offer", offerer)
    pinged.connect(offerer).offer(offerer).advance_with_pings(offerer, DECISION_DEADLINE_MILLISECONDS - FREQUENT_PING_INTERVAL_MILLISECONDS, FREQUENT_PING_INTERVAL_MILLISECONDS).advance(FREQUENT_PING_INTERVAL_MILLISECONDS)
    running = AdmissionScript("trust-an-accepted-unknown-transfer-closes-its-session-when-it-ends", "After the user accepts an unknown device's offer the decision deadline no longer applies, so the session is open past 120,000 ms after the offer (the harness pings every 30,000 ms); the running transfer bounds it, and when the sender cancels, the device answers transferCancel and closes the session as the transfer ends", offerer)
    running.connect(offerer).offer(offerer).accept(offerer).advance_with_pings(offerer, DECISION_DEADLINE_MILLISECONDS, PING_INTERVAL_MILLISECONDS).cancel_transfer(offerer)
    return [script.scenario for script in (waiting, pinged, running)]
