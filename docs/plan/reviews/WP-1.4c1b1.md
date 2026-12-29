# WP-1.4c1b1 reviews

## Engineer report summary (wdt-android-engineer, 2026-12-29): complete

- 1,310 added lines (537 main, 773 test), 170 deleted. Built: `LocalTrustView`, `TrustObservation`, the checks of both roles, `SessionScope`, `TrustAdmission` on `CompletedExchange`, own key first. A refusal sends `error` as the only record, ends the own direction, waits for the peer's end or 5 s with both ciphers closed, then resets a stranger or closes a trusted peer. Demands 1, 6, 8, 9 (`RefusedLocally`), 10, 11 done.
- `./gradlew test` 427 tests, 0 failed, 0 skipped (session 64); static checks, four assembles, `checkLicenses`, one dex (8,078), style gate clean. Planted 33 of 33. `own-key.json` 5 decided, 1 waits for 1.4c5; limit cases unchanged.
- For the reviewers: (1) demand 4 partly: generation and counts are taken early, no subscription; `LocalTrustView` has no stream yet, 1.4c2 adds it, subscribes, then compares the admission values at once. (2) Demand 5 rests on a contract: the trust store replaces the key pair on reset and never closes one that it handed out. (3) The responder also refuses when the peer is removed during the check; Rust does not compare the count there. (4) The 5 s of a refusal are not cut by the 10 s phase (section 5 rule 3).
- For 1.4c1b2: `CompletedExchange` becomes the established result; the initiator does not read the responder's `error` yet. For 1.4c2: compare `identityGeneration`, `revocationCount` and `admittedStanding` before each record; scope and `admittedPairingToken` carry the limits "pairing only" and "that transfer only". For 1.4c3: `attempt.close()` during the wait resets (hook for rule 7), but `RefusedLocally` does not say whether the peer was a stranger. For 1.4c4: `ByteConnection.close()` unblocks a read and does not throw.
- A peer can still: hold a refused connection about 10 s without a limit on their number (1.4c3, 1.4c4); use a valid token repeatedly (single use comes with 1.4c5).

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-29): REQUEST_CHANGES

Table, codes and order match 4.3 on every row. M and T as in `reviews/WP-1.4c1a.md` (T without `handshake/`).

Blocking:

- B1 M/handshake/HandshakeWire.kt:68-70, HandshakeAttempt.kt:37, pinned by HandshakeRefusalTest.kt:121: `attempt.close()` or a cancellation during the 5 s wait resets a trusted peer's connection too. Section 5 rules 3, 7, 8 and item 32: an abort asked for in this wait changes nothing, only rule 7 ends it, for strangers. The reset can destroy the `untrustedPeer` on its way. Once the own direction has ended for a trusted peer, `attempt.close()` and cancellation end with `connection.close()` or have no effect; strangers keep the reset. Test both standings.
- B2 M/handshake/ConnectionResponder.kt:82-84: deleting `ciphers.receivingCipher.close()` fails no test. Demand 1 asks to own the whole `TransportCiphers`; only the sending cipher is registered. Own both, close the receiving one before the wait, assert that its `decryptInPlace` fails.

Non-blocking:

- N1 ConnectionResponder.kt:31-32: generation first, then key pair, is right; swapping survives. Test with a view that resets right after `staticKeyPair` is read.
- N2 InitiatorTrustCheck.kt:26-33: a wrong `identityGeneration` in the initiator's admission survives.
- N3 ResponderTrustCheck.kt:35: the change check behind `scope == null` survives (removed during the check, unknown transfer: `transferNotFound` and not `untrustedPeer`); the own key compared with the key pair of now survives too.
- N4 HandshakeWire.kt:62: no test for `requireStillWanted()` (a refusal decided after 10 s sends nothing).
- N5 HandshakeWire.kt:64-67: the clock is not asked after the `error` write.
- N6 `HandshakeResult` stays open during the wait, `startSasExchange()` still succeeds. Close it once the ciphers are taken.
- N7 FakeTrustView.kt allows states that duty 5 forbids (a valid token with the pairing screen closed; `revoke` and `resetIdentity` keep accepted transfers).
- N8 OwnKeyScenarioTest.kt:45 cannot fail; "leaves the token unused" is proven in 1.4c5.
- N9 HandshakeDeadlines.kt:11: the 5 s belong in `ProtocolTimeouts`, at the latest in 1.4c2.
- N10 InitiatorTrustCheck.kt:24: `isStranger = false` means nothing for an initiator.

Answers: Kotlin's comparison of the count at the responder is right and stricter; Rust notices later, which 4.3 allows (follow-up). Not noticed until 1.4c2: from the last comparison to message 3 or the first `deviceHello`, during the hello exchange, in the hand-over queue; all found later, because the admission keeps counts and standing. A refused connection can last about 20 s (10 + 5 + 5), 1.4c4 holds its place that long. 3,000 rounds of close or cancel around a refusal left no cipher open.

For 1.4c1b2: compare again before `deviceHello` is sent and before the return; add the own fingerprint of the handshake's key pair and the role to the established result (4.7). For 1.4c2: subscribe first, compare second. For 1.4c3: a hook at the start of a stranger's close, not only in the failure. For wdt-architect: ARCHITECTURE.md section 4 duty 3: the store never closes a key pair that it handed out.

64 of 64 in a copy; planted 36, caught 30, the six survivors are B2 and N1 to N4.

## Security review round 1 (wdt-security-reviewer, opus, 2026-12-29): REQUEST_CHANGES

- SB1 M/handshake/ConnectionInitiator.kt:80-84: `build()` accepts `Control(pairingToken)` with `ExpectedPeer.Unverified`. A man in the middle answers with any key, message 3 gives it the QR token, and it pairs with the showing device without a comparison of codes (shown). 4.5 wants the fingerprint checked before message 3. No caller does it today. Refuse a token without an expected fingerprint, with a test. Rust has the same gap (`initiator_handshake.rs`, `may_only_pair`), FU-140.
- SB2, condition on B1: no reset for a trusted peer in the wait is right (both ciphers closed, 5 s bound it), but cancellation also ends the watchdog (HandshakeAttempt.kt:90-97): with the obvious fix a cancelled attempt with a silent peer was still open after 600 s. Required: (a) the 5 s survive cancellation, for this phase only, on the watchdog's dispatcher; (b) the switch to "no reset" happens under the attempt's lock, only after `endOutput()` returned; before that close and cancellation still reset; (c) the wait ends with the peer's end, a read error, 5 s by the watchdog, or the clock check after each read; a later close or cancel never restarts the 5 s; (d) "no effect", not an immediate `connection.close()`, because closing with unread data causes a reset too; (e) test: trusted peer, cancelled at 0 s and silent: open at 4.999 s, closed without a reset at 5 s, coroutine finished; the same for `attempt.close()`.
- On the known findings: B2, N1, N3 to N6 agreed. Strangers keep the reset on `close()` for now; rule 3 and item 32 say that a consumer's abort does not shorten their wait either, so 1.4c3 needs an eviction call of its own.
- SN1 InitiatorTrustCheck.kt:29: the initiator gets `FULL_TRUST` for an unknown or unverified responder too. No scope for an initiator, or a name of its own; the result keeps "unverified, pairing only". Rust does the same (FU-140).
- SN2 CompletedExchange.kt:11: `connectionIntent` still carries the offered token, also a wrong one. Drop it there, or name it as offered only.
- SN3 HandshakeWire.kt:68-70: `connection.close()` runs on the watchdog and may throw by its type: a contract for 1.4c4.
- Earlier demands: 1 not fully (B2), 4 as far as possible, 5 by contract, 6 met (the token's `String` cannot be wiped).
- Held: 4,000 races of a removal or a reset around the check, every admission differs from the store afterwards; own key first; a wrong token looks like none; a stranger sees only `untrustedPeer`.

Demands: 1.4c1b2: compare again before the first `deviceHello`; role, own fingerprint and "unverified" in the result. 1.4c2: subscribe first, compare second, then before each record; an admitted token means "pairing only" whatever the scope says, also with visibility `everyone`; "for that transfer only" is asked again at the first message. 1.4c3: eviction as a call of its own that ends the wait at once and knows stranger or trusted at the start of the close. 1.4c4: `ByteConnection.close()` never throws or blocks, an abort after it does nothing; the place is held until the socket is closed, up to 20 s. 1.4c5: check and use of the token in one step. Trust store: reading the count of an unknown fingerprint creates no entry; `Long` values are read atomically on 32-bit devices.

For wdt-architect (replaces the sentence of the code review): not "the store never closes a key pair that it handed out", because the old private key would stay in memory unwiped after "Reset identity" (section 10). Each attempt gets its own copy or lease and closes it at its end; the store closes its own at the reset.

## Directions for the fix pass (orchestrator)

B1 with SB2 (a to e), B2, SB1, N1 to N8, N10, SN1, SN2 now. N9 in 1.4c2, SN3 in 1.4c4. The key pair lease waits for the architect and goes to 1.4c1b2. Cap 1,900 changed lines, deletions included.

## Engineer, fix pass (2026-12-29)

- 1,892 changed lines (1,645 added, 247 deleted), 34 files. All directed findings fixed. B1 and SB2: once `endOutput` returned, close and cancel never reset a trusted peer (switch under the attempt's lock); the 5 s run on the watchdog's dispatcher and survive cancellation; strangers, and anything before that point, still reset. B2 `TransportCiphers` owned whole. SB1 `build()` refuses. SN1 scope `INITIATED` or `INITIATED_UNVERIFIED_PAIRING_ONLY`. SN2 no token in the intent of the result. N1 to N8, N10 done.
- Ownership and end moved to `AttemptOwnership`; `RefusalClose` and a shared `discardUntilPeerEnd`, which the preamble path uses too.
- A caller that cancels during the wait of a trusted peer: `exchange()` returns when the wait ends (up to 5 s), then `CancellationException`, no reset, one blocking thread busy until then; `attempt.close()` likewise, ending in `RefusedLocally`. A stranger, or during the `error` write: at once with a reset.
- Planted 51 of 51, the six survivors and the naive SB2 fix included; two first survived because a guard of the test pipe ended the read, the tests now assert the close at the instant it is due.
- `./gradlew test` 437 tests, 0 failed, 0 skipped (session 74); static checks, four assembles, `checkLicenses`, one dex, style gate clean.

## Security review, confirmation (wdt-security-reviewer, opus, 2026-12-29): APPROVE

- SB1, SB2 (a to e), B2, SN1, SN2 confirmed by probes. 6,000 rounds with cancel, `close()` or the write deadline around the switch: all ended, no key open, strangers always reset, trusted peers never after the switch. The preamble path with the shared discard ends too.
- SN4 for 1.4c1b2: RefusalClose.kt:41-42, AttemptOwnership.kt:76: an `Error` between `withholdReset()` and `use` leaves the socket open; `end()` calls `connection.close()` when the reset is withheld.
- For 1.4c5: the initiator's result does not carry its own token either; the scanner takes it for `pairingRequest` from its QR code.

## Code review, confirmation (wdt-code-reviewer, opus, 2026-12-29): one test line left

- HandshakeFixtures.kt:195: `assertNothingLeft` still checks `is SendingCipher`, but the attempt owns `TransportCiphers`, so the planted defect "`abandon` leaves `TransportCiphers` open" passes all 74 tests. Replace the branch (`encryptFrame` and `decryptInPlace` both fail with `CryptoFailure.CLOSED`) and call it in "close or cancellation before the own direction has ended resets also a trusted peer". Approved without another round once that planted defect fails a test.
- Everything else confirmed: N1 to N8, N10, the split, no other weaker assertion, no regression. 74 of 74; planted 14, 13 caught.

## Last fix, confirmation by the orchestrator from the diff (2026-12-29): APPROVE

- Only HandshakeFixtures.kt and HandshakeRefusalTest.kt changed, as asked; an owned type that the check does not know fails the test. The engineer's planted defect fails 2 tests. `:core:session:test --rerun` by the orchestrator: 74 tests, 0 failed, 0 skipped. 1,903 changed lines.
