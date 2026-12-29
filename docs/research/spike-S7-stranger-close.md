# Spike S7: how Windows ends a stranger's connection

Work package WP-0.S7 (Rust, `spikes/S7/desktop/`), December 2026, the probe of D-90 point 4. Review: `docs/plan/reviews/WP-0.S7.md`. Written 2026-12-29 from the printed output of run 52338509423 (commit 81874a3, 2026-12-28), after the spike's code. The last commit that holds the code is to be named by whoever deletes it; 81874a3 is the one that was run.

## 1. Question

Rule: after the close of a stranger's connection the system holds none of its data, and an honest stranger that reads within 5 seconds gets everything and a normal end (D-89, D-90 point 1). On Windows a zero linger after `shutdown(SD_SEND)` sent no reset (CI run 52300996556). Which way of D-90 works on Windows, does `SIO_TCP_INFO` ever say "all acknowledged" too early, and how much does Windows keep, and how long?

## 2. Answer

- Row 3 of the table in D-90, way b, on both runners: end our direction only when everything is acknowledged, otherwise reset.
- A reset without an end (recipe 0) works. So D-90 point 2 holds on Windows.
- Ways a (zero linger before the end), `SD_BOTH` before the close, and c (linger of 1 s) do not work, and neither does the code of that day (recipe 1). Windows still held all 128,248 bytes after 600 s for a silent peer after recipe 1.
- No "yes" came before the peer had everything.
- A send buffer of 8 KiB bounds what stays on our side to the buffer plus the last write (about 118,780 bytes for a write of 65,535), not to 8 KiB.

## 3. Setup

- One program, plain sockets (`socket2` 0.6.7, `windows-sys` 0.101.0, Rust 1.100.1), no product code. Workflow `.github/workflows/spike-s7.yml`, release build.
- Runners `windows-latest` (x86_64; Windows Server 2025 according to D-90) and `windows-11-arm` (aarch64). The output prints only the architecture, not the OS build or image.
- One connection: 127.0.0.1, peer receive buffer 4,096 bytes, `TCP_NODELAY`, our send buffer 4 MiB, 8 writes of 16,031 bytes (128,248). The peer's `BytesIn` says what arrived.
- Recipes: 0 abort without ending; 1 end, zero linger, close; 2 zero linger, end, close; 3 end, zero linger, `SD_BOTH`, close; 4 end, blocking close with linger 1 s; 5 end only after "yes" (asked every 20 ms, at most 5 s), else reset.
- Silent peer: never ends, ended before, or ends 1 s after our first step. State from `netstat` 500 ms after the close, then the peer reads. Honest peer: reads from 2 s after the writes.
- "Yes" in the probe: `BytesInFlight` = 0 and `BytesOut` >= written (without subtracting `BytesRetrans`, see 4.3).

## 4. Results

Every case printed `precondition=reached`; the summary of both runners says `not_measured=0`.

### 4.1 Ending one connection (the same on both runners)

| Recipe | Silent peer, all three endings | State after 500 ms | Honest peer |
|---|---|---|---|
| 0 | reset, peer read 0 bytes | gone | not run |
| 1 today | not closed: peer read 128,248 and a normal end | `FIN_WAIT_1`, `LAST_ACK` or `CLOSING` | good |
| 2 (a) | not closed, the same | the same | good |
| 3 `SD_BOTH` | not closed, the same | the same | good |
| 4 (c) | not closed, the same | the same | good |
| 5 (b) | reset, peer read 0 bytes, yes never | gone | good |

About 116,000 bytes (115,954 to 115,960) were on our side at the close. Every close returned in 0 ms. With recipe 5 the honest peer's yes came after 2,010 ms (x64) and 2,005 ms (ARM), when its `BytesIn` read 128,253 and 128,250, a few more than were written (probably window probes, not verified).

### 4.2 How long (600 s, looked at every 10 s)

| Connection | x64 and ARM |
|---|---|
| Recipe 1, peer never ends | `FIN_WAIT_1` at 600 s; peer could still read 128,248 bytes and a normal end |
| Recipe 1, peer had ended | `LAST_ACK` at 600 s; the same |
| Recipe 5, peer has everything, never ends | `FIN_WAIT_2`, `gone` at the 120 s line |
| Open, silent peer (never closed) | `Established` after 605 s; `BytesRetrans` rose to 17 (x64) and 15 (ARM) |

### 4.3 The counters

Peers: reads at once, never reads, reads 256 bytes every 50 ms for 5 s and then stops, resets after 1 s. Watched for 8 s.

- Only the peer that reads at once got a yes (at 5 ms, with 128,248 received). No early yes for any peer on either runner.
- `BytesOut` counts repeated bytes. Example (x64): `out=36882`, `retransmitted=18`. In the 111 readings with counters, `BytesOut - BytesRetrans` never passed 128,248, and reached it only for the peer that had everything. This is why D-90 takes `BytesRetrans` off first; the probe's own test did not.

### 4.4 How much our side holds, one connection, peer never reads

| Send buffer | Write size | x64 | ARM |
|---|---|---|---|
| default (131,072 on x64, 65,536 on ARM) | 19 | 126,977 | 65,550 |
| default | 1,200 | 127,200 | 66,000 |
| default | 65,535 | 184,313 | 118,780 |
| 8,192 | 19 | 4,104 | 8,208 |
| 8,192 | 1,200 | 3,600 | 8,400 |
| 8,192 | 65,535 | 118,778 | 118,780 |

Every case stopped because nothing more was accepted for 1 s.

### 4.5 Nonpaged pool, 100 connections closed with recipe 1

Growth in bytes over the value before. The pool is that of the whole system, and the unread buffers of the peers on the same computer are included.

| Case | Runner | On our side | Right after | 60 s later |
|---|---|---|---|---|
| 1 MiB each | x64 | 103,628,500 | 113,528,832 | 117,039,104 |
| 1 MiB each | ARM | 103,628,700 | 116,326,400 | 115,671,040 |
| 8 KiB filled by writes of 19 | x64 | 410,400 | 80,445,440 | 48,566,272 |
| 8 KiB filled by writes of 19 | ARM | 820,800 | 85,741,568 | 84,848,640 |

All 100 were in `FIN_WAIT_1` both times. Small writes cost far more pool than their bytes; the cause was not measured.

### 4.6 Linux

The engineer's run (`docs/plan/reviews/WP-0.S7.md`; its raw output is not kept): 750 s, 124,152 of 128,248 bytes on our side; recipes 0, 1, 2, 3 and 5 close fully in all three endings, recipe 4 does not; recipes 1 to 5 are good for the honest peer. Recipe 5 and the counters used `/proc/net/tcp` as a stand-in there.

## 5. Limits and gaps

- Loopback only: no packet loss, no delay, no keepalive. Whether Windows counts a repeat only in `BytesRetrans` is unknown (fails closed).
- A peer with its own TCP behaviour that withholds or delays acknowledgements was not tried. The accepted remainder is in D-90; the open measurement on a real Windows 11 is a gate at checkpoint H2.
- No real Windows 11 on x64: a Server system and Windows on ARM. The runner OS builds are not in the output.
- One run per runner. No repetition, so no spread.
- How long beyond 600 s Windows keeps the data is unknown.
- IPv4 only.
- The raw outputs are GitHub artifacts with 30 days of retention (from 2026-12-28). After that the numbers live only in this note, D-90 and the review.

## 6. Who uses it

| Decision or package | What it takes |
|---|---|
| D-90 "Result of the probe" | row 3, way b; point 2 confirmed; times, sizes and the corrected question |
| D-93 | pool cost of small writes (4.5) and writes of 19 bytes on our side (4.4) |
| WP-1.3r (c5091b5) | the `WSAIoctl` call, from `recipes.rs` and `windows_calls.rs` |

With this note, `spikes/S7/` and `.github/workflows/spike-s7.yml` can be deleted (D-75 points 1 and 2). D-75 point 1 stays as the record; `docs/plan/STATUS.md` still says that both wait for this note.

## Sources

- Run 52338509423, artifacts `spike-s7-windows-latest` and `spike-s7-windows-11-arm`, downloaded copies read on 2026-12-29 (two copies, byte identical). The run page was not opened.
- Project files read on 2026-12-29: D-75, D-89, D-90, D-93; `docs/plan/reviews/WP-0.S7.md`, `WP-1.3r.md`; `docs/plan/work-packages/WP-0.S7.md`, `WP-1.3r.md`; `spikes/S7/desktop/`; `.github/workflows/spike-s7.yml`.
