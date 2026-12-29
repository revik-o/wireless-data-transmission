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
