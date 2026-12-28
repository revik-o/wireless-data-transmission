# WP-1.3n reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-28)

- No production change; only `reset_over_tcp_tests.rs`, 267 lines added, 62 deleted.
- Neither explanation is proven. Microsoft's documentation of `closesocket` says that a close with zero linger resets and that the peer's `recv` fails with WSAECONNRESET, but says nothing about a close after `shutdown(SD_SEND)`. So explanation 2, no reset on Windows, cannot be excluded, and the clean end in CI leans toward it.
- The test runs a real accepted socket through `IncomingConnection`, measures what a silent peer takes, writes four times that, proves that every byte was accepted and that the peer does not hold them all, and then closes. Four separate tests.
- How to read Desktop Windows: all four pass: explanation 1, the old test missed its precondition. "no reset, although a zero linger was set": explanation 2. "did not set a zero linger": setting it failed, a production fault. "precondition not reached": undecided, with the part named.
- Smallest candidate fix if explanation 2 holds: zero linger set before `SessionWriter::end_direction` shuts down. Nothing shows that Windows honours that order, and pitfall 17 of CROSS_LANGUAGE_NETWORKING.md warns about an early linger, so the architect decides.
- Linux: the peer takes at most 10,240 bytes and holds 6,144 before the close, 48,093 written. 736 workspace tests, 50 of 50 session runs, clippy, fmt, style gate, `cargo deny` and fuzz build clean. Planted "no reset for a stranger": caught by both stranger tests.
- Unproven until CI: the explanation; the measured capacity and the 500 ms wait for "full" on Windows; the trusted cases, which have never run there.
