# WP-1.2t reviews

## Engineer report summary (wdt-test-engineer, 2026-12-29)

- 90 new cases: `pairing-exchange.json` 22, `pairing-order.json` 17, `pairing-place.json` 32, `pairing-crossing.json` 13, `own-key.json` 6. Every sentence of section 11 item 19 has a case (table in the report; b/c of the check order cannot both fit). No existing vector file or case changed. About 1,375 hand-written lines.
- New format, defined in the vectors README: `expect noConnection`, `localState shownCode.shown: false`, `pairingAttempt: "timedOut"`; no new peer or local action. Harness rules: order of `expect` per session, `close` waits for the end of the device, one source address per peer.
- 15 planted errors in copies, all caught; late pairing and nonce timers survived at first, fixed by constants of the cases' own.
- 410 generator tests, `--check` and the schema test pass; Rust 778 and Kotlin conformance suites pass, because neither plays the new files yet. Can be pushed alone. WP-1.3p and WP-1.4c add the files to their players; the Rust harness plays the initiator only.
- For review: the checks in `tests/test_scenarios.py` that assume a complete code exchange cover only the six earlier sets now; a new check over all sets requires the three messages before any code.

Unclear sentences, sent to the architect:
1. Item 19 says that the own start against an answered attempt gets `busy`; the table of 4.8 says that the user cancels first (followed: 4.8).
2. "After each kind of `pairingResult` false ... each goes on" cannot hold for `busy` while another attempt holds the place (those cases run after it ended).
3. Whether closing the pairing screen invalidates the shown token (assumed: it stays valid, 4.5).
4. Whether a QR attempt "ends with trust" when a late false removes it (assumed: no).
5. 4.7 rule 3 could cover a second crossing request on a new session (followed: item 19, `busy` or `rateLimited`).

## Architect (wdt-architect, opus, 2026-12-29)

Vectors right on 1, 2, 4 and 5; wrong on 3, which becomes D-94.
1. The user cancels an answered attempt first (`cancelled`, never `busy`); after the own `trusted` true a start closes that session and the trust stays (4.8 rule 6).
2. `busy` never frees the place.
3. D-94: closing the pairing screen ends the token. An app out of sight counts as closed; a confirmation on top, lost focus or a rotation does not.
4. A late false means "ended without trust": a code attempt counts toward the pause, a QR attempt changes nothing. An attempt counts when it gives up the place, and uncounted attempts in between do not break the row. A start sets the count to 0 after its own takeover.
5. A repeat is only a second request on the session of its attempt; on a new session every check runs.

Label "2026-12-29, WP-1.2t"; all vector files are generated again and pushed together with the documents. No change of messages, schemas or wire format.
Cases to change (`pairing-place.json`): `pairing-pause-6th-request-after-5-attempts-of-each-end` (a false after both users confirmed in place of the takeover; leave the `pairingResult` of the mismatch unanswered); `pairing-pause-spares-trusted-devices-and-valid-tokens` (without `qrCode` and the token step, renamed); `pairing_reference.py` (the closed screen ends the token; the count goes to 0 after the takeover). New: the old token after close and after reopening, in `pairingRequest` (also on a session it admitted) and in `connectionIntent`; 5 counted attempts with one without a code in between; a start that takes over, then 4 attempts and one more. The README needs `qrCode` only with an open screen.

## Security review of the text, round 1 (wdt-security-reviewer, opus, 2026-12-29): REQUEST_CHANGES

Blocking, both PROTOCOL.md 4.5:
- B1: "pairing screen" and "out of sight" are not precise and partly cannot be built (Wayland does not tell a client that it is minimized; the desktop has a panel with two tabs; lock and other workspaces unnamed). A locked or minimized computer keeps a valid, self-renewing token for hours. Fix: one definition, open while "Show code" is the chosen view; Android closes at `onStop` except for a configuration change; desktop closes when hidden, closed, reported minimized or locked, and when a token expires while the window has no focus; then a new code needs a click.
- B2: a request of a stranger that opens over the code could count as leaving, so a stranger could end every token. Fix: nothing that a peer causes closes the screen.

Non-blocking: N1 the pause lasts until the count is 0 again; N2 an attempt that holds the place as the user's own start never counts; N3 token 2 on a session of token 1: `pairingRejected`, named in line b; N4 start after the own `trusted` true: graceful close, place free at the close request; N5 token in memory only, a crashed WebView counts as closed; N6 the use of the token decides; N7 "sees which device was paired" promises too much, show the fingerprint, keep the notice; N8 keep the display on for the first token; N9 Windows: "until it has shown this", cost of 0.86 MB; N10 the figures for small records are a lower bound, and what stops them.

Vectors beyond the list: screen closes after the token was accepted and before the scanner's result; old token on an admitted session with the rate used up; token 2 on a session of token 1; a stranger's offer and a code request while the screen is open; three exchanges begun before the pause, one of which ends with trust; a code shown while open and ended after the close, and the reverse; crossing and picked attempts that end without trust; a second request after `pairingResult` false; start after the own `trusted` true with a silent peer, by code and by QR.

No way found to avoid the count; no hole in the counting; "at most 3" right.

Direction (orchestrator): architect fixes B1, B2 and N1 to N10 in one pass.

## Architect, fix round 1 of the text (2026-12-29)

B1, B2 and N1 to N10 fixed; no finding was wrong. Beyond the proposal: a code no longer renews itself, each opening gives one code for at most 120 s (Q-73, default yes); this replaces the focus rule. Six-digit pairing: the waiting user opens "Show code" too, unless visibility is `everyone`; "Scan code" keeps nothing reachable.

Cases, final list. Change in `place`:
1. `pairing-pause-6th-request-after-5-attempts-of-each-end`: ends by peer, cancel, timer, mismatch (false never answered), late false after both confirmed; 6th `rateLimited`; screen opens, let in.
2. `pairing-pause-spares-trusted-devices-and-valid-tokens`, renamed, no `qrCode`: trusted device let in, wrong token `rateLimited`.
New in `order`:
3. Token session, screen closes, its token: `pairingRejected`.
4. The same with the rate used up: `rateLimited`.
5. New token on a session of the old one: `pairingRejected`; the new token then pairs another device.
6. Second request after an unanswered false: no answer, not counted.
New in `place`:
7. Old token after close, and again after reopening: `pairingRejected` both times.
8. Old token in `connectionIntent`, 4 places taken: `limitExceeded`.
9. Screen closes between `trusted` true and the scanner's result: pairing completes.
10. `trustedOnly`: stranger let in at 119,999 ms, `untrustedPeer` at 120,000 ms.
11., 12. Start after the own `trusted` true with a silent peer, by code and by QR: the start goes out at once, trust stays.
13. 5 counted attempts with one without a code in between: `rateLimited`.
14. A start takes over a shown code, then 4 attempts: the next is let in.
15. Two exchanges begun before the pause: both get codes; the first ends without trust (new request `rateLimited`), the second with trust (new request let in).
16. A code shown while open and ended after the close, then 4 more: `rateLimited`.
17. The reverse, then 4 after the close: let in.
New in `crossing`: 18., 19. A crossing and a picked attempt end without trust, then 4 more: the next is let in.
Tests of the app only: every closing event and non-event of 4.5; nothing a peer sends closes the screen; no renewal and no reopening on return; display kept on; the notice; nothing in saved state.
Harness: `openPairingScreen` takes the token (5, 7); the README sentence on `connectionIntent` without tokens changes. `pairing_reference.py`: close and 120 s end the token, reset after a takeover, own starts never count, a token bound to its session, start after `trusted` true.

For WP-1.3p: `session_guard.rs` lets any valid token skip the rate on a token session; line b allows only the token of that session. FU-127: `docs/features/PAIRING.md` 2.1 still says that a code renews itself.

## Security review of the text, confirmation (wdt-security-reviewer, opus, 2026-12-29): APPROVE

All findings closed; the 120-second limit contradicts nothing and gives a stranger nothing. Four wording points, added without a new round: P1 the screen is closed after the device has slept (4.5); P2 "has stopped every use that has not happened yet" (10); P3 going to the Devices screen also sets the count to 0 (D-94); P4 the session layer only looks at the token, the pairing service checks and uses it in one step (ARCHITECTURE.md section 4). One more test for P1: sleep longer than 120 s, then the old token is wrong and the listener of a hidden device is closed.
As built, P1 differs a little: the 120 seconds run on a clock that counts sleep, so a shorter sleep leaves only the rest of the time; it is a test of each language (section 11 item 36), not a vector.

## Engineer, second pass (2026-12-29)

- 107 new cases (exchange 22, order 21, place 43, crossing 15, own key 6); items 1 to 19 of the list done. No existing case of `pairing.json` or `trust.json` changed; 303 vector files change the label only (checked by the orchestrator).
- Harness: `openPairingScreen` takes an optional `token`; `setup.pairingScreenOpen` true means opened at the start of the case, closing after 120,000 ms; `qrCode` only with an open screen.
- 10 planted errors for the new rules, all caught in copies.
- 410 generator tests, `--check`, schema test, style gate, Rust 778 tests, Kotlin conformance 40, protocol 135, crypto 80, session 5: 0 failed. The generator job (limit 10 minutes) became faster: a cached key derivation, 110 + 37 s here against 195 + 43 s before.
- Unclear: item 19 "a start by the user after the own `trusted` true, by code and by QR code": the attempt or the new start; the cases cover code then code and QR then QR.
- About 1,620 hand-written lines.

## Code review of the vectors, round 1 (wdt-code-reviewer, sonnet, 2026-12-29): REQUEST_CHANGES

No wrong expected outcome: an independent model written from PROTOCOL.md matches exchange, order, place and crossing; own key and the timer edges checked by hand. 410 generator tests, Rust 778 and Kotlin conformance pass; can be pushed alone.

Blocking:
- B1 `pairing-crossing-two-control-sessions-{smaller,larger}`: `connectToPeer` without a `sendDatagram` before, so the device has no address. Add the announcement.
- B2 README, for the `-before-its-own-request` and `pick-a-device` cases: `startPairing {peer}` without `qrToken` must be defined as a picked device with a known fingerprint (or announce first and use `deviceFingerprint`).
- B3 No code attempt ends by a plain close: "not counted" and "keeps the place" after such an end change no case. At least one of the 5 attempts ends by `close` alone, then the next code is shown, then `rateLimited`.
- B4 `pairing-crossing-{smaller,larger}-before-its-own-request`: no check of the pairing timer that starts with the request that goes on. Advance 5,000 ms between start and request, then 119,999 and 120,000 ms.
- B5 `pairing-rate-window-ends-at-60000-ms`: counting the refused request changes no case. After `advance(1)` three wrong-token requests; the third would get `rateLimited`.

Non-blocking: a QR attempt with a late false that is counted changes no case; "the own start has failed before there was a session" has no case; README "two cases of `pairing.json` 12" is one with 12 and one with 11; `PairingDevice` of about 400 lines is worth a split, `quick` and `strange` are unclear names; the new sets check the presence of the exchange, not its order (covered by the reference).

Directions (orchestrator): security review of the vectors first, then all findings in one pass.

## Security review of the vectors, round 1 (wdt-security-reviewer, opus, 2026-12-29): REQUEST_CHANGES

An implementation that passes all cases could still have a hole. Missing cases:
- S1 Trust without a code, device as the initiator: the picked impostor answers `pairingRequest` with `pairingResult` `trusted` true, once right after the request and once after the code without an answer of the user. `unexpectedMessage`, `pairingResult` false `cancelled`, no trust; in the first case no code.
- S2 Trust after a refusal, both roles: the user says "Codes don't match", then the peer sends `sasConfirmed` true and `pairingResult` true. `unexpectedMessage` for the first, no message for the second (as the initiator the device closes), trust `none`.
- S3 Code of a dead attempt: a held back `sasNonce` after `pairingTimedOut`, and after `busy` once the place is free. `unexpectedMessage`, no `sasReveal`, no code.
- S4 Second code for one start: `duplicateSession` after the own `sasNonce` and the code, then a `pairingRequest`. `busy`, no `sasCommitment`, no trust.
- S5 Offers and requests counted together: 1 offer and 2 requests of one stranger, then a request; 3 offers and 7 requests of several, then one more. `rateLimited` both times.
- S6 A pause does not run out: in the case of 5 attempts advance 600,000 ms, then a request. `rateLimited`.
- S7 A request without a token on a token session: `untrustedPeer`, then the close, also after the screen has closed (the architect confirms it in section 8).

Demands for WP-1.3p (in the brief): after a `pairingResult`, sent or received, every message of the exchange is `unexpectedMessage`; a token session takes no request without a token; the crossing answer is false once the own `sasNonce` is queued, also after `duplicateSession`, and when the fingerprint of the picked device is not known yet; one counter for offers and requests.

Demands for WP-1.3q, and the same for WP-1.4c and WP-1.4e:
- The user's answer names the attempt whose code was on the screen; an answer to another attempt sends nothing and gives no trust. The view never exchanges a code under active buttons.
- Only the path of the scanner stores trust on a received `trusted` true. A second `pairingConfirmation` of the peer never counts as the user's.
- A trusted device that is removed during its new attempt stays removed: neither a late false nor the end of the session restores or stores trust.
- Two sessions with the same token at the same moment: exactly one is paired.

Sound: token after use, close and expiry; the first value of commitment and nonce; rotating keys against the total rate; the own key; a confirmation of the peer that comes first.

Architect (2026-12-29): S7 confirmed (4.8 rule 1, section 8), the answer of the user belongs to the shown attempt (4.8 rule 3, ARCHITECTURE.md section 4: an identifier for each attempt), after the own `pairingResult` a `pairingConfirmation` is `unexpectedMessage` (4.8 rule 5), item 19 has S1 to S7. For WP-1.3p: `session_guard.rs` answers a request without a token on a token session with `pairingRejected` today; it must be `untrustedPeer`, before the rate is checked.

## Engineer, fix pass (2026-12-29)

- All findings fixed; 119 cases: exchange 28, order 24, place 45, crossing 16, own key 6. B1, B2 announcements (also in the 2 older cancel and timeout cases of `pairing.json`, the only older cases that changed); B3 and S6 in `pairing-pause-6th-request-after-5-attempts-of-each-end`; B4 with 4,000 ms in place of 5,000, because an unanswered handshake fails at 5,000 ms (4.2); B5; S1, S2, S3 in exchange; S4 in crossing; S5, S7 in order; the QR attempt with a late false and the own start that fails before a session in place.
- The reference is split by concern (seven `pairing_*.py`), vectors byte-identical after the split.
- 15 of 15 planted errors caught. 410 generator tests, `--check`, schema test, style gate, Rust 778, Kotlin suites: 0 failed. Generator job 164 s here (limit 10 minutes). About 1,850 hand-written lines.
- Open: nothing says whether a device opens `presence` by itself when a trusted peer is announced (the B1 cases expect nothing about it).

## Code review, confirmation (wdt-code-reviewer, sonnet, 2026-12-29): APPROVE

The independent model, extended by the new and changed cases, matches PROTOCOL.md on all of them; the planted errors of B3, B4, B5, S1, S3, S5, S7, the QR late false and the failed own start each change a case. For WP-1.2u: `pairing_reference.py` `offer()` counts offers of trusted devices too, section 8 limits only those of unknown devices (no case sends one today).

## Security review, confirmation (wdt-security-reviewer, opus, 2026-12-29): APPROVE after one fix

S1 to S7 stop the attacks, the text additions open nothing new, the brief of WP-1.3p is complete. Blocking: the harness sent `duplicateSession` with a transfer identifier (`pairing_script.py:162`), which makes it a transfer error (6.2); four crossing cases. Fix without the identifier, and a generator check over all sets. Wording of 4.8 rule 3: an answer belongs to the attempt that was on the screen when it was given, with or without a code. No further round needed when only those four cases change.

## Last fix, confirmed by the orchestrator (2026-12-29)

Compared with a copy from before: only `duplicateSession` in four cases of `pairing-crossing.json` lost its transfer identifier. New test over all sets; the old line planted in a copy fails it. 411 generator tests, `--check`, style gate, Rust 778, Kotlin conformance 40: 0 failed. No implementation has played the new files yet (WP-1.3p, WP-1.3q, WP-1.4c, WP-1.4e).
