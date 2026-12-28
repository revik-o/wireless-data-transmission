# WP-1.3n: The reset over real TCP on Windows (fix for the red Desktop Windows run)

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-session/src/`
- Tags: protocol, security
- Depends on: WP-1.3m (212d6d6). Blocks every other WP in lane B until Desktop Windows is green.
- Size: S, estimate under 200 lines, hard stop at 400

## What happened

Run 52288333206 (Desktop Windows, commit edfd298): 268 session tests passed, one failed, and cargo then ran no later crate:

```
reset_over_tcp_tests::a_stranger_that_reads_nothing_gets_a_reset_over_tcp_and_a_trusted_device_every_byte
panicked at crates\wdt-session\src\reset_over_tcp_tests.rs:93:25:
trusted: false, ends before the close: false: 48093
```

So on Windows a stranger that read nothing, and whose session was closed gracefully by us, then read all 48,093 bytes and a clean end. It got no reset. The case is the first of four, so the other three have not run there. The test passes on Linux. `abortable_sink::tests::an_aborted_half_resets_the_connection_without_a_graceful_close_first` passes on Windows.

## Two explanations, neither proven

1. The test does not reach its precondition on Windows. Item 32 asks that our send buffer holds data the stranger has not taken. If the stranger's system took all 48 KB and the end into its own buffers (the 4,096-byte receive buffer may not limit a loopback connection there), nothing was left on our side, and the peer read what it already had.
2. The production code gives no reset on Windows after the end of our direction was sent. Then the kernel memory hole that D-89 closes is open on Windows.

## Scope

1. Find out which one it is. Start from the documentation of Windows sockets (`SO_LINGER` with zero after `shutdown(SD_SEND)`, buffering on loopback) and from the code of `abortable_source.rs` and `abortable_sink.rs`. The workstation is Linux, so the proof has to come from CI: make the test itself tell the two apart, by proving its precondition before the close (data is still on our side) and by failing with a message that names which part failed.
2. Make the test reach the state of item 32 on both systems: the send buffer holds data that the stranger has not taken, and no write is in progress. For example, find out first how much a peer that reads nothing takes, instead of assuming 48 KB. No fixed sleep, no gate by operating system.
3. If explanation 2 is true or cannot be excluded by the documentation, say so before you change production code, with the smallest fix you see. Do not weaken the assertion to make Windows pass.
4. All four cases report their own result, so that one failure does not hide the others.

## Acceptance

The commands of `WP-1.3m.md`, 50 session runs with mixed thread counts, and the defect "no reset for a stranger" planted once and caught on Linux. A run that hangs or fails is reported with its output, not rerun. The orchestrator pushes; Desktop Windows judges. No git writes. Report under 20 lines: the explanation with its evidence, what is still unproven, the change, results, CHANGED PATHS.
