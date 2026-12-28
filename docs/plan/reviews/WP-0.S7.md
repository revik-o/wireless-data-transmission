# WP-0.S7 reviews

## Engineer report summary (wdt-test-engineer, 2026-12-28)

- Probe and workflow built, 1,199 lines against a cap of 800. Orchestrator: accepted, the spike is deleted with the fix. The research document is written after the Windows run, with its results.
- Linux, full run, 750 s, every case measured; 124,152 of 128,248 bytes were on our side at the close. Recipes 0, 1, 2, 3 and 5 close fully in all three endings; recipe 4 (linger of 1 s) does not. The honest peer gets everything with recipes 1 to 5. Counters say "all acknowledged" only for the peer that reads at once, never early. A send buffer of 8 KiB leaves 13,984 to 15,424 bytes on our side, the default 1.79 to 2.86 MB.
- Planted hang in two cases, a panic and an error: all four reported, the other cases ran, the summary said that no row can be named, exit 1.
- clippy clean for Linux and `x86_64-pc-windows-msvc`; nothing ran on Windows. On Linux recipe 5 and the counters use `/proc/net/tcp` as a stand-in.
- Readings of D-90 to confirm: "ended before" is after the writes and before the first step; the 600 s case takes a peer that never ends and one that ended before; after a yes, recipe 5 waits out the 5 s, then zero linger and close; the pool figure includes the unread buffers of the peers.

## Narrow review (wdt-code-reviewer, sonnet, 2026-12-28): APPROVE

The recipes make the calls of D-90 in its order, all four readings are sound; the control code, structure version and layout of `SIO_TCP_INFO`, the `netstat` parsing for IPv4 and the reset kinds are right by reading; unreached preconditions feed no row; the raw lines are enough to decide by hand; the workflow is within its limits (about 13 minutes plus build). Nothing ran on Windows. Sent back as small fixes before the push: `long` discards the `yes` of recipe 5; `counters` has no final line after 150 changes; `row` names recipe 3 although recipe 2 is undecided. By hand: the results of the two runners are combined by us; if `BytesIn` counts repeated bytes (unverified), it could hide an early yes.

## Result on Windows (run 52338509423, commit 81874a3, 2026-12-28): row 3 of D-90, way b

Read by the orchestrator from the raw lines. `windows-latest` and `windows-11-arm` agree in every recipe; every case was measured with its precondition reached (about 116,000 of 128,248 bytes on our side); outputs are artifacts of the run for 30 days.

| Recipe | Silent peer, all three endings | Honest peer after 2 s |
|---|---|---|
| 0 reset without an end | reset, entry gone after 500 ms | not tried |
| 1 today | not closed: peer still reads all 128,248 bytes and a normal end | good |
| 2 zero linger before the end (a) | not closed, the same | good |
| 3 `SD_BOTH` before the close | not closed, the same | good |
| 4 linger of 1 s (c) | not closed, the same | good |
| 5 end only when everything is acknowledged (b) | reset, entry gone after 500 ms | good, yes after 2,010 and 2,005 ms |

- How long: after recipe 1 Windows still held all 128,248 bytes after 600 s, the end of the measurement, for both kinds of silent peer. So today's gap has no known end.
- After recipe 5 with a peer that has everything and never ends, the last state is `gone`.
- Counters: no yes came before the peer had everything, for four kinds of peer. The peer's `BytesIn` can exceed what was written (128,253 and 128,250 of 128,248), so it counts a few extra bytes, probably window probes; an early yes by that margin could not be seen here. Loss on the link was not tested (loopback).
- How much, nonpaged pool of the system for 100 closed connections, unread buffers of the peers included: 1 MiB each: 113.5 and 116.3 MB more right after, 117.0 and 115.7 MB after 60 s. 8 KiB filled by writes of 19 bytes: 80.4 and 85.7 MB more right after, 48.6 and 84.8 MB after 60 s, although only 1.2 and 1.6 MB were accepted. So small writes cost far more pool than their bytes; cause not known, to be looked at by the engineer of the fix and the security reviewer.
- The 8 KiB send buffer bounds small writes (4,104 and 8,208 bytes on our side), but one write of 65,535 bytes still leaves about 118,780.
