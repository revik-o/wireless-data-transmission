from dataclasses import dataclass

REPEATED = "repeated"
VALID_TOKEN = "validToken"
CROSSING = "crossing"
LIMITED = "limited"
INVALID_TOKEN = "invalidToken"
PLACE_HELD = "placeHeld"
EXCHANGE = "exchange"
REQUEST_CHECKS = (REPEATED, VALID_TOKEN, CROSSING, LIMITED, INVALID_TOKEN, PLACE_HELD, EXCHANGE)
OWN_SESSION = "own"
UNKNOWN_SESSIONS_PER_FINGERPRINT = 1
UNKNOWN_SESSIONS_IN_TOTAL = 4


@dataclass(frozen=True)
class PairingRules:
    request_checks: tuple = REQUEST_CHECKS
    counted_checks: frozenset = frozenset({INVALID_TOKEN, PLACE_HELD, EXCHANGE})
    pairing_milliseconds: int = 120000
    commitment_milliseconds: int = 10000
    nonce_milliseconds: int = 10000
    reveal_milliseconds: int = 10000
    crossing_milliseconds: int = 10000
    screen_milliseconds: int = 120000
    token_ends_with_the_screen: bool = True
    reopening_ends_old_tokens: bool = True
    token_is_bound_to_its_session: bool = True
    rate_window_milliseconds: int = 60000
    requests_per_fingerprint: int = 3
    requests_of_unknown_devices: int = 10
    trusted_outside_total: bool = True
    attempts_before_pause: int = 5
    pause_counts_attempts_without_code: bool = False
    own_start_counts: bool = False
    start_resets_after_the_takeover: bool = True
    unanswered_false_result_counts: bool = True
    uncounted_attempt_breaks_the_row: bool = False
    uncounted_end_ends_the_pause: bool = False
    smaller_fingerprint_survives: bool = True
