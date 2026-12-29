from message_bases import PAIRING_TOKEN
from pairing_rules import OWN_SESSION
from pairing_script import ATTEMPTS_BEFORE_PAUSE, CROSSING_WAIT_MILLISECONDS, PairingScript
from scenario_announcement import announced
from scenario_pairing_cases import ATTEMPT_MILLISECONDS
from scenario_pairing_order_cases import larger_peer, smaller_peer
from scenario_pairing_place_cases import STRANGERS, attempts_without_trust

SCANNER = "scanner"
STRANGER = "stranger"
DEVICE = "first device"
CROSSING_DELAY_MILLISECONDS = 5000
DELAY_WITHIN_THE_HANDSHAKE_MILLISECONDS = 4000
SIDES = {"smaller": larger_peer, "larger": smaller_peer}


def crossing_script(rules, identifier, name, peer, *extra, test_clock=False):
    return PairingScript(rules, identifier, name, [peer, *extra], token=True, identity=True, test_clock=test_clock)


def token_gets_busy(script):
    return script.attempt(SCANNER, token=PAIRING_TOKEN).give_up(SCANNER, "busy")


def crossing_before_the_own_request(rules, side):
    peer = SIDES[side]()
    script = crossing_script(rules, f"pairing-crossing-{side}-before-its-own-request", f"Both users start at once, the device under test has the {side} fingerprint and has not sent its pairingRequest: it takes the incoming attempt, gives up its own connection, and the attempt holds the place as the user's own start; the pairing timer starts with the request that goes on, 4,000 ms after the start", peer, SCANNER, test_clock=True)
    script.start(peer).advance(DELAY_WITHIN_THE_HANDSHAKE_MILLISECONDS).attempt(peer).nonce(peer)
    token_gets_busy(script)
    script.confirm(peer).answer(peer)
    return script.advance(ATTEMPT_MILLISECONDS - 1).quiet(peer).advance(1).trust(peer)


def crossing_after_the_own_request(rules, side):
    peer = SIDES[side]()
    outcome = "answers the other request with duplicateSession and its own attempt goes on" if side == "smaller" else "takes the incoming attempt and closes its own session without a pairingResult"
    script = crossing_script(rules, f"pairing-crossing-{side}-after-its-own-request", f"Both users start at once, the device under test has the {side} fingerprint and has sent its pairingRequest: it {outcome}; one attempt with one code holds the place as the user's own start", peer, SCANNER)
    script.start(peer).listen(peer).attempt(peer)
    if side == "smaller":
        script.initiator_exchange(peer)
        token_gets_busy(script)
        return script.succeed(peer, OWN_SESSION).trust(peer)
    script.nonce(peer)
    token_gets_busy(script)
    return script.succeed(peer).trust(peer)


def fire_the_pairing_timer(script, peer, started_at, session=None):
    remaining = started_at + ATTEMPT_MILLISECONDS - script.device.clock_milliseconds
    script.advance(remaining - 1).quiet(peer, session).advance(1)
    return script.result(peer, False, "pairingTimedOut", session).trust(peer)


def duplicate_session_after_the_code(rules):
    peer = smaller_peer()
    script = crossing_script(rules, "pairing-crossing-duplicate-session-after-the-own-code", "duplicateSession after the device under test has sent its sasNonce and shown its code: the own start holds the place for the crossing timer, so a request of the same device gets busy and no second sasCommitment, and nothing is trusted", peer)
    script.start(peer).listen(peer).initiator_exchange(peer).duplicate_session(peer)
    return script.attempt(peer, "again").give_up(peer, "busy", "again").trust(peer)


def timer_of_the_surviving_own_request(rules):
    peer = larger_peer()
    script = crossing_script(rules, "pairing-crossing-timer-starts-with-the-own-request", "The device under test has the smaller fingerprint, so its own request goes on: the pairing timer starts with that request, not with the crossing one 5,000 ms later", peer, test_clock=True)
    script.start(peer).listen(peer).advance(CROSSING_DELAY_MILLISECONDS).attempt(peer).initiator_exchange(peer)
    return fire_the_pairing_timer(script, peer, 0, OWN_SESSION)


def timer_of_the_incoming_request(rules, duplicate_first):
    peer = smaller_peer()
    order = "before" if duplicate_first else "after"
    script = crossing_script(rules, f"pairing-crossing-duplicate-session-{order}-the-other-request", f"The device under test has the larger fingerprint and duplicateSession arrives {order} the other request: one attempt with one code, and the pairing timer starts with the request that goes on, 5,000 ms after the own one", peer, test_clock=True)
    script.start(peer).listen(peer)
    if duplicate_first:
        script.duplicate_session(peer).advance(CROSSING_DELAY_MILLISECONDS).attempt(peer)
    else:
        script.advance(CROSSING_DELAY_MILLISECONDS).attempt(peer).duplicate_session(peer)
    script.nonce(peer)
    return fire_the_pairing_timer(script, peer, CROSSING_DELAY_MILLISECONDS)


def crossing_timer(rules):
    peer = smaller_peer()
    script = crossing_script(rules, "pairing-crossing-duplicate-session-and-no-request", "duplicateSession and then no request: at 9,999 ms the attempt still holds the place and a stranger gets busy, at 10,000 ms it has timed out and the next stranger is let in", peer, STRANGER, SCANNER, test_clock=True)
    script.start(peer).listen(peer).duplicate_session(peer).advance(CROSSING_WAIT_MILLISECONDS - 1)
    script.attempt(STRANGER).give_up(STRANGER, "busy").advance(1).timed_out()
    return script.shown(SCANNER)


def crossing_after_the_nonce(rules):
    peer = smaller_peer()
    script = crossing_script(rules, "pairing-crossing-request-after-the-own-nonce", "The same request after the device under test has sent its sasNonce is not joined: it gets busy and the own attempt goes on", peer)
    nonce = script.scenario.next_nonce()
    script.start(peer).listen(peer).commitment(peer, nonce).attempt(peer).give_up(peer, "busy")
    return script.reveal(peer, nonce).succeed(peer, OWN_SESSION).trust(peer)


def picked_while_running(rules, with_code):
    stage = "with-a-code" if with_code else "without-a-code"
    words = "with its code shown" if with_code else "before its code"
    script = PairingScript(rules, f"pairing-crossing-pick-a-device-whose-attempt-runs-{stage}", f"The user picks a device whose own incoming attempt runs, {words}: no new session, and the attempt holds the place as the user's own start, so a valid token gets busy", [DEVICE, SCANNER], token=True)
    script.attempt(DEVICE)
    if with_code:
        script.nonce(DEVICE)
    token_gets_busy(script.start(DEVICE))
    if not with_code:
        script.nonce(DEVICE)
    return script.succeed(DEVICE).trust(DEVICE)


def not_counted(script, peer):
    script.give_up(peer)
    attempts_without_trust(script, STRANGERS[:ATTEMPTS_BEFORE_PAUSE - 1])
    return script.shown(STRANGERS[ATTEMPTS_BEFORE_PAUSE - 1])


def crossed_attempt_without_trust(rules):
    peer = larger_peer()
    script = PairingScript(rules, "pairing-crossing-a-crossed-attempt-without-trust-does-not-count", "An attempt that crossed with the user's own start and ends without trust does not count: after it and 4 attempts of strangers, the next stranger is let in", [peer, *STRANGERS], screen_open=False, identity=True, test_clock=True)
    return not_counted(script.start(peer).attempt(peer).nonce(peer), peer)


def picked_attempt_without_trust(rules):
    script = PairingScript(rules, "pairing-crossing-a-picked-attempt-without-trust-does-not-count", "An attempt of a device that the user picked and that ends without trust does not count: after it and 4 attempts of strangers, the next stranger is let in", [DEVICE, *STRANGERS], screen_open=False, test_clock=True)
    return not_counted(script.shown(DEVICE).start(DEVICE), DEVICE)


def two_control_sessions(rules, side):
    peer = SIDES[side]()
    script = PairingScript(rules, f"pairing-crossing-two-control-sessions-{side}", f"Two control sessions without a first message, opened by the two devices, are no duplicates, also when the device under test has the {side} fingerprint: both stay", [peer], trusted=[(peer, "pairing")], identity=True)
    scenario = announced(script.scenario, peer)
    scenario.local("connectToPeer", deviceFingerprint=scenario.setup["peers"][0]["deviceFingerprint"], connectionPurpose="control")
    scenario.peer(peer, "listen", OWN_SESSION, connectionPurpose="control")
    scenario.connect(peer, "control")
    for session in (OWN_SESSION, None):
        script.alive(peer, session).quiet(peer, session)
    for session in (OWN_SESSION, None):
        script.alive(peer, session)
    return script


def crossing_scripts(rules):
    return [
        *(crossing_before_the_own_request(rules, side) for side in SIDES),
        *(crossing_after_the_own_request(rules, side) for side in SIDES),
        timer_of_the_surviving_own_request(rules),
        *(timer_of_the_incoming_request(rules, duplicate_first) for duplicate_first in (True, False)),
        crossing_timer(rules),
        crossing_after_the_nonce(rules),
        duplicate_session_after_the_code(rules),
        *(picked_while_running(rules, with_code) for with_code in (True, False)),
        *(two_control_sessions(rules, side) for side in SIDES),
        crossed_attempt_without_trust(rules),
        picked_attempt_without_trust(rules),
    ]
