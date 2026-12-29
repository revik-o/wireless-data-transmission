from message_bases import PAIRING_TOKEN
from pairing_rules import OWN_SESSION
from pairing_script import NEW_TOKEN, PairingScript
from responder_admission_reference import TOKEN_VALID_MILLISECONDS, UNKNOWN_SESSIONS_IN_TOTAL

FIRST = "first device"
SECOND = "second device"
THIRD = "third device"
SCANNER = "scanner"
FILLING_DEVICES = tuple(f"stranger {number}" for number in range(1, UNKNOWN_SESSIONS_IN_TOTAL + 1))


def old_token_in_a_request(rules):
    script = PairingScript(rules, "pairing-place-old-token-after-the-screen-closed-and-opened-again", "The token of a closed pairing screen is a wrong one, after the close and again after the screen has opened with a new code: pairingRejected both times, and the new token pairs", [FIRST, SECOND, THIRD], token=True)
    script.pairing_screen(False).attempt(FIRST, token=PAIRING_TOKEN).give_up(FIRST, "pairingRejected")
    script.pairing_screen(True, NEW_TOKEN).attempt(SECOND, token=PAIRING_TOKEN).give_up(SECOND, "pairingRejected")
    return script.attempt(THIRD, token=NEW_TOKEN).result(THIRD).trust(THIRD).trust(FIRST).trust(SECOND)


def old_token_in_the_intent(rules):
    script = PairingScript(rules, "pairing-place-old-token-in-the-intent-gets-the-unknown-session-limit", "With all 4 unknown-session slots taken, a connectionIntent with the token of a closed pairing screen gets limitExceeded, after the close and again after the screen has opened with a new code, whose token is admitted", [*FILLING_DEVICES, SCANNER], token=True, test_clock=True)
    for label in FILLING_DEVICES:
        script.connect(label).alive(label)
    script.pairing_screen(False).connect(SCANNER, token=PAIRING_TOKEN)
    script.pairing_screen(True, NEW_TOKEN).connect(SCANNER, "again", PAIRING_TOKEN)
    script.connect(SCANNER, "new code", NEW_TOKEN).request(SCANNER, "new code", NEW_TOKEN)
    return script.result(SCANNER, session="new code").trust(SCANNER)


def close_before_the_answer_of_the_scanner(rules):
    script = PairingScript(rules, "pairing-place-screen-closes-between-the-trusted-result-and-the-answer", "The screen closes after the showing device's trusted true and before the scanner's result: the session stays and the pairing completes", [SCANNER], token=True)
    script.connect(SCANNER, token=PAIRING_TOKEN).request(SCANNER, token=PAIRING_TOKEN)
    return script.pairing_screen(False).alive(SCANNER).result(SCANNER).trust(SCANNER)


def stranger_until_the_screen_closes(rules):
    script = PairingScript(rules, "pairing-place-trusted-only-stranger-until-the-screen-closes-at-120-seconds", "With visibility trustedOnly the screen admits a stranger 119,999 ms after it opened and has closed at 120,000 ms, when the next stranger gets untrustedPeer; the attempt that runs goes on", [FIRST, SECOND], visibility="trustedOnly", test_clock=True)
    script.advance(TOKEN_VALID_MILLISECONDS - 1).attempt(FIRST).advance(1).connect(SECOND)
    return script.nonce(FIRST).succeed(FIRST).trust(FIRST)


def start_after_the_own_trusted_result_by_code(rules):
    script = PairingScript(rules, "pairing-place-start-after-the-own-trusted-result-by-code", "After the device has sent trusted true for a compared code and the peer sends no result, a start by the user closes that session and goes out at once, and the trust stays", [FIRST, SECOND])
    script.shown(FIRST).confirm(FIRST).answer(FIRST)
    return script.start(SECOND).listen(SECOND).initiator_exchange(SECOND).trust(FIRST)


def start_after_the_own_trusted_result_by_qr_code(rules):
    script = PairingScript(rules, "pairing-place-start-after-the-own-trusted-result-by-qr-code", "After the showing device has sent trusted true and the scanner sends no result, a scan by the user closes that session and goes out at once, and the trust stays", [FIRST, SECOND], token=True)
    script.attempt(FIRST, token=PAIRING_TOKEN).start(SECOND, token=NEW_TOKEN).listen(SECOND, token=NEW_TOKEN).trust(FIRST)
    return script.result(SECOND, session=OWN_SESSION).trust(SECOND)


def screen_scripts(rules):
    return [
        old_token_in_a_request(rules),
        old_token_in_the_intent(rules),
        close_before_the_answer_of_the_scanner(rules),
        stranger_until_the_screen_closes(rules),
        start_after_the_own_trusted_result_by_code(rules),
        start_after_the_own_trusted_result_by_qr_code(rules),
    ]
