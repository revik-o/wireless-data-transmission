# WP-1.3m: Rust session layer follows D-89: strangers' connections end with a reset and hold bounded memory

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-session/`; `desktop/crates/wdt-protocol/src/protocol_limits.rs` only for a new limit; other crates in `desktop/crates/` only where a test consumer must now take the end of a session (name them in the report)
- Tags: protocol, security
- Depends on: WP-1.3l (8732394), D-89, WP-1.2r (08a5e4c). Blocks WP-1.6.
- Size: estimate 500 to 700 lines with tests, hard stop at 1,000. Run `git diff --shortstat` and count the new files after the code and again halfway through the tests; stop with a report when the cap is near. WP-1.3l passed its cap twice because this was measured too late.

A "stranger" is an incoming connection from a device that was unknown at the responder check.

## Scope

The text is PROTOCOL.md section 5 rules 3, 5, 6, 7 and 8, "Blocked delivery", 4.6, 7.14 (memory check) and section 8; D-89 points 1 to 4 in `docs/architecture/DECISIONS.md`; CROSS_LANGUAGE_NETWORKING.md section 4. Where this list and the text differ, the text wins and you report it.

1. Reset at every end of a stranger's connection (rule 8), sessions and refusals, not only after an eviction or at the timeout. `close_signal.rs`: a query that is true for a stranger's session, used at `session_reader.rs:59` in place of `is_evicted()`. `closing_stranger.rs`: a query for "has begun". `incoming_connection.rs` `close_failed`: `sink.abort()` after the drain when evicted or begun. Trusted devices, also one whose trust was just removed, and outgoing connections still close without a reset.
2. The stranger's place (rule 6). The admission permit moves from `session_reader.rs:49` into `SessionInboundStream` and is freed when the stream has yielded the end, or when the stream is dropped. The same for the place of a pairing token. Dropping the stream of a stranger's session that is still open first requests the graceful close, and only then frees the place.
3. Inbound queue of 16 records for a stranger's session, 64 for the others (`session_connection.rs:64`); the outbound queue stays 64. The value is a named constant.
4. `incoming_connection.rs:21`: `permit` is required, no `Option`. The tests take a real one (`stranger_tests.rs:54`).

Not in scope: the limit of 4 undecided offers and the consumer duties (WP-1.6), anything in `android/`, any wire change.

## Tests

- Every sentence of section 11 items 31, 32 ("Strangers" and "Over real TCP") and 33 that has no test yet; items 31 and 32 are partly covered by WP-1.3j and WP-1.3l. Give a table in the report file you hand back: sentence, test name. `stranger_tests.rs:167` and `:235` now expect a reset.
- Over real TCP on Linux and Windows. The two tests of WP-1.3l are gated to Linux, because a reset is reported there by an error event that mio does not give on Windows. Use the way that item 32 names: the stranger starts to read after the close and gets a reset before it has read everything; accept the error kind of each platform. Do not gate the new test. The workstation is Linux, so CI judges Windows; say so. Wait on events with a time limit, never a fixed sleep.
- The conformance test harness and the tests that count places need consumers that take the end of a session.
- Plant one defect for each rule of the scope in a scratch copy under `~/.cache/wdt-wp13m`, without copying `target`; every run has a time limit. Report caught of planted and name survivors. If you cannot delete the copy, leave it and name it.
- 200 session test runs with mixed thread counts. A run that hangs or fails is a bug: keep its output and report it, do not rerun it away.

## Acceptance

`cd desktop && cargo test --locked --workspace && cargo clippy --locked --workspace --all-targets -- -D warnings && cargo fmt --all --check`; `cargo deny --locked check` (RUSTSEC-2026-0724 may be its only error, FU-116); build of `desktop/fuzz`; style gate on `desktop`. No git writes, `git add --intent-to-add` included. Report under 30 lines, the test table apart: scope items with their tests, planted defects, the 200 runs, size, results, CHANGED PATHS, open questions.
