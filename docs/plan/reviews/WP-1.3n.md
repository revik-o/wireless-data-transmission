# WP-1.3n reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-28)

- No production change; only `reset_over_tcp_tests.rs`, 267 lines added, 62 deleted.
- Neither explanation is proven. Microsoft's documentation of `closesocket` says that a close with zero linger resets and that the peer's `recv` fails with WSAECONNRESET, but says nothing about a close after `shutdown(SD_SEND)`. So explanation 2, no reset on Windows, cannot be excluded, and the clean end in CI leans toward it.
- The test runs a real accepted socket through `IncomingConnection`, measures what a silent peer takes, writes four times that, proves that every byte was accepted and that the peer does not hold them all, and then closes. Four separate tests.
- How to read Desktop Windows: all four pass: explanation 1, the old test missed its precondition. "no reset, although a zero linger was set": explanation 2. "did not set a zero linger": setting it failed, a production fault. "precondition not reached": undecided, with the part named.
- Smallest candidate fix if explanation 2 holds: zero linger set before `SessionWriter::end_direction` shuts down. Nothing shows that Windows honours that order, and pitfall 17 of CROSS_LANGUAGE_NETWORKING.md warns about an early linger, so the architect decides.
- Linux: the peer takes at most 10,240 bytes and holds 6,144 before the close, 48,093 written. 736 workspace tests, 50 of 50 session runs, clippy, fmt, style gate, `cargo deny` and fuzz build clean. Planted "no reset for a stranger": caught by both stranger tests.
- Unproven until CI: the explanation; the measured capacity and the 500 ms wait for "full" on Windows; the trusted cases, which have never run there.

## Narrow code review round 1 (wdt-code-reviewer, opus, 2026-12-28): APPROVE

Nothing blocking. A pass without a reset is very unlikely. "No write in progress" is proven on both systems; "data still on our side" is measured on Linux and rests on the factor of four on Windows, because a peek may show only part of the queued bytes there (from memory). The production path that sets the reset runs unchanged, only the accept wiring of the listener is left out. No time limit decides the result on a busy machine. clippy for `x86_64-pc-windows-msvc`, all targets, is clean (nothing linked or run). Simulated explanation 2 fails with the right message.

How to read CI, corrected: "all four pass" proves that the reset works on Windows; that the old test missed its precondition stays an inference, because the measured capacity is not printed on a pass. The message about the linger (line 253) also fires when only reading it back failed, so check the printed value before calling it a production fault. Line 298 also covers a hang in the measurement or the handshake.
