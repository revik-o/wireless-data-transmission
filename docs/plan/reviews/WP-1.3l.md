# WP-1.3l reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-25)

Stopped at the size cap: about 1,130 lines (222 added and 130 deleted in tracked files, 778 in 6 new files) against a hard stop of 800, measured too late for the second time. Accepted by the orchestrator, not split: it is under the 1,500 line rule, the code and tests are written, and items 2 and 3 share its files. Missing at that point: the planted defects and the 200 session runs; the engineer was sent back for both before the review.

- Item 1: `ConnectionLimits` owns the places, `closing_stranger.rs`; the eviction ends the writer, the reader's drain and a refusal. Tests in `stranger_tests.rs`. No test for a reader panic while a place is held.
- Item 2: `session_supervisor.rs` joins both tasks; a panic gives `Ended(Failed(Unexpected))` at once. A session now has 3 tasks.
- Item 3: the listener's hand-over was not bounded. The queue holds 16; after that every accept task waited with its connection, while ended sessions freed their slots. Changed to `try_send`: a connection that finds the queue full is closed gracefully.
- The paused-clock tests model a reset in memory (`observed_transport.rs`); the kernel part is one real TCP test in `abortable_source.rs`; no end-to-end TCP eviction test.
- Choices for the reviewers: (a) a first close request that is an abort or follows the peer's end takes no place, because the socket closes at once; (b) version and busy refusals come before the responder check and do not count, their 5 s drain holds a pending-handshake permit; (c) a slow consumer now loses sessions beyond 16.
- 717 workspace tests pass; clippy, fmt, cargo deny, fuzz build and style gate clean.
