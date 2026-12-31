# WP-1.4c2a reviews

## Engineer report, 2026-12-31 (summary)

Scope: 30 paths in `android/core/session/` and `android/core/protocol/`; 1,656 changed lines (over 1,500, inside the +300 the orchestrator allowed). All gates pass: 470 module tests and 38 build-logic tests, 0 failed, 0 skipped. Started from unverified work of a lost session.

Fixed in the product: after a late failed write, the old write-stall timer cut the 5 s of reading short. Fixed in a test: the rounds test timed out once, because it could cancel its consumer before that consumer collected (reproduced at round 1,994); afterwards 3 x 4,000 rounds and 10 suite runs without failure. Evidence in `~/.cache/wdt-wp14c2/flaky/`.

Planted defects: 37, all caught in the end; 2 escaped first (abort outside the lock; no end check after a completing read), both tests strengthened.

Memory, computed: trusted 2,367,182 B, plus up to 65,519 B for each caller suspended in `send()`; stranger 0.22 MiB, or 1.32 MiB when a consumer queues 16 full records.

Declared deviations:
1. Size, as above.
2. The decoder still copies the body of a control message, so both arrays exist during the decode; only segments refer to the frame.
3. A consumer that never collects, with a full queue and a live peer, is ended only by `close()` or by cancelling the scope.
4. With a full blocking pool the socket is reset at once, but the ciphers close only when the pool runs the cancelled reader and writer.

No binding deadline yet (2b). `session/opened` is `internal` and no main source constructs `OpenSession`; checked by search, not by a test.

Vectors: records/frames.json 7 decided; records/records.json 34 of 81 decided; waiting: 5 (2b), 42 (engine), stream-order.json 42 (engine), trust.json 60 (2b).

Demands for 1.4c2b: binding deadline in `SessionWatch.overdue`; control message decode and structure step (today bodies pass undecoded and segments pass on any session); families and directions; a revocation stream on `LocalTrustView`, subscribed before comparing; checks in `SessionReader.deliver` and at the exit of `records()`; "was trust removed"; code messages and `pairingRequest` as `unexpectedMessage`.

Demands for 1.4c3: the seam is `SessionEnding.end(failure)`; graceful and revocation ends need a second mode that drains and drops the frame array; the owner closes a session whose `records()` is never collected. For 1.4c4: `close()` and `abort` never throw or block, and unblock reads and writes.

## Code review, round 1, 2026-12-31: REQUEST_CHANGES

Paths: S = `android/core/session/src`, M = `S/main/kotlin/com/revik/wdt/session`, T = `S/test/kotlin/com/revik/wdt/session`.

Blocking:

- B1 `T/opened/BlockedDeliveryTest.kt:28-50`: nothing proves "the silence timeout starts anew when the queue takes the record" (PROTOCOL.md 5, Blocked delivery point 1; scope point 7). The product code is right. With `watch.restartSilence()` after `deliver` (`M/opened/SessionReader.kt:59`) removed, all `opened` tests stay green: silence stays paused, and a peer that dies then is never noticed. Record 3 hides it, because its frame restarts the clock. Add a test in which the waiting record is the last frame: send 1 and 2 to a stranger, advance to 600,000, collect, open at 719,999, `SilenceTimeout` at 720,000. It passes on the code and fails on the defect in the reviewer's copy. Rust twin: `blocked_delivery_tests.rs:58`.
- B2 `M/opened/SessionEnding.kt:28-36, 46` and `OpenSession.kt:94-98`: if abort or `connection.close()` throws (`Closeable.close` may throw IOException), `end` stops before `outbound.cancel()` and `completion.complete()`. Probe with `device.abortFailure`: after a silence timeout `records()` never delivers its end (3 s limit), and the exception cancels the parent scope, so with a plain `Job` its sibling sessions too. When `close()` is the caller, it throws to that caller and `records()` hangs as well. This needs a connection that breaks its contract, but `AttemptOwnership.reset` in the same module tolerates it, and WP-1.4c1a B1 asked for that. Finish the channels and the reason on every path, let no throw leave `end`, complete `released` in a `finally`. Test with `abortFailure`, for a watchdog end and for `close()`.

Declared deviations:

1. Size: acceptable. Keep B1 and B2 small.
2. Body copy of a control message (`RecordCodec.kt:40`): acceptable only while unreachable; must be fixed in 1.4c2b (decode from the range in the frame). It breaks D-89 point 4 and CROSS_LANGUAGE section 4. It adds up to 64 KiB per stranger, 0.25 MiB for four, against a margin of 0.08 MiB. A stranger then peaks at about 0.26 MiB; the reported 0.22 seems to leave the copy out.
3. Consumer that never collects: acceptable here, belongs to 1.4c3; the rule of the brief is NOT met and stays open. Wider than declared: a consumer cancelled before its first dispatch never enters the flow, so its `finally` never runs (probe: 48 of 300 such sessions still open after 200 ms). 1.4c3 takes both cases with tests, for example by tying the session to the `Job` of its consumer through `invokeOnCompletion { close() }`. It must land before 1.4c4 wires the listener, or such a session keeps a stranger's place.
4. Ciphers close only when the full pool runs the cancelled reader and writer: acceptable; 1.4c4 owns the pool size.

Reachability: acceptable; no main source outside `opened/` names the package and `internal` stops other modules. 1.4c2b must land before 1.4c3.

Non-blocking:

- N1 `SessionEnding.kt:31`: removing `reading?.cancel()` fails no test, because every blocked test waits for the release before it collects. "The waiting record is dropped" is unproven for a consumer that drains at that moment. Test: collect right after the end, with the supervisor held back.
- N2 `SessionEnding.kt:35`: `complete(failure)` in place of `first` survives; no test fixes the reason when two ends overlap. `ThreadsTest.kt:73` can assert it.
- N3 `ThreadsTest.kt:29,80`: the 200 ms window always runs out when the code is right, so it is a sleep in disguise, and a slow machine can miss the defect. Prefer a signal.
- N4 `ConsumerTest.kt:40`: the name promises more than it proves; say "cancelled while collecting" until 1.4c3.
- N5 `OpenSession.kt:59`: `isDeliveryBlocked` has no caller outside tests. Name its consumer or drop it from `OpenSession`.
- N6 A write stall ends the session at once, while Rust reads on for 5 s. CROSS_LANGUAGE section 4 prescribes the Kotlin way; list the difference for 1.4c3.

Held: 6,000 rounds of peer end, silence, writer failure, close and scope cancel at once, and 1,500 rounds of 40 records before a peer end: all released, no loss, repeat or disorder.

Planted defects: 24 gave a result; 18 failed a test, 2 hung the suite until the time limit, 4 survived: B1, N1, N2, and `inbound.close()` for `cancel()`, which `isWithdrawn` covers. Not tested: removing the `close()` in the `finally` of the flow. Not run: full `./gradlew test`, lint, assembles, real sockets, API 19.

Next: security review on the same state, then one fix pass for both reviews.
