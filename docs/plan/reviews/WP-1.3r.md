# WP-1.3r reviews

## Engineer round 1 summary (wdt-rust-engineer, 2026-12-28): code complete, stopped at the size limit

- 1,090 changed lines against 1,000. Orchestrator: accepted, the required TCP tests caused it; the cap is 1,200.
- Built: D-90 point 2 and way b for sessions and refused connections; one limit of 5 s from the end of writing; every abort ends the wait; only a certain yes counts; send buffer of 8 KiB and linger before the wait for strangers; all-zero key refused; the `unsafe` call alone in the new crate `wdt-tcp-acknowledgement`. Trusted and own connections close as before.
- 335 tests pass in four crates, 3 fail, all from the list of WP-1.2s. clippy clean for Linux and, for the three socket and crypto crates, for `x86_64-pc-windows-msvc`.
- Beyond the brief, for the reviewers: a dropped sink of a stranger resets instead of sending an end; a failed setting of the send buffer is ignored; in a refused connection a peer's end that is not seen yet when the answer is yes can still get our end first (nothing is left then).
- One write of 65,535 bytes does not break the sum of D-89, which counts process memory; strangers get small records, though nothing in the session layer enforces that.
- Small writes: one write per record; a stranger gets a Pong of 19 bytes for each Ping, so 8 KiB bounds bytes and not their number (about 430). A limit on Pongs for strangers would help, joining records only in a burst. No change made.
- Only Windows CI can prove: that the question works on our socket, no early yes, reset and honest end over TCP, the reset of a dropped sink, the capacity measure.

For the architect: status note on D-59 point 6 ("Status note (2026-12-28, D-90): `wdt-tcp-acknowledgement` joins the exception, for its Windows module only: `SIO_TCP_INFO` needs `WSAIoctl`, an `unsafe fn` in `windows-sys`. One block, shape of point 5. The guard list holds it."). ARCHITECTURE.md, crate table: `crates/wdt-tcp-acknowledgement`: asks Windows whether everything written to a TCP socket is acknowledged (D-90), nothing else. "Unsafe code": add "and `wdt-tcp-acknowledgement` (D-90)" and the row: `windows_send_progress_query.rs`, `send_progress`; `WSAIoctl` with `SIO_TCP_INFO`; open socket, input and output buffers of the given sizes, not overlapped; `BorrowedSocket` keeps it open, all pointers are to locals with sizes taken from them, a failure or another length is an error.

## Engineer round 2 summary (acceptance finished, 2026-12-28)

- Planted: all 6 defects of the brief in 11 variants, all caught. 50 of 50 repeated session runs, each 284 passed and only the expected vector test failed.
- Workspace: 745 passed, 4 failed, exactly the four of WP-1.2s. No flaky test seen.
- clippy for Linux and for `x86_64-pc-windows-msvc` (tcp-acknowledgement, session, crypto, platform-clock), fmt, `cargo deny`, fuzz build with `--locked`, style gate: clean.
- 1,099 changed lines. One more path: `desktop/fuzz/Cargo.lock` (9 lines for the new crate).
