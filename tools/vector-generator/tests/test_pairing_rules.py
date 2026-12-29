import unittest
from dataclasses import replace

from pairing_reference import PairingDevice
from pairing_rules import CROSSING, EXCHANGE, INVALID_TOKEN, LIMITED, PLACE_HELD, REPEATED, REQUEST_CHECKS, VALID_TOKEN, PairingRules
from scenario_catalog import RULE_SETS

VERDICTS = {
    "exchange-initiator-no-commitment-for-10-seconds": "request quiet pairingTimedOut closed",
    "exchange-initiator-no-reveal-for-10-seconds": "request sasNonce quiet pairingTimedOut closed",
    "exchange-responder-no-nonce-for-10-seconds": "sasCommitment quiet pairingTimedOut",
    "exchange-initiator-wrong-reveal": "request sasNonce sasMismatch closed",
    "exchange-initiator-second-commitment": "request sasNonce unexpectedMessage confirmed trusted closed",
    "exchange-qr-commitment-to-the-scanner": "request unexpectedMessage trusted closed",
    "order-c-before-d-crossing-request-over-the-rate": "pairingRejected " * 10 + "noConnection exchange confirmed trusted",
    "rate-trusted-device-is-outside-the-total": "pairingRejected " * 13 + "rateLimited closed",
    "crossing-timer-starts-with-the-own-request": "request duplicateSession closed sasNonce quiet pairingTimedOut closed",
    "crossing-duplicate-session-before-the-other-request": "request exchange quiet pairingTimedOut",
    "crossing-duplicate-session-after-the-other-request": "request closed exchange quiet pairingTimedOut",
    "order-a-repeated-request-is-ignored": "exchange quiet cancelled exchange quiet cancelled exchange quiet cancelled rateLimited closed",
    "order-a-before-b-repeated-request-with-the-valid-token": "exchange quiet busy trusted",
    "order-b-busy-token-stays-valid-and-does-not-count": "exchange confirmed busy " + "pairingRejected " * 9 + "cancelled trusted",
    "order-c-second-crossing-request-below-the-rate": "request duplicateSession closed busy",
    "order-c-crossing-request-does-not-count": "pairingRejected " * 9 + "noConnection sasCommitment busy rateLimited closed",
    "order-e-before-f-wrong-token-while-the-place-is-held": "exchange pairingRejected",
    "order-d-before-f-request-over-the-rate-while-the-place-is-held": "exchange " + "pairingRejected " * 9 + "rateLimited closed",
    "order-f-busy-request-counts": "exchange busy busy busy rateLimited closed",
    "order-g-request-that-starts-an-exchange-counts": "sasCommitment sasCommitment sasCommitment rateLimited closed",
    "rate-window-ends-at-60000-ms": "pairingRejected " * 3 + "rateLimited closed " + "pairingRejected " * 3,
    "place-two-exchanges-side-by-side": "sasCommitment exchange busy confirmed trusted",
    "place-start-takes-over-an-unanswered-code": "exchange busy request sasNonce",
    "place-start-after-cancel-of-an-answered-attempt": "exchange confirmed cancelled request sasNonce",
    "place-qr-pairing-answers-an-incoming-nonce-with-busy": "sasCommitment trusted busy",
    "place-after-sasMismatch-then-token": "exchange confirmed sasMismatch trusted",
    "place-after-busy-then-request": "exchange busy request cancelled closed exchange",
    "crossing-smaller-before-its-own-request": "noConnection exchange busy confirmed trusted quiet closed",
    "crossing-larger-before-its-own-request": "noConnection exchange busy confirmed trusted quiet closed",
    "crossing-smaller-after-its-own-request": "request duplicateSession closed sasNonce busy confirmed trusted closed",
    "crossing-larger-after-its-own-request": "request closed exchange busy confirmed trusted",
    "crossing-duplicate-session-and-no-request": "request busy timedOut exchange",
    "crossing-request-after-the-own-nonce": "request sasNonce busy confirmed trusted closed",
    "crossing-pick-a-device-whose-attempt-runs-without-a-code": "sasCommitment noConnection busy sasReveal confirmed trusted",
    "order-a-repeated-request-after-an-unanswered-false-result": "exchange cancelled quiet exchange cancelled quiet exchange cancelled quiet rateLimited closed",
    "order-b-token-of-a-closed-screen-on-the-session-that-it-admitted": "pairingRejected closed",
    "order-d-token-of-a-closed-screen-over-the-rate": "pairingRejected " * 10 + "rateLimited closed",
    "order-b-new-token-on-a-session-that-the-old-one-admitted": "pairingRejected closed trusted",
    "place-old-token-after-the-screen-closed-and-opened-again": "pairingRejected pairingRejected trusted",
    "place-old-token-in-the-intent-gets-the-unknown-session-limit": "limitExceeded closed limitExceeded closed trusted closed",
    "place-screen-closes-between-the-trusted-result-and-the-answer": "trusted closed",
    "place-trusted-only-stranger-until-the-screen-closes-at-120-seconds": "sasCommitment untrustedPeer closed sasReveal confirmed trusted",
    "place-start-after-the-own-trusted-result-by-code": "exchange confirmed trusted closed request sasNonce",
    "place-start-after-the-own-trusted-result-by-qr-code": "trusted closed request trusted closed",
    "pause-counts-across-an-attempt-without-a-code": "exchange cancelled " * 2 + "sasCommitment " + "exchange cancelled " * 3 + "rateLimited closed",
    "pause-exchanges-begun-before-it-get-their-codes": "exchange cancelled " * 4 + "sasCommitment exchange cancelled rateLimited closed sasReveal confirmed trusted exchange",
    "pause-counts-an-attempt-that-ends-after-the-screen-closed": "exchange cancelled " * 5 + "rateLimited closed",
    "exchange-initiator-trusted-result-right-after-the-request": "request unexpectedMessage cancelled closed",
    "exchange-initiator-trusted-result-before-the-users-answer": "request sasNonce unexpectedMessage cancelled closed",
    "exchange-responder-trust-after-the-users-refusal": "exchange confirmed sasMismatch unexpectedMessage quiet",
    "exchange-initiator-trust-after-the-users-refusal": "request sasNonce confirmed sasMismatch unexpectedMessage closed",
    "exchange-responder-nonce-after-the-timeout": "sasCommitment pairingTimedOut unexpectedMessage",
    "exchange-responder-second-nonce-after-busy-once-the-place-is-free": "sasCommitment exchange busy cancelled unexpectedMessage",
    "crossing-duplicate-session-after-the-own-code": "request sasNonce busy",
    "order-request-without-a-token-on-a-token-session": "untrustedPeer closed untrustedPeer closed " + "pairingRejected " * 3,
    "order-rate-offers-and-requests-of-one-device-count-together": "sasCommitment pairingRejected pairingRejected rateLimited closed",
    "order-rate-offers-and-requests-of-strangers-count-together": "sasCommitment " * 3 + "pairingRejected " * 7 + "rateLimited closed",
    "pause-does-not-count-a-qr-attempt-whose-trust-is-taken-back": "trusted " + "exchange cancelled " * 4 + "exchange",
    "place-own-start-that-fails-before-a-session-frees-the-place": "exchange",
}
PAUSED_LONG = "pause-6th-request-after-5-attempts-of-each-end"
REFUSED_AFTER_PAUSE = ("pause-6th-request-after-5-attempts-of-each-end", "pause-ends-when-the-user-starts-pairing", "pause-spares-trusted-devices", "pause-counts-across-an-attempt-without-a-code", "pause-exchanges-begun-before-it-get-their-codes", "pause-counts-an-attempt-that-ends-after-the-screen-closed")
NEVER_PAUSED = ("pause-does-not-count-attempts-without-a-code", "pause-counts-nothing-while-the-screen-is-open", "pause-counts-only-attempts-in-a-row", "pause-does-not-count-trusted-devices", "pause-a-start-that-takes-over-a-code-leaves-no-count", "pause-does-not-count-an-attempt-that-ends-while-the-screen-is-open", "crossing-a-crossed-attempt-without-trust-does-not-count", "crossing-a-picked-attempt-without-trust-does-not-count", "pause-does-not-count-a-qr-attempt-whose-trust-is-taken-back")
TIMERS = ("pairing", "commitment", "nonce", "reveal", "crossing", "screen")


def scripts_of(rules=PairingRules()):
    return [script for scripts in RULE_SETS.values() for script in scripts(rules)]


def verdict_of(expected):
    message = expected.get("message", {})
    if message.get("type") == "pairingResult":
        return "trusted" if message["trusted"] else message["failureReason"]
    if message:
        return {"pairingRequest": "request", "pairingConfirmation": "confirmed"}[message["type"]]
    if "error" in expected:
        return expected["error"]["code"]
    for key, word in (("noConnection", "noConnection"), ("sessionClosed", "closed"), ("noMessage", "quiet"), ("sasMessage", expected.get("sasMessage"))):
        if key in expected:
            return word
    return "timedOut" if expected.get("localState", {}).get("pairingAttempt") == "timedOut" else None


def verdicts(scenario):
    words = " ".join(filter(None, (verdict_of(step["expect"]) for step in scenario.steps if "expect" in step)))
    return words.replace("sasCommitment sasReveal", "exchange")


def documents_of(rules=PairingRules()):
    return {script.scenario.identifier: script.scenario.to_document() for script in scripts_of(rules)}


def changed_by(rules):
    expected = documents_of()
    return {document["name"] for identifier, document in documents_of(rules).items() if document.get("steps") != expected.get(identifier, {}).get("steps")}


def swapped(first, second):
    checks = list(REQUEST_CHECKS)
    left, right = checks.index(first), checks.index(second)
    checks[left], checks[right] = second, first
    return replace(PairingRules(), request_checks=tuple(checks))


class PairingRuleVectorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts = scripts_of()
        cls.scenarios = {script.scenario.identifier.removeprefix("pairing-"): script.scenario for script in cls.scripts}

    def test_no_script_uses_a_session_that_the_reference_has_closed(self):
        self.assertEqual([], [(script.scenario.identifier, script.device.misuses) for script in self.scripts if script.device.misuses])

    def test_the_verdicts_of_the_protocol(self):
        for identifier, expected in VERDICTS.items():
            with self.subTest(identifier=identifier):
                self.assertEqual(expected.strip(), verdicts(self.scenarios[identifier]))

    def test_a_pause_refuses_with_rate_limited_and_what_is_not_counted_never_pauses(self):
        for identifier in REFUSED_AFTER_PAUSE:
            with self.subTest(identifier=identifier):
                self.assertEqual(2 if identifier == PAUSED_LONG else 1, verdicts(self.scenarios[identifier]).split().count("rateLimited"))
        for identifier in NEVER_PAUSED:
            with self.subTest(identifier=identifier):
                self.assertNotIn("rateLimited", verdicts(self.scenarios[identifier]))
                self.assertTrue(verdicts(self.scenarios[identifier]).endswith("exchange"))

    def test_every_neighbouring_pair_of_checks_that_can_both_fit_is_told_apart(self):
        for first, second in ((REPEATED, VALID_TOKEN), (CROSSING, LIMITED), (LIMITED, INVALID_TOKEN), (INVALID_TOKEN, PLACE_HELD), (PLACE_HELD, EXCHANGE), (VALID_TOKEN, LIMITED), (CROSSING, PLACE_HELD)):
            with self.subTest(first=first, second=second):
                self.assertTrue(changed_by(swapped(first, second)))

    def test_a_timer_that_is_1_ms_off_changes_a_case(self):
        for field in [f"{timer}_milliseconds" for timer in TIMERS] + ["rate_window_milliseconds"]:
            for difference in (-1, 1):
                with self.subTest(field=field, difference=difference):
                    self.assertTrue(changed_by(replace(PairingRules(), **{field: getattr(PairingRules(), field) + difference})))

    def test_each_planted_error_of_the_rules_changes_its_case(self):
        rules = PairingRules()
        planted = (
            ("busy is not counted", replace(rules, counted_checks=rules.counted_checks - {PLACE_HELD}), "A request that gets busy counts"),
            ("a trusted device among the strangers", replace(rules, trusted_outside_total=False), "The requests of a trusted device are outside"),
            ("a pause that counts an attempt without a code", replace(rules, pause_counts_attempts_without_code=True), "5 attempts that never had a code"),
            ("the wrong fingerprint survives a crossing", replace(rules, smaller_fingerprint_survives=False), "Both users start at once, the device under test has the smaller fingerprint and has sent"),
            ("a pause after 4", replace(rules, attempts_before_pause=4), "An attempt of a trusted device does not count"),
            ("a pause after 6", replace(rules, attempts_before_pause=6), "After 5 attempts of strangers"),
            ("4 requests of one device", replace(rules, requests_per_fingerprint=4), "The 4th pairingRequest within a minute"),
            ("11 requests of strangers", replace(rules, requests_of_unknown_devices=11), "A request over the rate while the place is held"),
            ("a token that survives the close", replace(rules, token_ends_with_the_screen=False), "The token of a closed pairing screen is a wrong one"),
            ("a token that works again after reopening", replace(rules, reopening_ends_old_tokens=False), "The token of a closed pairing screen is a wrong one"),
            ("a session that takes another token", replace(rules, token_is_bound_to_its_session=False), "A session that a token admitted takes only that token"),
            ("an own start that counts", replace(rules, own_start_counts=True), "An attempt that crossed with the user's own start"),
            ("a picked attempt that counts", replace(rules, own_start_counts=True), "An attempt of a device that the user picked"),
            ("a reset before the takeover", replace(rules, start_resets_after_the_takeover=False), "A start by the user sets the count to 0 after the takeover"),
            ("an uncounted attempt that breaks the row", replace(rules, uncounted_attempt_breaks_the_row=True), "An attempt without a code breaks no row"),
            ("a pause that an uncounted end ends", replace(rules, uncounted_end_ends_the_pause=True), "During a pause a trusted device is let in"),
            ("an attempt that counts only when the peer answers", replace(rules, unanswered_false_result_counts=False), "After 5 attempts of strangers"),
        )
        for label, mutated, prefix in planted:
            with self.subTest(label=label):
                self.assertTrue([name for name in changed_by(mutated) if name.startswith(prefix)])

    def test_the_new_format_is_used_where_the_readme_says(self):
        steps = [step for scenario in self.scenarios.values() for step in scenario.steps if "expect" in step]

        self.assertTrue(any(step["expect"].get("noConnection") for step in steps))
        self.assertTrue(any(step["expect"].get("localState", {}).get("shownCode", {}).get("shown") is False for step in steps))

    def test_a_device_refuses_a_session_over_the_limit_of_unknown_devices_and_a_start_against_an_answered_attempt(self):
        device = PairingDevice(PairingRules(), [], True, None, None)
        device.connect(("first", None), "a")
        device.connect(("first", "again"), "a")
        device.request(("first", None))
        device.nonce_received(("first", None))
        device.answer(("first", None), True)
        device.start("second", "b")

        self.assertEqual(2, len(device.misuses))


if __name__ == "__main__":
    unittest.main()
