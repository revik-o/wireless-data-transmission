# WP-0.S7 reviews

## Engineer report summary (wdt-test-engineer, 2026-12-28)

- Probe and workflow built, 1,199 lines against a cap of 800. Orchestrator: accepted, the spike is deleted with the fix. The research document is written after the Windows run, with its results.
- Linux, full run, 750 s, every case measured; 124,152 of 128,248 bytes were on our side at the close. Recipes 0, 1, 2, 3 and 5 close fully in all three endings; recipe 4 (linger of 1 s) does not. The honest peer gets everything with recipes 1 to 5. Counters say "all acknowledged" only for the peer that reads at once, never early. A send buffer of 8 KiB leaves 13,984 to 15,424 bytes on our side, the default 1.79 to 2.86 MB.
- Planted hang in two cases, a panic and an error: all four reported, the other cases ran, the summary said that no row can be named, exit 1.
- clippy clean for Linux and `x86_64-pc-windows-msvc`; nothing ran on Windows. On Linux recipe 5 and the counters use `/proc/net/tcp` as a stand-in.
- Readings of D-90 to confirm: "ended before" is after the writes and before the first step; the 600 s case takes a peer that never ends and one that ended before; after a yes, recipe 5 waits out the 5 s, then zero linger and close; the pool figure includes the unread buffers of the peers.

## Narrow review (wdt-code-reviewer, sonnet, 2026-12-28): APPROVE

The recipes make the calls of D-90 in its order, all four readings are sound; the control code, structure version and layout of `SIO_TCP_INFO`, the `netstat` parsing for IPv4 and the reset kinds are right by reading; unreached preconditions feed no row; the raw lines are enough to decide by hand; the workflow is within its limits (about 13 minutes plus build). Nothing ran on Windows. Sent back as small fixes before the push: `long` discards the `yes` of recipe 5; `counters` has no final line after 150 changes; `row` names recipe 3 although recipe 2 is undecided. By hand: the results of the two runners are combined by us; if `BytesIn` counts repeated bytes (unverified), it could hide an early yes.
