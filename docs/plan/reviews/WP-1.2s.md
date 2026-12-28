# WP-1.2s reviews

## Engineer report summary (wdt-test-engineer, 2026-12-28)

- 12 codes; `sas/commitment-checks.json` with 2 valid and 10 refused, each differing in one named member; three message files of 15 cases; no SAS fields in `noise/handshakes.json`. About 650 hand-written lines. 398 generator tests pass, `--check` is up to date, the reference reproduces the worked example of 4.4 and the generator stops if it does not.
- More than the label changed in `noise/handshakes.json`, `sas/codes.json`, `scenarios/pairing.json` (14 cases), `scenarios/trust.json` (12 cases) and the README; the other 295 files differ in the revision line only (checked again by the orchestrator).
- Beyond the brief: the presence case of `trust.json` also sends the three new messages. Orchestrator: accepted, the case claims "each message".
- New format for both harnesses: peer action `sendSas` (`message`, `nonceHex`), expect `sasMessage`, `localState.shownCode`.

For WP-1.3o (`cargo test --workspace --no-fail-fast`, 4 tests fail): `wdt-crypto` `sas_vectors` (12 cases, not 8) and `noise_handshake_vectors` (reads `sasCode`); `wdt-protocol` `message_vectors`, 45 mismatches, all `unsupportedMessageType`; `wdt-session` `trust_scenario_vectors`, the presence case; afterwards 43 decided trust cases, not 45 (emulated, not run), pairing stays 21.

For WP-1.4d: `SasVectorTest` and `FixedKeyHandshakeVectorTest` fail. `core/protocol` passes only because it runs the files it lists: add the three message files and 35 types (now 32).

Neither language has a runner for `commitment-checks.json`. README totals (108 valid, 186 invalid) were added up, not recounted. No unclear sentence found in the specification.

## Code review round 1 (wdt-code-reviewer, sonnet, 2026-12-28): APPROVE

All 12 codes and 12 commitment checks match a script written from 4.4 alone; each refusal changes only its named member; the changed scenario cases follow 4.4 and 4.8; the harness format can be implemented. Planted faults in the reference (nonces exchanged, label missing, empty info, wrong label) are caught. Sent back as small fixes before the commit: the totals 108 and 186 in the README are wrong and are dropped; a test asserts that the exchange follows every accepted request without a token and every offer the user is asked about; `find_initiator_nonce` becomes `find_code_inputs`. For WP-1.3o and WP-1.4d: a runner for `sas/commitment-checks.json`.

## Confirmed (orchestrator, 2026-12-28): APPROVE

The three small fixes are done by the engineer's report: totals dropped, exchange asserted for 18 requests, 5 asked offers and 2 requests of the device, none on 31 trusted offers, function renamed; 401 generator tests pass and all 303 JSON files are unchanged.
