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

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-28): REQUEST_CHANGES

Blocking:

- `wdt-tcp-acknowledgement/src/send_progress.rs:9` (filled at `windows_send_progress_query.rs:51`): `bytes_out >= written_bytes` can say yes while bytes are unsent, because `BytesOut` also counts repeated bytes. Evidence in run 52338509423, `windows-latest`, peer `reads-slowly-then-stops`, ms=4836: `in_flight=0 out=36882 retransmitted=18 window=0`, with only 36,864 different bytes sent. The surplus is never taken back, an ordinary slow reader builds it up, and a peer that withholds acknowledgements can probably raise it to the whole buffer (inferred). Fix: read `BytesRetrans` too and require `bytes_out - bytes_retransmitted >= written_bytes`, saturating; its offset (68) in the layout assertion; a test row (0 in flight, 118 out, 18 repeated, 100 written: no). In the counter lines of both runners this difference never exceeded the bytes really sent and was exactly 128,248 for the honest peer.

Non-blocking:

- `tcp_sink.rs:81`: a failed setting of the send buffer is harmless on Linux, but on Windows the buffer is the only bound on an early yes. Remember the failure and let `is_everything_acknowledged` return an error.
- `tcp_sink.rs:159`: the trusted case waits only `QUIET_PERIOD` (200 ms) for the end; use `EVENT_LIMIT` there, keep 200 ms for the stranger.
- `session_writer.rs:129`: an owner abort also cuts the acknowledgement wait; allowed by rule 3, but Linux and Windows differ for at most 5 s. For the architect.
- `graceful_close.rs:38`: in a refused connection reading is polled before the 5 s limit, so a source that is always ready starves the limit (artificial source: still open after 12 s; a real flood of 2.9 GB/s closed after 5.01 s). Put `timeout_at` around the whole select.
- `stranger_end_tests.rs`: no case has a slow last write, so a limit counted from the close request would pass; no refused connection is closed over real TCP.

Judgements: every ending of a stranger leaves nothing, provided the yes is right; an honest stranger gets its last record and a normal end if it reads within 5 s; errors mean no; one deadline; trusted and own connections make the same calls as before; the `unsafe` block has the shape of D-59 point 5; the three choices beyond the brief are right except the ignored buffer failure; the all-zero key is correct. By the numbers of the probe the TCP preconditions fit both Windows runners (computed, not run).

Directions of the orchestrator: fix all except `session_writer.rs:129`, which goes to FU-128 with the status note on `BytesOut`.

## Engineer round 3 summary (fixes for code review round 1, 2026-12-28)

- All five findings fixed; `session_writer.rs:129` untouched (FU-128). 1,330 changed lines against 1,250, 20 of them lock files. Orchestrator: accepted, the growth is the tests the review asked for.
- The yes needs `BytesOut - BytesRetrans >= written` (saturating), offset 68 asserted. The review's row 118/18/100 gives exactly 100, so it is a yes; the rows are 118 yes, 117 no, 17 no (18 repeated each).
- Open: the probe cannot show whether Windows ever counts a repeat in `BytesRetrans` but not in `BytesOut` (no loss, no keepalive in the probe). Then an honest stranger gets a reset after 5 s instead of the end. Fails closed. For FU-128.
- Beyond the findings: the session path had the same starvation of its limit; the wait in `drain_while_the_writer_closes` is now `unconstrained`.
- New tests: starved limit (both paths), slow last write (session and refused), refused stranger over TCP (end on yes, reset without), failed buffer. All planted defects, old and new, caught.
- Session crate 50 of 50 (288 passed, 1 expected failure). Workspace: 749 passed, 4 failed, exactly the four of WP-1.2s. clippy Linux and msvc, fmt, deny, fuzz build, style gate clean. The Windows path was linted only, not run.

## Code review round 2, narrow confirmation (wdt-code-reviewer, opus, 2026-12-28): APPROVE

- The yes rule is right; the row suggested in round 1 was wrong (118 - 18 = 100 is everything written). The probe line of round 1 stays a no (36,882 - 18 = 36,864).
- Failed buffer setting never gives a yes; `timeout_at` surrounds the whole refused close; eviction stays outside it.
- `unconstrained` is needed and covers only the wait for the writer's end; reading stays under tokio's budget. With an endless source: open at 4.999 s, closed at 5.001 s. Trusted connections keep their calls and limits.
- 8 defects planted one at a time, all caught. Three crates tested, only the expected `trust_scenario_vectors` fails; clippy Linux and msvc, fmt, style gate clean. Nothing ran on Windows.
- Size 1,330 lines: accepted by the orchestrator. `stranger_tests.rs` (one constant made visible) and `bon` in the new crate are in scope.

## Security review (wdt-security-reviewer, opus, 2026-12-28): APPROVE, with a condition for the commit

Condition: the status note on D-59 point 6 and the row in the "Unsafe code" table of ARCHITECTURE.md go into the same commit as the longer guard list. (Orchestrator: the architect writes them now, with the rest of FU-128.)

Non-blocking:
- N1 (inferred) `send_progress.rs:11`: a raw peer that withholds or only selectively acknowledges could get an early yes if Windows then reports `BytesInFlight` 0. At most the 8 KiB buffer plus the last write stay. Name it in D-90 as an accepted remainder; measure once with a lossy or raw peer on real Windows.
- N2 `tcp_socket_options.rs:7`: keepalive starts after 30 s idle, and how Windows counts its byte is unknown. If only in `BytesRetrans`, an honest idle stranger always gets a reset after 5 s. A Windows test with a keepalive of 1 s that still expects the yes answers it. (To WP-1.3o.)
- N3 `unsafe_exception_guard.rs`: nothing checks that `unsafe` in the new crate stays in its Windows file; a text check would do. (To WP-1.3o.)
- N4: `BytesRetrans` is a u32 and wraps after 4 GiB; not realistic, bounded as N1.

Answers: no way found past D-88 to D-90 if the yes is right; every ending of a stranger goes through zero linger; errors never give a yes; `BytesOut - BytesRetrans` was the distinct bytes sent in every counter line of both runners. The `unsafe` call is sound and alone. The reset tells only that the peer was a stranger. Trusted connections unchanged. The zero-key refusal is complete; a loader of stored keys must use `from_private_key`. No new external package; guards as strict as before.

Verified by running: the four crates (only known vector failures); the Windows rule emulated on Linux; 18 hostile rounds over real TCP, no socket with data left, all gone within 5.1 s; clippy msvc; wrong offset, size or version breaks the build. Not run: Windows, lossy links, `cargo deny`. `desktop-windows.yml` runs on `windows-latest` only, so ARM rests on the probe.

## Security look at D-90, D-93 and D-59 (wdt-security-reviewer, opus, 2026-12-28): REQUEST_CHANGES, text only

The committed code stays approved. Leaving N1 until H2 is acceptable if the gate fails closed; no bound now. "No limit on Pongs" is sound, the 13 fit the code. To correct: a bound on unacknowledged writes would use the counters that N1 fools; the 0.5 GB hold for one address and 10 minutes, so it is a rate of about 0.86 MB per second for each address with no known ceiling; "until it gives up" becomes "possibly for as long as the peer wants"; D-89 can have more than one token session. Sent to the architect; the gate is in MASTER_PLAN.md (H2) and FU-129.

Corrected by the architect in `DECISIONS.md` and checked in the diff by the orchestrator (2026-12-28).
