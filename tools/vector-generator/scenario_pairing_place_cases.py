from message_bases import PAIRING_TOKEN
from pairing_rules import OWN_SESSION
from pairing_script import ATTEMPTS_BEFORE_PAUSE, EXCHANGE_WAIT_MILLISECONDS, NEW_TOKEN, PEER_REASON, RATE_WINDOW_MILLISECONDS, PairingScript
from scenario_pairing_screen_cases import screen_scripts
from scenario_builder import peer_fingerprint
from scenario_pairing_cases import ATTEMPT_MILLISECONDS, WRONG_TOKEN

FIRST = "first device"
SECOND = "second device"
THIRD = "third device"
TRUSTED = "trusted device"
FOLLOW_UPS = {
    "request": "a new request is let in",
    "token": "a valid token pairs",
    "start": "the user starts pairing with another device",
}
STRANGERS = tuple(f"stranger {number}" for number in range(1, 7))
PAUSE_PROBE_MILLISECONDS = 600000
LATE_STRANGERS = ("late stranger 1", "late stranger 2")


def follow_up(script, kind):
    if kind == "request":
        return script.shown(THIRD)
    if kind == "token":
        return script.attempt(THIRD, token=PAIRING_TOKEN).result(THIRD).trust(THIRD)
    return script.start(THIRD).listen(THIRD)


def held_by_nothing(rules, kind):
    script = PairingScript(rules, f"pairing-place-silent-stranger-then-{kind}", f"A stranger that sends no sasNonce holds nothing: {FOLLOW_UPS[kind]}", [FIRST, THIRD], token=True)
    return follow_up(script.attempt(FIRST), kind)


def rejected_request(script):
    script.attempt(FIRST, token=WRONG_TOKEN)


def mismatched_attempt(script):
    script.shown(FIRST).answer(FIRST, codes_match=False)


def cancelled_attempt(script):
    script.shown(FIRST).cancel(FIRST)


def timed_out_attempt(script):
    script.start(FIRST).listen(FIRST).advance(EXCHANGE_WAIT_MILLISECONDS)


def taken_over_attempt(script):
    script.shown(FIRST).start(SECOND).listen(SECOND).cancel(SECOND, OWN_SESSION).result(SECOND, False, "cancelled", OWN_SESSION)


FALSE_RESULTS = {
    "pairingRejected": rejected_request,
    "sasMismatch": mismatched_attempt,
    "cancelled": cancelled_attempt,
    "pairingTimedOut": timed_out_attempt,
    "busy": taken_over_attempt,
}


def freed_place(rules, reason, kind):
    name = f"After pairingResult false {reason} to a device that never answers it, the place is free at once: {FOLLOW_UPS[kind]}"
    if reason == "busy":
        name = f"A device that never answers its busy holds nothing once the attempt that took over has ended: {FOLLOW_UPS[kind]}"
    script = PairingScript(rules, f"pairing-place-after-{reason}-then-{kind}", name, [FIRST, SECOND, THIRD], token=True, test_clock=True)
    FALSE_RESULTS[reason](script)
    return follow_up(script, kind)


def side_by_side(rules):
    two = PairingScript(rules, "pairing-place-two-exchanges-side-by-side", "Two exchanges run side by side: the second sasNonce gets pairingResult false busy and no sasReveal, and the first attempt completes", [FIRST, SECOND])
    two.attempt(FIRST).attempt(SECOND).nonce(FIRST).nonce(SECOND).no_code(SECOND).give_up(SECOND, "busy").succeed(FIRST).trust(FIRST).trust(SECOND)
    return two


def user_start_cases(rules):
    unanswered = PairingScript(rules, "pairing-place-start-takes-over-an-unanswered-code", "The user's own start takes over an attempt whose code is not answered: the old initiator gets busy", [FIRST, SECOND])
    unanswered.shown(FIRST).start(SECOND).listen(SECOND).give_up(FIRST, "busy").initiator_exchange(SECOND).trust(FIRST)
    answered = PairingScript(rules, "pairing-place-start-after-cancel-of-an-answered-attempt", "Against an attempt that the user has answered, the user cancels it first and then starts: cancelled goes to the old initiator, never busy", [FIRST, SECOND])
    answered.shown(FIRST).answer(FIRST).cancel(FIRST).give_up(FIRST).start(SECOND).listen(SECOND).initiator_exchange(SECOND)
    return [unanswered, answered]


def held_place_cases(rules):
    token = PairingScript(rules, "pairing-place-own-start-answers-a-valid-token-with-busy", "While the user's own start holds the place, a valid token gets busy", [FIRST, SECOND], token=True)
    token.start(FIRST).listen(FIRST).attempt(SECOND, token=PAIRING_TOKEN).give_up(SECOND, "busy").initiator_exchange(FIRST).trust(SECOND)
    own = PairingScript(rules, "pairing-place-own-start-answers-an-incoming-nonce-with-busy", "An exchange that began before the user's own start gets busy at its sasNonce, and no sasReveal", [FIRST, SECOND])
    own.attempt(FIRST).start(SECOND).listen(SECOND).nonce(FIRST).no_code(FIRST).give_up(FIRST, "busy")
    answered = PairingScript(rules, "pairing-place-answered-attempt-answers-another-nonce-with-busy", "While an answered attempt holds the place, the sasNonce of another exchange gets busy and no sasReveal", [FIRST, SECOND])
    answered.attempt(SECOND).shown(FIRST).answer(FIRST).nonce(SECOND).no_code(SECOND).give_up(SECOND, "busy")
    showing = PairingScript(rules, "pairing-place-qr-pairing-answers-an-incoming-nonce-with-busy", "While QR pairing holds the place, the sasNonce of an exchange that began before gets busy and no sasReveal", [FIRST, SECOND], token=True)
    showing.attempt(FIRST).attempt(SECOND, token=PAIRING_TOKEN).nonce(FIRST).no_code(FIRST).give_up(FIRST, "busy").result(SECOND).trust(SECOND)
    return [token, own, answered, showing]


def ended_by_the_peer(script, label):
    script.shown(label).give_up(label)


def ended_by_a_cancel(script, label):
    script.shown(label).cancel(label).give_up(label)


def ended_by_the_timer(script, label):
    script.shown(label).advance(ATTEMPT_MILLISECONDS).give_up(label, "pairingTimedOut")


def ended_by_a_plain_close(script, label):
    script.shown(label).close(label)


def ended_by_an_unanswered_mismatch(script, label):
    script.shown(label).answer(label, codes_match=False)


def ended_by_a_late_false_result(script, label):
    script.shown(label).confirm(label).answer(label).result(label, False, PEER_REASON).close(label).trust(label)


def attempts_without_trust(script, labels):
    for label in labels:
        ended_by_the_peer(script, label)


def pause_of_each_end(rules):
    script = PairingScript(rules, "pairing-pause-6th-request-after-5-attempts-of-each-end", "After 5 attempts of strangers that had a code and brought no trust, ended by a close without a result, by a cancel, by the timer, by a mismatch whose result the peer never answers and by a pairingResult false after both users confirmed, the next request gets rateLimited, also 600,000 ms later, until the pairing screen opens", [*STRANGERS], screen_open=False, test_clock=True)
    ends = (ended_by_a_plain_close, ended_by_a_cancel, ended_by_the_timer, ended_by_an_unanswered_mismatch, ended_by_a_late_false_result)
    for label, end in zip(STRANGERS, ends):
        end(script, label)
    script.attempt(STRANGERS[5]).advance(PAUSE_PROBE_MILLISECONDS).attempt(STRANGERS[5], "much later")
    script.pairing_screen(True).shown(STRANGERS[5], "after the screen")
    return script


def paused_script(rules, identifier, name, *extra, trusted=()):
    script = PairingScript(rules, identifier, name, [*STRANGERS, *extra], trusted=trusted, screen_open=False, test_clock=True)
    attempts_without_trust(script, STRANGERS[:ATTEMPTS_BEFORE_PAUSE])
    return script


def one_without_a_code_in_between(rules):
    script = PairingScript(rules, "pairing-pause-counts-across-an-attempt-without-a-code", "An attempt without a code breaks no row: 5 attempts that had a code and brought no trust, with one without a code in between, pause strangers", [*STRANGERS], screen_open=False, test_clock=True)
    attempts_without_trust(script, STRANGERS[:2])
    script.attempt(STRANGERS[5]).close(STRANGERS[5])
    attempts_without_trust(script, STRANGERS[2:ATTEMPTS_BEFORE_PAUSE])
    return script.attempt(STRANGERS[5])


def start_that_takes_over(rules):
    script = PairingScript(rules, "pairing-pause-a-start-that-takes-over-a-code-leaves-no-count", "A start by the user sets the count to 0 after the takeover that it causes: after it and 4 attempts without trust, a stranger is let in", [*STRANGERS, FIRST], screen_open=False, test_clock=True)
    script.shown(STRANGERS[0]).start(FIRST).listen(FIRST).give_up(STRANGERS[0], "busy")
    script.cancel(FIRST, OWN_SESSION).result(FIRST, False, "cancelled", OWN_SESSION)
    attempts_without_trust(script, STRANGERS[1:ATTEMPTS_BEFORE_PAUSE])
    return script.shown(STRANGERS[5])


def exchanges_begun_before_the_pause(rules):
    script = PairingScript(rules, "pairing-pause-exchanges-begun-before-it-get-their-codes", "Two exchanges begun before the pause both get their code: the one that ends without trust is the 5th and a new request gets rateLimited, and the one that ends with trust ends the pause", [*STRANGERS, *LATE_STRANGERS], screen_open=False, test_clock=True)
    attempts_without_trust(script, STRANGERS[:ATTEMPTS_BEFORE_PAUSE - 1])
    script.attempt(STRANGERS[4]).attempt(STRANGERS[5]).nonce(STRANGERS[4]).give_up(STRANGERS[4])
    script.attempt(LATE_STRANGERS[0])
    script.nonce(STRANGERS[5]).succeed(STRANGERS[5]).trust(STRANGERS[5])
    return script.shown(LATE_STRANGERS[1])


def code_shown_before_the_screen_closes(rules):
    script = PairingScript(rules, "pairing-pause-counts-an-attempt-that-ends-after-the-screen-closed", "An attempt whose code was shown while the pairing screen was open and that ends after the close counts: with 4 more the next request gets rateLimited", [*STRANGERS], test_clock=True)
    script.shown(STRANGERS[0]).pairing_screen(False).give_up(STRANGERS[0])
    attempts_without_trust(script, STRANGERS[1:ATTEMPTS_BEFORE_PAUSE])
    return script.attempt(STRANGERS[5])


def code_shown_before_the_screen_opens(rules):
    script = PairingScript(rules, "pairing-pause-does-not-count-an-attempt-that-ends-while-the-screen-is-open", "An attempt whose code was shown while the pairing screen was closed and that ends while it is open does not count: with 4 more after the close a stranger is let in", [*STRANGERS], screen_open=False, test_clock=True)
    script.shown(STRANGERS[0]).pairing_screen(True).give_up(STRANGERS[0]).pairing_screen(False)
    attempts_without_trust(script, STRANGERS[1:ATTEMPTS_BEFORE_PAUSE])
    return script.shown(STRANGERS[5])


def qr_attempt_whose_trust_is_taken_back(rules):
    script = PairingScript(rules, "pairing-pause-does-not-count-a-qr-attempt-whose-trust-is-taken-back", "A QR pairing whose trust a late pairingResult false takes back changes nothing for the pause: after it and 4 attempts of strangers without trust, the next stranger is let in", [*STRANGERS], token=True, test_clock=True)
    script.attempt(STRANGERS[0], token=PAIRING_TOKEN).pairing_screen(False).result(STRANGERS[0], False, PEER_REASON).close(STRANGERS[0]).trust(STRANGERS[0])
    attempts_without_trust(script, STRANGERS[1:ATTEMPTS_BEFORE_PAUSE])
    return script.shown(STRANGERS[5])


def own_start_that_fails(rules):
    script = PairingScript(rules, "pairing-place-own-start-that-fails-before-a-session-frees-the-place", "A start by the user that fails before there is a session, here because the key is not the one of the scanned code, frees the place at once: an incoming request gets its code", [FIRST, SECOND, THIRD])
    script.start(SECOND, token=NEW_TOKEN, fingerprint_in_the_code=peer_fingerprint(THIRD)).handshake_fails(SECOND)
    return script.shown(FIRST)


def pause_cases(rules):
    started = paused_script(rules, "pairing-pause-ends-when-the-user-starts-pairing", "A pause ends when the user starts pairing: a stranger is refused before and let in after", FIRST)
    started.attempt(STRANGERS[5]).start(FIRST).listen(FIRST).cancel(FIRST, OWN_SESSION).result(FIRST, False, "cancelled", OWN_SESSION).shown(STRANGERS[5], "after the start")
    spared = paused_script(rules, "pairing-pause-spares-trusted-devices", "During a pause a trusted device is let in, its attempt without trust ends nothing, and a wrong token of a stranger gets rateLimited", TRUSTED, trusted=[(TRUSTED, "incomingOffer")])
    spared.shown(TRUSTED).give_up(TRUSTED).attempt(STRANGERS[5], token=WRONG_TOKEN)
    codeless = PairingScript(rules, "pairing-pause-does-not-count-attempts-without-a-code", "5 attempts that never had a code do not pause strangers", [*STRANGERS], screen_open=False, test_clock=True)
    for label in STRANGERS[:ATTEMPTS_BEFORE_PAUSE]:
        codeless.attempt(label).close(label)
    codeless.shown(STRANGERS[5])
    screen = PairingScript(rules, "pairing-pause-counts-nothing-while-the-screen-is-open", "Nothing is counted while the pairing screen is open: after 5 such attempts and the screen closed, a stranger is let in", [*STRANGERS], test_clock=True)
    attempts_without_trust(screen, STRANGERS[:ATTEMPTS_BEFORE_PAUSE])
    screen.pairing_screen(False).shown(STRANGERS[5])
    row = PairingScript(rules, "pairing-pause-counts-only-attempts-in-a-row", "An attempt that ends with trust sets the count back to 0: 4 attempts without trust, a pairing, 4 more, and the next stranger is let in", [*STRANGERS, FIRST], screen_open=False, test_clock=True)
    attempts_without_trust(row, STRANGERS[:ATTEMPTS_BEFORE_PAUSE - 1])
    row.shown(FIRST).succeed(FIRST).close(FIRST).advance(RATE_WINDOW_MILLISECONDS)
    attempts_without_trust(row, STRANGERS[:ATTEMPTS_BEFORE_PAUSE - 1])
    row.shown(STRANGERS[5])
    trusted = PairingScript(rules, "pairing-pause-does-not-count-trusted-devices", "An attempt of a trusted device does not count among the strangers: after 4 of strangers and one of a trusted device, a stranger is let in", [*STRANGERS, TRUSTED], trusted=[(TRUSTED, "incomingOffer")], screen_open=False, test_clock=True)
    attempts_without_trust(trusted, [*STRANGERS[:ATTEMPTS_BEFORE_PAUSE - 1], TRUSTED])
    trusted.shown(STRANGERS[5])
    later = (qr_attempt_whose_trust_is_taken_back, one_without_a_code_in_between, start_that_takes_over, exchanges_begun_before_the_pause, code_shown_before_the_screen_closes, code_shown_before_the_screen_opens)
    return [pause_of_each_end(rules), started, spared, codeless, screen, row, trusted, *(build(rules) for build in later)]


def place_scripts(rules):
    return [
        *(held_by_nothing(rules, kind) for kind in FOLLOW_UPS),
        side_by_side(rules),
        *user_start_cases(rules),
        *held_place_cases(rules),
        *(freed_place(rules, reason, kind) for reason in FALSE_RESULTS for kind in FOLLOW_UPS),
        *pause_cases(rules),
        *screen_scripts(rules),
        own_start_that_fails(rules),
    ]
