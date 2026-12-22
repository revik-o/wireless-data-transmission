# Reviews: WP-0.7a, S3 prototype resume, reconnect and trace writing

Split on 2026-12-22. The S3 prototype had no resume, so building resume took about 1,100 lines; the lab moved to WP-0.7a2.

## wdt-code-reviewer (sonnet), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.
Blocking (fixed in round 2, confirmed by the orchestrator with tests and grep):
- `receiver.rs:70`: a first connection that died before its header failed the whole receive (reproduced with a raw connect and close). The receiver now keeps accepting within `RESUME_WINDOW`, with a test.
- README did not document the wire change: the resumable bit 0x100, the 8-byte resume position, the new flags, and that a Rust sender in resume mode cannot talk to the Kotlin S3 receiver without `--disable-resume`. Documented now.
- The resume test would pass if every reconnect restarted from 0. It now asserts `transferResumed` on both sides and `chunkSent` below 2x the chunk total.
Non-blocking (fixed):
- file errors map to `storageFailure`, not `connectionLost`;
- a drop guard handles panicking connection threads;
- threads are joined before the terminal event;
- resume positions are validated;
- builders for `ResumableSession`, `ProgressState`, `TraceLine` and `TraceWriter`;
- a digest-cut test asserts today's behavior.
Documented gaps: no final digest acknowledgement; with flush mode `none` the resume position is in memory only; old and new connections for one stream are not arbitrated.
Confirmed by the reviewer: resume positions come only from acknowledgements recorded after the flush, positions only move forward, backoff is bounded, the trace fields match section 6.

## Orchestrator verification, round 2, 2026-12-22

The first plain `cargo test --release` run failed once: `fails_with_one_terminal_event_per_side_when_resume_is_disabled`, terminal event not last. It was not rerun. The engineer reproduced it under parallel load (3 in 96 runs).
Cause: the legacy receiver path returned early while another stream worker was still running, and that worker wrote `chunkAcknowledged` after `transferFailed`.
Fix: join every worker before the terminal event, on both the legacy and the resumable path.
Results: 0 failures in 150 loaded runs and 30 of 30 full parallel runs (engineer); 3 of 3 full runs (orchestrator); clippy and fmt clean.
