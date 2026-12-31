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
