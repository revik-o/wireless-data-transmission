# WP-1.4c2a-fix: a session ends before its silence deadline in a test

- Owner agent: wdt-android-engineer
- Lane: A (starts when WP-0.FU146 in lane E is finished)
- Path scope: `android/core/session/`
- Tags: `security` only if product code changes
- Size: at most 200 changed lines

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit.

## Problem

Android run 52931585595, second attempt (accc963, code of a712455): `BlockedDeliveryTest`, "a slow consumer has no deadline, the pings go on and every record arrives in order", failed at line 43: `assertOpen()` at 719,999, so the session had already ended. The same code passed in run 52908153808 and in the first attempt. 151 other session tests passed. Log: `~/.cache/wdt-ci-evidence/52931585595/`. The reason of the end is not in the log. The failure is not rerun; it is a bug in the test or in the product.

## Lead of the orchestrator, not proven

`peerReads()` can return the Ping of turn 20 before the writer thread has reached `watch.writeCompleted()`. The test then moves the clock by 119,999 ms, `writeStartedAt` is still 600,000, and the watchdog reports a write stall. The same gap exists after every other `peerReads()` that is followed by a jump of at least the write stall time. Other candidates: `awaitReaderWaiting()` returns before `restartSilence()` for the last record; the two values of `ManualClock` change one after the other.

## Scope

1. Find the reason of the early end and prove it: force the order (hold the writer between the write and `writeCompleted()`, or the other candidate) and show the same failure at the same line.
2. Say whether the product can end a session wrongly in real time, for example when a thread is not scheduled for long after a completed write (a suspended phone, a starved pool, a debugger). If it can, fix the product with a test; if not, say why.
3. Fix the tests by waiting for the state itself, not by smaller jumps or more time. Look for the same gap in all tests of `session/opened` and `session/handshake` that read from the peer and then move the clock, and fix them together.
4. A failing `assertOpen()` names the reason of the end.

## Acceptance

- The forced order fails before the fix and passes after it.
- The session suite 50 times under CPU load (for example more busy threads than cores): 0 failures. One failure is reported with its evidence, not rerun away.
- `cd android && ./gradlew test lint detektMain detektTest ktlintCheck animalsnifferMain`, style gate: numbers.
- Report under 20 lines with CHANGED PATHS.
