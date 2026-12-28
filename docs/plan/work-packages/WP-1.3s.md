# WP-1.3s: Windows: a stranger that reads nothing got a normal end in place of a reset

- Owner agent: wdt-rust-engineer
- Lane: B
- Path scope: `desktop/crates/wdt-session/`, `desktop/crates/wdt-tcp-acknowledgement/`
- Tags: `security`, `reliability`
- Depends on: WP-1.3r (c5091b5), WP-1.3o (24e4eee). Stops lane B until Desktop Windows is green.
- Size: at most 300 changed lines; stop with a report before passing it

## What happened

Run 52401782044 (Desktop Windows, 2dfc24b, `windows-latest`): 293 of 294 tests of `wdt-session` passed. One failed: `a_stranger_that_reads_nothing_gets_a_reset_over_tcp_when_we_close`:

"no reset, although a zero linger was set while bytes were still on our side: the peer takes at most 4124 bytes and held 4124 before the close, we wrote 6186, it read 6186, then Ok(6186)"

So the system said yes, we ended our direction, and the peer later read everything and a normal end. The test stopped `cargo test`, so the tests of `wdt-tcp-acknowledgement` (with the new keepalive test) did not run. All other workflows are green.

## Two explanations

- (a) The yes was true: during the wait the peer's system took the missing 2,062 bytes into its buffer after all (its limit was measured with 500 ms of quiet). Then nothing was left with us, the behaviour is what D-90 wants, and the test expects too much.
- (b) The yes came early: bytes were still with us when we ended our direction, and Windows delivered them after our close. Then D-90 way b has a hole for a silent peer, which is more serious than anything in FU-129.

The output cannot tell them apart. Do not choose one without evidence, and do not weaken the test on a guess.

## Scope

1. Evidence that exists: the raw output of the probe (`/tmp/claude-1001/s/911779962004/scratchpad/s7-52338509423/`): is there a silent peer whose acknowledged bytes grew after a quiet second, and by how much beyond its receive buffer? Quote the lines.
2. Make the test tell them apart by itself: after our socket is gone and before the peer reads anything, look (peek) at how many bytes the peer's system holds, and put it in the message, with the counters behind the yes if they can be had without a new `unsafe` place. The property of D-90 is: when our direction ended with a normal end, the peer's system held every byte at that moment. A normal end while the peer holds less is a failure, always.
3. A case in which bytes certainly stay with us, so that the reset itself stays proven over real TCP with the system's own answer: choose the amount so that it lies well above what the peer takes and within what our 8 KiB send buffer accepts, and assert the precondition after the wait too, not only before the close. If the peer's system takes everything also then, the case must fail with a clear message and not pass silently.
4. If the evidence of point 1 already proves (b), stop and report; the remedy is a decision of the architect.

## Acceptance

- Linux: the session tests 20 times, clippy for Linux and for `x86_64-pc-windows-msvc` (`CARGO_FEATURE_PURE=1`), fmt, style gate.
- Planted in a scratch copy: a yes that is always true must fail the tests on Linux as far as Linux can show it; say what only Windows shows.
- What the next Windows run will print for (a) and for (b), word for word.
- No git writes, no CI run started or repeated. Report under 25 lines with CHANGED PATHS.
