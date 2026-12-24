# WP-1.3j reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-25)

- All six scope items done; no conflict between the current text, the brief and D-83. 1,235 lines added, 311 deleted (about 70 percent tests), over the 1,000 line hard stop of the brief, measured too late; accepted by the orchestrator, because it is under the 1,500 line rule and nothing is left.
- `close_gracefully()` and `abort()` replace `close()`; `is_trust_removed()` is new; dropping the connection is a graceful close that keeps received records; three new `ProtocolTimeouts` constants.
- Bug found and fixed: a newer session that registered right after a graceful close turned it into an abort and lost the `transferCancel`; close, abort and drop now leave the registry at once (section 5 rule 6).
- Replaced tests: `closing_a_session_skips_its_queued_records` (a graceful close now writes the queue, abort drops it); `a_peer_that_closes_and_does_not_read_holds...five_seconds` (the queue is dropped at once); `the_five_seconds...cover_all_queued_records_together` (5 s each, 30 s total). Others only adapted to new names and builders.
- Planted 52 defects, 49 caught; three survivors judged equivalent: "revocation cannot replace a graceful close" (the writer checks trust itself), "peer close keeps the queue" (the drain reads the end again and cuts), "lost notification not compared" (a lagged channel still delivers later events, which compare).
- Workspace 699 tests pass; session tests 200 of 200 runs (237 each) with 1 to 64 threads; clippy, fmt, cargo deny, fuzz build and style gate clean.
- O1: `close_gracefully` takes no error argument; only the session layer's own errors skip the queue, a consumer's `error` goes through `send_message` and waits for room. Default: keep, unless D-83 means consumer errors too.
- O2: the text is silent on `abort()` after a revocation close began; it cuts the closing records. After the own end, `abort()` does not shorten the 5 s wait for the peer. Default: keep.
