# WP-1.3r: Rust: a stranger's connection on Windows ends only when everything is acknowledged, otherwise reset

- Owner agent: wdt-rust-engineer
- Lane: B for the code; the deletion of the spike's workflow is made by the orchestrator in the same commit (outside lane B)
- Path scope: `desktop/` (`crates/wdt-session/`, one new small crate for the Windows call, `Cargo.toml`, `Cargo.lock`, `crates/wdt-crypto/src/` for scope 6)
- Tags: `security`, `reliability`
- Depends on: WP-0.S7 (way b of D-90, run 52338509423). Turns Desktop Windows green.
- Size: at most 1,000 changed lines (OR-4 rule 5); stop with a report before passing it

## Goal

On every system a stranger's connection leaves no data of ours in the kernel after our close, and an honest stranger still gets its last record and a normal end.

## Read first

D-90 (all points; its means b), D-89 points 1 and 2, D-59 (where `unsafe` may live); PROTOCOL.md section 5 rules 1 to 8 and section 11 item 32; pitfalls 17 and 20 of CROSS_LANGUAGE_NETWORKING.md; `docs/plan/reviews/WP-0.S7.md` (results), `reviews/WP-1.3n.md`, and N1 of FU-122 in STATUS.md. The probe `spikes/S7/desktop/src/{recipes,windows_calls}.rs` shows the call that worked.

## Scope

1. D-90 point 2 on all systems: once a stranger's end has been read, we reset without ending our own direction first.
2. Means b on Windows, when we end first: ask with `SIO_TCP_INFO` every 20 ms whether everything is acknowledged; on yes end our direction and wait for the peer's end; otherwise reset without an end. One limit of 5 s for both waits. On Linux the order stays as it is. If the call fails, the answer is no, never yes.
3. The `unsafe` call lives alone in a new small crate as D-90 and D-59 say, with a safe function that returns the answer. Its version and layout are tested. `wdt-session` stays free of `unsafe`.
4. The send buffer of 8 KiB for strangers as D-90 says, for sessions and for refused connections alike. The probe showed that it bounds small writes, but that one write of 65,535 bytes still leaves about 118,780 bytes; say whether that breaks the budget of D-89.
5. N1 of FU-122: `reset_when_closed()` for a stranger is set before the wait.
6. FU-126, Rust part: an all-zero private key is refused with a typed error (`static_key_pair.rs`).
7. Look into one measurement: 100 closed connections with only 1.2 to 1.6 MB accepted in writes of 19 bytes cost 49 to 86 MB of nonpaged pool, the unread buffers of the peers included. Say what our code writes in the worst case for a stranger (records per write), and whether joining small records helps. No further change without a report.
8. Trusted devices are unchanged.

## Tests

- The four tests of `reset_over_tcp_tests.rs` stay as strict as they are; adapt the amount of data to the smaller buffer and keep the precondition proven.
- New over real TCP: an honest stranger that starts to read after 2 s gets everything and a normal end; a stranger that ends its direction before and during the wait gets a reset; a failing question means reset.
- With the paused clock and test doubles: the order of the calls for yes, late yes, never, and an error; the one limit of 5 s.
- Planted defects: end before the answer, yes on an error, two limits of 5 s, linger after the wait, the buffer not set for refused connections, a trusted device treated as a stranger. Report caught of planted.

## Acceptance

- `cargo test --workspace`, 50 repeated runs of the session tests, clippy for Linux and for `x86_64-pc-windows-msvc`, fmt, `cargo deny --locked check`, the fuzz crate builds, style gate. The four suites that fail because of WP-1.2s (list in `reviews/WP-1.2s.md`) are expected; name any other.
- `spikes/S7/desktop/` is outside the scope; the orchestrator deletes it with the workflow after `docs/research/spike-S7-stranger-close.md` is written.
- What only Windows CI can prove, listed. No git writes. Report under 30 lines, NEW DEPENDENCIES, CHANGED PATHS.
