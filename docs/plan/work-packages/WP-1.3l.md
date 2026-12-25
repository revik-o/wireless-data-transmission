# WP-1.3l: Rust limit on closing sessions of strangers (D-88), and a session ends when its writer task panics

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-session/`; `desktop/crates/wdt-protocol/src/` only for the new limit
- Tags: protocol, security
- Depends on: WP-1.3j (65c2c07), D-88. Blocks WP-1.6.
- Size: estimate 300 to 450 lines with tests, hard stop at 800. Measure with `git diff --shortstat` before the tests grow, and stop with a report when the cap is near.

## Scope

1. The limit (PROTOCOL.md section 5 rule 7 and rule 3, section 8, section 11 item 32 "Strangers"; D-88; FU-114).
   - At most 8 incoming connections from devices that were unknown at the responder check may be closing at once, from the close request until the socket is closed, refused connections included. One more aborts the one whose close was requested first.
   - This abort ends the close at once in every phase, the wait for the peer's end included: the connection is reset, socket and tasks are gone. Today's `abort()` does not shorten that wait, and for every other abort this stays so (rule 3). Do not reuse `abort()` for the limit without this difference.
   - Trusted sessions never count, also when their device was just removed. Outgoing connections never count. The slot of an unknown session stays free from its close request on. No connection is refused for this limit.
   - The place is released on every path: normal end, abort, dropped connection, panic of a task.
2. Writer panic (FU-113). When the writer task of a session panics, the session ends at once with a failure that the consumer can see, instead of waiting while the peer keeps pinging. The same for a panic of the reader task, if it has the same gap. No `unsafe`, no `catch_unwind` around protocol logic; the join result of the task is enough.
3. `SessionListener`'s `established.send` waits for its consumer without a limit. Read it and report: what does a consumer that never reads hold, and is it bounded by the admission limits? Change it only if the answer is "not bounded" and the fix is a few lines; otherwise propose a follow-up.

Not in scope: `TCP_NOTSENT_LOWAT` (rejected by D-88), any change of the general `abort()`, the untested `while_open` race guard (accepted in WP-1.3j).

## Tests that prove something

- Every sentence of item 32 "Strangers" has a test with a paused clock: the 8 that take their last records slowly; the 8 that have received everything and never end their direction, once as sessions and once as refused connections. For the aborted one assert that the peer sees a reset and that socket and tasks are gone with no time passing; for the other 7 that they keep their 5 seconds. Also: an `abort()` by the consumer in that wait does not shorten it, outgoing and trusted connections neither count nor are aborted, a just removed device still gets `transferCancel` and `untrustedPeer`.
- A writer panic test with a panicking sink.
- Plant one defect for each rule in a scratch copy under `~/.cache/wdt-wp13l`, not in `/tmp` (it is in memory) and without copying `target`; report caught of planted and name survivors. Every test run of the planter has a time limit and leaves no process behind.
- Session tests 200 runs with mixed thread counts. A run that hangs or fails is a bug: keep its output and report it, do not rerun it away.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check && cargo deny --locked check`; build of `desktop/fuzz`; style gate on `desktop`. No git writes, `git add --intent-to-add` included. Report under 25 lines: scope items with their tests, the answer to item 3, planted defects, size, results, changed paths, open questions.
