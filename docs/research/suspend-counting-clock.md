# A clock that counts sleep, for the pairing screen (FU-136)

Checked 2026-12-29. Serves D-94 and PROTOCOL.md 4.5 and section 11 item 36 (the 120 seconds of the QR token). Nothing here was run across a real sleep.

## 1. Recommendation

| System | Call | How it is reached | New dependency | D-59 |
|---|---|---|---|---|
| Linux | `clock_gettime(CLOCK_BOOTTIME)` | `rustix::time::clock_gettime(ClockId::Boottime)`, safe | none (`rustix` 1.1.7 with `time` is already used by `wdt-platform-clock`) | no new `unsafe` row |
| Windows 11 | `QueryPerformanceCounter` | the existing `query_counter` and `query_frequency` of `wdt-platform-clock` | none | no new row; the two existing rows stay as they are |

Build it as a third clock in `wdt-platform-clock` (proposed name `SystemElapsedClock`): Boottime on Linux, the existing QPC reading on Windows. This adds a clock to D-59 point 1, so D-59 needs a short status note, not a new `unsafe` exception. Do not use `std::time::Instant` or `SystemMonotonicClock` for this timer: on Linux both read `CLOCK_MONOTONIC`, which stops during suspend. A failed reading should count the token as expired (proposal).

## 2. Windows candidates

| Call | Counts sleep and hibernation | Monotonic, resolution | Cost in this project | Verdict |
|---|---|---|---|---|
| `QueryPerformanceCounter` | Yes, documented, connected standby named (quote 1) | "QPC does not go backward"; under 1 microsecond | none, already wrapped | **use** |
| `GetTickCount64` | Yes, documented (quote 2) | counts from system start; 10 to 16 ms | new `unsafe` block, or the `winsafe` crate | second choice |
| `QueryInterruptTime` | Implied only (quote 2 calls the unbiased count the one without sleep); no direct sentence found | one clock tick; Windows 10 or later | new `unsafe` block | no |
| `QueryInterruptTimePrecise` | Implied only, as above | reads the timer hardware; Windows 10 or later | new `unsafe` block | no |
| `QueryUnbiasedInterruptTime` | **No** (counterexample, quote 3). It stays right for retention time (D-35) | one clock tick | planned by D-35 | wrong here |

Microsoft, quoted:

1. QPC: it "returns the total number of ticks that have occurred since the Windows operating system was started, including the time when the machine was in a sleep state such as standby, hibernate, or connected standby." ([time stamps](https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps), updated 2025-12-13)
2. "To retrieve elapsed time that accounts for sleep or hibernation, use the GetTickCount or GetTickCount64 function, or use the System Up Time performance counter." ([Interrupt Time](https://learn.microsoft.com/en-us/windows/win32/sysinfo/interrupt-time), updated 2025-03-11)
3. "Unbiased interrupt-time means that only time that the system is in the working state is counted" and so the count "is not 'biased' by time the system spends in sleep or hibernation." (same page)

Modern Standby is the S0 low power idle model, and Microsoft calls it an expansion of Connected Standby ([Modern Standby](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/modern-standby), updated 2021-03-03). That quote 1 covers it is therefore an inference from "connected standby". Software may run in short bursts during Modern Standby (same page), so a WDT timer may fire while the screen is off.

`std::time::Instant` uses `QueryPerformanceCounter` on Windows and `CLOCK_MONOTONIC` on Unix ([std docs](https://doc.rust-lang.org/std/time/struct.Instant.html), shown for 1.101.0; the 1.100.1 source on the build host says the same for Linux). So today it counts sleep on Windows and not on Linux. The docs promise neither: "it is also not specified whether system suspends count as elapsed time or not."

Linux: `CLOCK_BOOTTIME` is "identical to CLOCK_MONOTONIC, except that it also includes any time that the system is suspended" ([clock_gettime(2)](https://man7.org/linux/man-pages/man2/clock_gettime.2.html), man-pages 6.20).

## 3. Safe Rust APIs

Every `windows-sys` function above is an `unsafe fn` (D-59 context). Versions from the crates.io API, 2026-12-29.

| Crate | Latest, date | License | What it offers | In `desktop/Cargo.lock` |
|---|---|---|---|---|
| `rustix` | 1.1.7, 2026-12-22 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT | safe `clock_gettime`, `ClockId::Boottime` | yes, 1.1.7 |
| `nix` | 0.32.0, 2026-11-14 | MIT | `ClockId::CLOCK_BOOTTIME` | no |
| `windows-sys` | 0.101.0, 2026-11-30 | MIT OR Apache-2.0 | `unsafe` bindings only | yes (also 0.61.2 and older) |
| `windows` | 0.101.0, 2026-11-30 | MIT OR Apache-2.0 | `unsafe` bindings (D-59 context) | 0.62.2 |
| [`winsafe`](https://github.com/rodrigocfd/winsafe) | 0.0.29, 2026-09-01, MSRV 1.87 | MIT | safe `GetTickCount64`, `QueryPerformanceCounter`, `QueryUnbiasedInterruptTime` (source read); no `QueryInterruptTime` found | no |
| [`boot-time`](https://github.com/DXist/boot-time) | 0.1.3, 2026-04-06 | MIT | `Instant` on `CLOCK_BOOTTIME`; on Windows re-exports `std::time::Instant` (source read) | no |
| [`suspend-time`](https://github.com/Rippling/suspend-time) | 0.1.2, 2024-07-24 | MIT | the opposite: a clock that ignores sleep | no |

None of the last three is needed. No copyleft licence among them.

## 4. Tokio timers across a sleep

- Tokio's timer takes "now" from `std::time::Instant` (tokio 1.55.0, `src/time/clock.rs`; 1.55.1 of 2026-12-27 was not read) and waits in mio's `epoll_wait` or `GetQueuedCompletionStatusEx` (mio 1.2.6).
- Linux: `epoll_wait` measures its timeout on `CLOCK_MONOTONIC` ([epoll_wait(2)](https://man7.org/linux/man-pages/man2/epoll_wait.2.html)), and so does `Instant`. A `sleep(120 s)` begun 10 s before a suspend still needs about 110 s of waking time.
- Windows 8 and later: the wait's time-out "does not include time spent in low-power states" ([GetQueuedCompletionStatusEx](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-getqueuedcompletionstatusex), updated 2024-08-22). `Instant` has moved on, so tokio sees the deadline passed only when something wakes the thread, at the latest after the rest of the old time-out (inferred).
- So one long sleep is wrong on both systems. Do two things:
  1. Check the elapsed clock at every use of the token and at every accepted connection and `pairingRequest`. This alone makes the refusal correct.
  2. While the pairing screen is open, run a short `tokio::time::interval` (1 s is proposed, `MissedTickBehavior::Delay`) that reads the elapsed clock and closes the screen and the listener. After waking, this is noticed within about one tick.
- Alternative for Linux only: a `timerfd` on `CLOCK_BOOTTIME` (safe in `rustix`). Not recommended, because it is a second code path and Windows has no match in this note.

## 5. How a test injects the clock

As D-59 point 1 already says for the other clocks: the crate exports no trait and no double. The consumer of the timer owns a small port (for example `ElapsedClock::now_nanoseconds`), implements it for `SystemElapsedClock`, and uses a manual clock in tests. Item 36 needs two virtual clocks:

- the clock that does not count sleep: tokio's paused clock (`start_paused = true`, `tokio::time::advance`; `test-util` is already a dev-dependency of `wdt-session`);
- the clock that counts sleep: the manual double.

Test: advance both by 10 s, then only the double by 110 s. A connection or request must be refused at once (check 1). After advancing tokio by one tick the listener must be closed (check 2). With less than 110 s the token is still valid.

## 6. Unproven without a real sleep test

- Windows 11: that QPC advances by the slept time in S3, hibernation and Modern Standby on real hardware and in virtual machines. Only the documentation says so.
- Linux: that `CLOCK_BOOTTIME` advances in suspend-to-idle (s2idle) as in S3 and hibernation. The man page does not name the states.
- Both: how soon the 1 s tick fires after resume, and whether it fires during Modern Standby.
- Both: that no code path delays the check past the first accepted connection after waking.

Proposed manual step (checkpoint H2): show the QR code, sleep for 3 minutes at once, wake, and see that the screen has closed and the old code is refused. Once per system, and once after hibernation.

## Sources

All read on 2026-12-29.

- https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps
- https://learn.microsoft.com/en-us/windows/win32/sysinfo/interrupt-time
- https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-queryinterrupttime
- https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-queryinterrupttimeprecise
- https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-gettickcount64
- https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-getqueuedcompletionstatusex
- https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/modern-standby
- https://doc.rust-lang.org/std/time/struct.Instant.html
- https://man7.org/linux/man-pages/man2/clock_gettime.2.html
- https://man7.org/linux/man-pages/man2/epoll_wait.2.html
- https://crates.io/api/v1/crates/ (rustix, nix, windows-sys, windows, winsafe, boot-time, suspend-time, tokio); crate sources from static.crates.io and the local cargo registry
- Project: `docs/research/PROFILING_AND_CLOCKS.md` section 1, D-59, `desktop/Cargo.lock`
