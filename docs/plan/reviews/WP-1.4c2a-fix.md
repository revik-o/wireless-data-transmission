# WP-1.4c2a-fix reviews

## Engineer report, 2026-12-31: test-only fix

- Proven: a false `WriteStall`. Holding the writer for 2 s between the write and `writeCompleted()` at clock 600,000 fails the unchanged test at `BlockedDeliveryTest.kt:43`. Unforced under load, the old tests failed there once in 300 runs. The two other candidates of the brief left the suite green.
- The same gap in 4 tests: the failed one; "the silence timeout starts anew when the queue takes a record that waited as the last frame"; "only a complete frame starts the silence timeout anew"; "an idle session that is set while the transfer deadline fires...". With a hold of 100 ms on every write exactly these 4 failed before the fix, none after. `ThreadsTest` was judged by reading only. Handshake: 96 tests with a hold, no gap.
- Fix: `OpenedRig.awaitWriterIdle()`, `awaitDeliveryBlocked()` for blocked sessions, and a failing `assertOpen()` names the reason. 10 lines added, 2 removed, 3 test files.
- Product: a wrong end is possible only if the writer thread does not run for 60 s between the return of `write` and `writeCompleted()`, while the watchdog and the clock run: a debugger that holds the thread, or a process freeze at that instant (by reading, not tested). A starved pool cannot do it, because there is no suspension point; deep sleep cannot, with `System.nanoTime()`. Cost: a reset and a resume, no data lost. NOT fixed, against the wording of the brief: the watchdog cannot tell a returned write from a blocked one, and a grace period would move a protocol deadline. Proposed: accept; 1.4c4 must not use `elapsedRealtime` as the session clock.
- Load runs (JVM on 4 of 16 CPUs with 8 busy loops): session suite 50 of 50, the two changed classes 300 of 300, the same before the fix 299 of 300. 481 module and 38 build-logic tests, 0 failed; static checks and style gate clean.

## Code review, round 1, 2026-12-31: APPROVED

- Proof and fix are correct; `awaitWriterIdle()` cannot return early. With holds before and after each write and a delayed dispatch, 152 of 152 in every run, `ThreadsTest` included. Unmodified suite under load: 4 of 4.
- The product stays as it is; no architect decision. Corrections to the engineer report above:
  - "Cannot be solved" holds only when one thread is held. After a freeze of the whole process the watchdog could see that it woke late and check once more; not worth the code.
  - The session is over anyway for `TRANSFERRING` (silence is also 60 s and checked first) and for idle once 120 s have passed since the last frame. An idle or paused session frozen for about 60 to 120 s, or one with blocked delivery, would have survived and is ended wrongly. The window opens at the clock read in `writeStarted()` (`SessionWatch.kt:39`).
  - "No data lost" is true for transfers. On `presence`, live alerts and clipboard text that are queued or just written can be lost, as with any lost session; 4.10 rule 4 reconnects, 6.1 rule 6 keeps missed calls and messages.
- The Rust twin polls the write before its timer, so a finished write is never called a stall; only the local reason and this rare early end differ, not the wire format.
- Clock: `CROSS_LANGUAGE_NETWORKING.md` lines 74 and 287 already require `System.nanoTime()` or `TimeSource.Monotonic`. The retention clock of D-35 stops in sleep; only the pairing screen (FU-136, D-94) counts sleep.

Orchestrator, 2026-12-31: the departure from scope point 2 of the brief is accepted for these reasons.

Demand for 1.4c4: the session `MonotonicClock` is `System.nanoTime()`, with waits on the same base; never share it with the clock of the pairing screen.
