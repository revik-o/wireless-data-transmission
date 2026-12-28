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

## Result on Desktop Windows (run 52300996556, commit ccda333, 2026-12-28): explanation 2

270 session tests passed, 2 failed: both stranger cases, the session that we close and the one whose peer ends its direction first. Both trusted cases passed. Same message in both failures:

```
no reset, although a zero linger was set while bytes were still on our side: the peer takes at most 32062 bytes
and held 7798 before the close, we wrote 128248, it read 128248, then Ok(128248)
```

What this shows: after `shutdown(SD_SEND)`, a close with zero linger sends no reset on Windows; the peer that starts to read later gets everything and a normal end. So data of a stranger stays with the system after our close, and the hole that D-89 closes on Linux is open on Windows. That bytes were on our side rests on the measured capacity times four. How long Windows keeps the data for a peer that never reads, and how much, is not measured. An abort without the end of the direction before it does reset on Windows (`abortable_sink` test, green).

Candidates for the architect, none tried on Windows:

- a: zero linger set before `shutdown(SD_SEND)` (pitfall 17 of CROSS_LANGUAGE_NETWORKING.md warns about an early linger);
- b: for a stranger, end the direction only when the peer has taken everything that we wrote, and abort without the end of the direction when the 5 s run out. Needs a way to ask Windows for data that is not acknowledged yet;
- c: a smaller send buffer for connections of strangers, which bounds the amount instead of removing it;
- d: accept a bounded amount on Windows.

A small probe with plain sockets, run once in the Desktop Windows workflow, can test a and b and measure how long and how much Windows keeps.
