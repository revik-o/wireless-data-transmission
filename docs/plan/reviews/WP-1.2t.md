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
