from message_bases import PAIRING_TOKEN
from pairing_rules import OWN_SESSION
from pairing_script import NEW_TOKEN, OWN_IDENTITY_LABEL, RATE_WINDOW_MILLISECONDS, PairingScript
from scenario_builder import peer_fingerprint
from scenario_pairing_cases import BINDING_REQUESTS_IN_TOTAL, BINDING_REQUESTS_PER_FINGERPRINT, WRONG_TOKEN

FIRST = "first device"
SECOND = "second device"
TRUSTED = "trusted device"
STRANGERS = tuple(f"stranger {number}" for number in range(1, 5))


def peer_with_fingerprint(is_wanted):
    own = peer_fingerprint(OWN_IDENTITY_LABEL)
    return next(label for label in (f"peer {number}" for number in range(1, 100)) if is_wanted(peer_fingerprint(label), own))


def larger_peer():
    return peer_with_fingerprint(lambda peer, own: peer > own)


def smaller_peer():
    return peer_with_fingerprint(lambda peer, own: peer < own)


def wrong_token_request(script, label):
    return script.attempt(label, token=WRONG_TOKEN).give_up(label, "pairingRejected")


def stranger_requests(script, count, labels=STRANGERS):
    for number in range(count):
        wrong_token_request(script, labels[number // 3])
    return script


def line_a_cases(rules):
    ignored = PairingScript(rules, "pairing-order-a-repeated-request-is-ignored", "A repeated pairingRequest on its own session gets no answer and does not count: after three attempts that each repeat it, only the 4th request is over the rate", [FIRST], test_clock=True)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        ignored.attempt(FIRST).nonce(FIRST).request(FIRST).quiet(FIRST).give_up(FIRST)
    ignored.attempt(FIRST)
    token = PairingScript(rules, "pairing-order-a-before-b-repeated-request-with-the-valid-token", "A repeated request that carries the valid token is still a repeat: ignored, the code stays, and the token is unused, so the next device with it takes over", [FIRST, SECOND], token=True)
    token.shown(FIRST).request(FIRST, token=PAIRING_TOKEN).quiet(FIRST).attempt(SECOND, token=PAIRING_TOKEN).result(SECOND).trust(SECOND).trust(FIRST)
    return [ignored, token]


def repeat_after_a_false_result(rules):
    script = PairingScript(rules, "pairing-order-a-repeated-request-after-an-unanswered-false-result", "A second pairingRequest on its session after a pairingResult false that the peer has not answered gets no answer and does not count: after three such attempts only the 4th request is over the rate", [FIRST], test_clock=True)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        script.attempt(FIRST).nonce(FIRST).cancel(FIRST).request(FIRST).quiet(FIRST).give_up(FIRST)
    return script.attempt(FIRST)


def token_session_cases(rules):
    closed = PairingScript(rules, "pairing-order-b-token-of-a-closed-screen-on-the-session-that-it-admitted", "A token ends with the pairing screen, also on a session that it admitted: a pairingRequest with it gets pairingResult false pairingRejected, and the responder closes the session", [FIRST], token=True)
    closed.connect(FIRST, token=PAIRING_TOKEN).pairing_screen(False).request(FIRST, token=PAIRING_TOKEN).trust(FIRST)
    over = PairingScript(rules, "pairing-order-d-token-of-a-closed-screen-over-the-rate", "The token of a closed screen on the session that it admitted, with the rate used up, gets error rateLimited", [*STRANGERS, FIRST], token=True, test_clock=True)
    over.connect(FIRST, token=PAIRING_TOKEN)
    stranger_requests(over, BINDING_REQUESTS_IN_TOTAL)
    over.pairing_screen(False).request(FIRST, token=PAIRING_TOKEN).trust(FIRST)
    bound = PairingScript(rules, "pairing-order-b-new-token-on-a-session-that-the-old-one-admitted", "A session that a token admitted takes only that token: the token of the next opening gets pairingRejected on it, stays valid and pairs another device", [FIRST, SECOND], token=True)
    bound.connect(FIRST, token=PAIRING_TOKEN).pairing_screen(False).pairing_screen(True, NEW_TOKEN).request(FIRST, token=NEW_TOKEN).trust(FIRST)
    bound.attempt(SECOND, token=NEW_TOKEN).result(SECOND).trust(SECOND)
    return [closed, over, bound]


def request_without_a_token_on_a_token_session(rules):
    script = PairingScript(rules, "pairing-order-request-without-a-token-on-a-token-session", "A pairingRequest without a token as the first message of a session that a token admitted gets error untrustedPeer and the close, before and after the pairing screen has closed, and does not count: three requests of the same device are still answered", [FIRST], token=True, test_clock=True)
    script.connect(FIRST, token=PAIRING_TOKEN).request(FIRST)
    script.connect(FIRST, "after the close", PAIRING_TOKEN).pairing_screen(False).request(FIRST, "after the close")
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        wrong_token_request(script, FIRST)
    return script


def offers_and_requests_of_one_device(rules):
    script = PairingScript(rules, "pairing-order-rate-offers-and-requests-of-one-device-count-together", "Offers and pairing requests of one unknown device count together: after 1 offer and 2 requests within a minute the next request gets rateLimited", [FIRST], test_clock=True)
    script.connect(FIRST).offer(FIRST).close(FIRST)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT - 1):
        wrong_token_request(script, FIRST)
    return script.attempt(FIRST)


def offers_and_requests_in_total(rules):
    script = PairingScript(rules, "pairing-order-rate-offers-and-requests-of-strangers-count-together", "Offers and pairing requests of unknown devices count together in total: after 3 offers and 7 requests of several devices within a minute the next request gets rateLimited", [*STRANGERS, FIRST], test_clock=True)
    offering = STRANGERS[:3]
    for label in offering:
        script.connect(label).offer(label).close(label)
    for label in (*offering, *offering, STRANGERS[3]):
        wrong_token_request(script, label)
    return script.attempt(FIRST)


def line_b_cases(rules):
    accepted = PairingScript(rules, "pairing-order-b-accepted-token-does-not-count", "A request with the valid token does not count: after 9 requests of strangers and a QR pairing, the 10th request of a stranger is still under the rate", [*STRANGERS, FIRST], token=True, test_clock=True)
    stranger_requests(accepted, BINDING_REQUESTS_IN_TOTAL - 1)
    accepted.attempt(FIRST, token=PAIRING_TOKEN).result(FIRST).close(FIRST)
    wrong_token_request(accepted, STRANGERS[3])
    held = PairingScript(rules, "pairing-order-b-busy-token-stays-valid-and-does-not-count", "A valid token while the place is held by an answered attempt gets busy, stays valid and does not count: the 10th request of a stranger is still under the rate, and after the attempt ends the token pairs", [*STRANGERS, FIRST, SECOND], token=True, test_clock=True)
    held.shown(FIRST).answer(FIRST).attempt(SECOND, token=PAIRING_TOKEN).give_up(SECOND, "busy")
    stranger_requests(held, BINDING_REQUESTS_IN_TOTAL - 1, STRANGERS)
    held.cancel(FIRST).give_up(FIRST).attempt(SECOND, token=PAIRING_TOKEN).result(SECOND).trust(SECOND)
    return [accepted, held]


def crossing_over_the_rate(rules):
    peer = smaller_peer()
    let_in = PairingScript(rules, "pairing-order-c-before-d-crossing-request-over-the-rate", "The crossing request of the device with which the user is starting SAS pairing is let in although 10 requests of strangers have used up the rate", [*STRANGERS, peer], identity=True, test_clock=True)
    stranger_requests(let_in, BINDING_REQUESTS_IN_TOTAL)
    let_in.start(peer).attempt(peer).nonce(peer).succeed(peer).trust(peer)
    return let_in


def second_crossing_request(rules, filled, suffix, verdict):
    peer = larger_peer()
    script = PairingScript(rules, f"pairing-order-c-second-crossing-request-{suffix}", f"A second crossing request after the same start is not let in: {verdict}", [*STRANGERS, peer], identity=True, test_clock=True)
    stranger_requests(script, filled)
    script.start(peer).listen(peer).attempt(peer)
    return script.attempt(peer, "again")


def crossing_does_not_count(rules):
    peer = smaller_peer()
    script = PairingScript(rules, "pairing-order-c-crossing-request-does-not-count", "A crossing request does not count: after 9 requests of strangers and the crossing one, the next stranger is under the rate and gets busy, and only the one after it is over", [*STRANGERS, peer, FIRST], identity=True, test_clock=True)
    stranger_requests(script, BINDING_REQUESTS_IN_TOTAL - 1)
    script.start(peer).attempt(peer)
    return script.attempt(STRANGERS[3]).give_up(STRANGERS[3], "busy").attempt(FIRST)


def place_and_rate_cases(rules):
    below = PairingScript(rules, "pairing-order-e-before-f-wrong-token-while-the-place-is-held", "A wrong token below the rate while the place is held gets pairingRejected, not busy", [FIRST, SECOND], token=True)
    below.shown(FIRST).attempt(SECOND, token=WRONG_TOKEN).give_up(SECOND, "pairingRejected")
    over = PairingScript(rules, "pairing-order-d-before-f-request-over-the-rate-while-the-place-is-held", "A request over the rate while the place is held gets rateLimited, not busy", [*STRANGERS, FIRST, SECOND], test_clock=True)
    over.shown(FIRST)
    stranger_requests(over, BINDING_REQUESTS_IN_TOTAL - 1)
    over.attempt(SECOND)
    busy = PairingScript(rules, "pairing-order-f-busy-request-counts", "A request that gets busy counts toward the rate: after three of them the 4th request of the same device gets rateLimited", [FIRST, SECOND], test_clock=True)
    busy.shown(FIRST)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        busy.attempt(SECOND).give_up(SECOND, "busy")
    busy.attempt(SECOND)
    started = PairingScript(rules, "pairing-order-g-request-that-starts-an-exchange-counts", "A request that starts the code exchange counts toward the rate, also when no code comes of it: the 4th within a minute gets rateLimited", [FIRST], test_clock=True)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        started.attempt(FIRST).close(FIRST)
    started.attempt(FIRST)
    return [below, over, busy, started]


def trusted_rate_cases(rules):
    let_in = PairingScript(rules, "pairing-rate-trusted-device-after-10-requests-of-strangers", "After 10 requests of strangers in a minute a trusted device is let in", [*STRANGERS, TRUSTED], trusted=[(TRUSTED, "pairing")], test_clock=True)
    stranger_requests(let_in, BINDING_REQUESTS_IN_TOTAL)
    let_in.shown(TRUSTED)
    outside = PairingScript(rules, "pairing-rate-trusted-device-is-outside-the-total", "The requests of a trusted device are outside the total of 10: after three of them, 10 requests of strangers are still answered, and only the 11th is over the rate", [*STRANGERS, TRUSTED], trusted=[(TRUSTED, "pairing")], test_clock=True)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        wrong_token_request(outside, TRUSTED)
    stranger_requests(outside, BINDING_REQUESTS_IN_TOTAL)
    outside.attempt(STRANGERS[3], token=WRONG_TOKEN)
    cases = [let_in, outside]
    for source, words in (("pairing", "by pairing"), ("incomingOffer", "from an incoming offer")):
        fourth = PairingScript(rules, f"pairing-rate-4th-request-of-a-device-trusted-{source}", f"The 4th pairingRequest within a minute from a device trusted {words} gets rateLimited", [TRUSTED], trusted=[(TRUSTED, source)], test_clock=True)
        for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
            fourth.attempt(TRUSTED).nonce(TRUSTED).cancel(TRUSTED).give_up(TRUSTED)
        fourth.attempt(TRUSTED)
        cases.append(fourth)
    return cases


def window_case(rules):
    window = PairingScript(rules, "pairing-rate-window-ends-at-60000-ms", "A request 59,999 ms after three others is over the rate and does not count; 1 ms later the three have left the window and three more are answered", [FIRST], test_clock=True)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        wrong_token_request(window, FIRST)
    window.advance(RATE_WINDOW_MILLISECONDS - 1).attempt(FIRST, token=WRONG_TOKEN)
    window.advance(1)
    for number in range(BINDING_REQUESTS_PER_FINGERPRINT):
        wrong_token_request(window, FIRST)
    return window


def order_scripts(rules):
    return [
        *line_a_cases(rules),
        repeat_after_a_false_result(rules),
        request_without_a_token_on_a_token_session(rules),
        offers_and_requests_of_one_device(rules),
        offers_and_requests_in_total(rules),
        *token_session_cases(rules),
        *line_b_cases(rules),
        crossing_over_the_rate(rules),
        second_crossing_request(rules, 0, "below-the-rate", "below the rate it gets busy"),
        second_crossing_request(rules, BINDING_REQUESTS_IN_TOTAL, "over-the-rate", "over the rate it gets rateLimited"),
        crossing_does_not_count(rules),
        *place_and_rate_cases(rules),
        *trusted_rate_cases(rules),
        window_case(rules),
    ]
