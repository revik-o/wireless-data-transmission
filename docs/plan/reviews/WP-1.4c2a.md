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

## Security review, round 1, 2026-12-31: REQUEST_CHANGES

M as above. One blocking finding; it widens B2, whose fix as worded is not enough.

- SB1 `M/opened/OpenSession.kt:94-98`, `M/opened/SessionEnding.kt:42-48`: `handshake.close()` runs in an `invokeOnCompletion` handler and calls `connection.close()`, which may throw IOException. A throw there becomes a `CompletionHandlerException` in the uncaught exception handler, which on Android normally kills the process (inferred). A `SupervisorJob` does not help. Probed on the current code with a throwing `close()`, for peer end, silence and `close()`: never released, `records()` hangs, exception uncaught. Probed with B2 fixed as worded: released and the reason arrives, but the exception is still uncaught, 4 of 4. Trigger: a connection that breaks its contract; no way found for a peer to force it on a correct one. Fix: B2, plus nothing may leave the completion handler: catch around `handshake.close()`, still close ciphers and handshake result, then complete `released`. Test: `close()` throws from its first call and only from its second; assert released, reason delivered, uncaught handler not called, sibling session alive.

Non-blocking (SN1 and SN2 best in the same pass):

- SN1 `M/opened/SessionEnding.kt:43-46`: the abort runs inside `synchronized(this)`, and the watchdog takes the same lock. ARCHITECTURE.md section 5 forbids a watchdog a lock that is held during socket IO. Probe: `close()` of session A hung 3 s in its abort, and the deadline of session B came 2.5 s late, because one watchdog thread serves all connections. It needs an abort that blocks, which the contract forbids. Fix: decide the reason under the lock and abort outside it. Every ender, the completion handler included, calls the idempotent abort itself before any plain close. Keep the "no plain close before the reset" test; its `beforeAbort` hook will then run more than once.
- SN2 `M/opened/OpenSession.kt:93, 101-114`: a Throwable in the watchdog coroutine (planted OutOfMemoryError) ends the session, but as `ClosedLocally`. It also escapes to the parent scope: uncaught with a `SupervisorJob`, and with a plain `Job` the whole scope is cancelled. Fix: catch in `supervise`, rethrow only its own cancellation, end with `sessionFailureOf(thrown)`.
- SN3 `M/opened/SessionEnding.kt:29` with `SessionReader.kt:64`: whether received records are dropped depends on the argument `ClosedLocally`, which the reader also throws as a placeholder. No path is wrong today, because the reader is cancelled first. Pass "drop received" explicitly before 2b adds revocation.
- SN4 `M/SessionFailure.kt`, `Unexpected.cause`: `toString()` is redacted, the cause is not. Loggers print the class name only, never the cause or its message.

Judgements: committing before 2b is safe once SB1 is fixed; 2b lands before 1.4c3. Moving the consumer that never collects to 1.4c3 is safe as recorded, because nothing is reachable. It is a hard gate for 1.4c4: the binding deadline ends only unbound sessions, so a bound stranger would keep its place for good. `invokeOnCompletion` is right only on completion (not cancellation, section 5 rule 6), with a graceful close, and with nothing thrown from the handler. The fixes proposed for B1 and N1 to N6 are safe.

Held: 3,000 stranger rounds with 0 open sessions, 0 plain closes, 0 lost or disordered records; every end is a reset; ciphers close after reader and writer; 7 planted defects, 7 caught. Four rounds outlived the 3 s wait of the probe because the last frame arrived at the clock jump; all ended 120 s later as they should. A Ping with its Pong allocates 2.5 to 2.8 KB (desktop JVM). Not run: real sockets, API 19, full Gradle suite, lint.

Demands:

- 1.4c2b: (1) The binding deadline starts at the end of the `deviceHello` exchange, not when `OpenSession` is built; test it with the Ping flood and while delivery is blocked. (2) A trust end sets "drop received" before the abort; compare trust before each record and as the last step before `emit`. (3) Decode control messages from the frame range. (4) The `decrypt` seam stays reachable from tests only.
- 1.4c3: (1) The gate above, with tests for never collected, cancelled before first dispatch, and cancelled during blocking work. (2) A stranger's place is freed only after the end is delivered or the consumer's job has completed. (3) A trusted peer's end closes without a reset, a stranger's with one. (4) Drop the frame array and the `ReceivingCipher` at the close request. (5) Refuse a second collector of `records()`.
- 1.4c4: (1) Blocking pool of at least two threads for each open session, plus handshakes and disk workers. With one thread the writer never ran, and a pinging peer kept the session open for 20 virtual minutes without a write stall; a reader that could not resume left the silence timeout off for a virtual hour after the queue was empty. (2) Real `abort` and `close` never throw or block, are idempotent, work while a write is blocked, and may be called from the Android main thread; show it on API 19. (3) Watchdog thread as in ARCHITECTURE.md section 5.
- 1.6 and 1.7 (file writer): write `payloadOffset` and `payloadLength`, never the whole `payloadArray`, which also holds header and tag bytes; the hash covers only the range and would not notice. WP-1.6 measures the whole Ping path.
- wdt-architect: ARCHITECTURE.md section 5 should say that a starved blocking pool also disables the write stall (never started) and the silence timeout (never restarted).

## Fix pass 1, delegated 2026-12-31

Same engineer: B1, B2, SB1, N1 to N5, SN1 to SN3. N6 and SN4 need no code here (N6 is listed for 1.4c3; SN4 is a rule for whoever adds a logger).

## Engineer report, fix pass 1, 2026-12-31

All 11 findings fixed, none disputed; 1,889 changed lines, 32 paths.

- B1 test added. B2 and SB1: abort, close and handshake close go through `releasingWithoutThrowing`; `released` always completes and the reason is delivered; 3 cases in `SessionEndingTest`. Failures of close and abort are swallowed without a trace, on purpose.
- SN1: reason decided under the lock, abort outside it, the completion handler aborts before any plain close. SN2: a Throwable of the watchdog ends the session as `Unexpected` and stays inside (`SessionWatch.run`). SN3: `endDroppingReceived`.
- N1, N2: tests added. N3: signal in place of the 200 ms window. N4: renamed. N5: `isDeliveryBlocked` removed, tests use `SuspensionCountingDispatcher`.
- 7 of the new tests failed on the old code; those of B1, N1 and N2 passed there and fail under their planted defects. Planted: 45 of 45 caught. The plant "silence one millisecond late" first hung the run for over 2,400 s, because the watch looped without pause on `ManualClock`; a guard in the fake clock (test only) now makes 12 tests fail in 69 s.
- Rounds tests 3 x 4,000, session suite 10 x 150: 0 failures. All acceptance commands green: 479 module and 38 build-logic tests, 0 failed, 0 skipped.
- For 1.4c4: abort is safe when called at the same time and repeatedly; after it returns, a later plain close does not replace the reset.

## Code review, round 2, 2026-12-31: REQUEST_CHANGES (one finding, older than the fix pass)

- B3 `M/opened/SessionWatch.kt:87-95, 101-106`: production code can spin the shared watchdog thread for up to 60 s. `overdue()` reads the activity from `pace.value`, `nextWake` from the `current` of `collectLatest`. If `setActivity(IDLE)` lands while the 60 s silence timer of a TRANSFERRING session fires, `overdue()` says no (120 s) and `nextWake` returns an instant that has passed. `delay` of 0 or less returns without suspending, so the collector on the same single thread never runs to replace the block. The spin lasts until 120 s of silence or the next complete frame; meanwhile no deadline of any session or handshake fires. Plausible trigger: a network loss silences all sessions to a peer together, a stream session ends at 60 s, and the engine sets the control session to IDLE as its own timer fires. Probe (one watchdog thread, real `delay`, time scaled 50 times): forced, 3.4 million loop turns and other work waited 60,000 virtual ms; not forced, 1 of 200 pairs in both runs. Fix: both read the same activity, for example `nextWake(pace.value)`; with that 0 of 200. An `ensureActive()` in the loop is not enough. Test: use the `onRead` hook of `ManualClock` to switch to IDLE on the first read at 60,000; open at 119,999, `SilenceTimeout` at 120,000.
- No other spin found: a `delay` truncated to milliseconds, or a clock coarser than the `delay`, costs a turn or so more. For 1.4c4: `awaitMilliseconds` should round up.

Confirmed: B1, B2, SB1, N1 to N5, SN1 to SN3; 7 planted defects of 7 caught; 6,000 rounds of five overlapping ends without a finding.

- N7 (no change needed) `M/opened/SessionEnding.kt:39`: if one thread hangs in its abort and the scope is then cancelled, `released` completes, but `records()` gets its reason only when that abort returns. Only with an abort that blocks, which 1.4c4 forbids.

Size: the orchestrator accepts 1,889 lines plus the B3 fix, because the rest is tests that close review findings.

## Fix pass 2 and code review confirmation, 2026-12-31: code review APPROVED

B3 fixed: each turn of the watchdog loop (`SessionWatch.awaitOverdue`) reads the activity once and uses it for the overdue check, the ping and the next wake. The test failed on the old code; 2 of 2 planted defects caught. 481 module and 38 build-logic tests, 0 failed, 0 skipped; all other acceptance commands green; 1,928 changed lines, the same 32 paths. Not repeated after B3: the 4,000-round stress. The orchestrator confirmed B3 by reading the diff (OR-5 rule 3); the reviewer had confirmed everything else in round 2.

Next: the security reviewer confirms SB1, SN1 to SN3 and B3.

## Security review, round 2, 2026-12-31: APPROVED

SB1 with B2, SN1 to SN3 and B3 confirmed; no new security defect from the two fix passes. 6,000 stranger rounds on the final state: 0 left open, 0 without a reset, 0 plain closes before an abort, 0 lost or disordered, 0 escaped exceptions; 202 rounds ended later than the probe's wait and exactly at their deadline. Watchdog probe with 160 hostile sessions on one real thread: never held longer than 72 ms. Not run by the reviewer: real sockets, API 19, full Gradle suite, lint.

Further demands:

- 1.4c3: a Throwable raised while a writer failure is being recorded (`M/SessionWriter.kt:20-27`) would still escape to the parent scope (found by reading); one catch around `supervise` closes it.
- 1.4c4: the real connection catches and reports failures of close and abort itself, by class name only: if the abort fails, a stranger gets a plain close; if both fail without unblocking the read, `released` never completes and the place stays taken. A second abort that overlaps the first returns only when the reset is certain; an "already aborted, return" flag would let a plain close overtake the reset.
