# Reviews: WP-1.3d

## Engineer report summary (wdt-rust-engineer, 2026-12-23)
- Fuzz, final code, 601 s per target, 0 findings (checked in `~/.cache/wdt-fuzz/<target>/fuzz.log`): record 54,245,940; control message 21,434,561; connection intent 232,108,417; discovery 138,985,380; QR 140,486,217 executions. libFuzzer on stable 1.100.1, no nightly pin, no AddressSanitizer. No change in `wdt-protocol` or `wdt-session`.
- `cargo test --workspace` 565 passed, 0 ignored; clippy, fmt, cargo deny, fuzz unit tests (14), style gate, policy list consistency (9) pass.
- `wdt-eventstream` deviation fixed: tokio rounded the capacity up to a power of two and capacity 0 panicked. The lag point is now exact (`event_subscription.rs`), the capacity is `NonZeroUsize`.
- Hardening: called after logging starts; failure logs one WARN and startup continues.
- New dependency, fuzz crate only: libfuzzer-sys 0.4.13 ((MIT OR Apache-2.0) AND NCSA); transitive arbitrary 1.5.0, jobserver 0.1.36.

## Open conflict: process hardening against desktop portals
- The non-dumpable flag makes xdg-desktop-portal 1.20.3 refuse the app ("Unable to open /proc/PID/root", confirmed by the engineer's probe). D-46 and D-65 (settings portal, `Inhibit`) and the GlobalShortcuts portal need those calls. The engineer found no portal call in today's app.
- Options from the engineer: (a) keep core limit 0, drop non-dumpable; (b) make a portal call on each D-Bus connection before hardening (a portal restart would probably lose it, untested).
- Next: security reviewer's opinion, then a wdt-architect decision before the first portal WP.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES
Blocking:
- C1 `wdt-eventstream/src/event_stream.rs:48`: `stream::unfold` panics when polled again after `None` (reproduced; the old `BroadcastStream` kept returning `None`). Fuse the stream before `.boxed()` or make the end repeatable, and add a test that polls again after the end.

Non-blocking:
- C2 `startup_hardening.rs:96`: `the_hardening_runs_exactly_once` cannot catch a double run (`FnOnce`). Remove it.
- C3 `startup_hardening.rs`: `StartupHardeningOutcome` is discarded by the only production caller. Consider returning nothing and asserting on the log.
- C4 `fuzz_campaign.py:88`: counts artifacts of earlier runs, so a fixed finding stays red (reproduced). Count only new files, or document it.
- C5 `fuzz_campaign.py:127`: no test covers the exit code of `main`. Add one with a stub binary.
- C6 `control_message_decoder.rs:7`: the `decode_first_record_of_session` result is ignored. Consider the same round-trip assertion on success.
- C7 `event_subscription.rs` (KISS): the exact lag point changes nothing at 64 and no production caller sets another capacity; accepted because it meets the literal D-50 text.
- Orchestrator: libfuzzer-sys row in VERSION_BASELINE; TEST_STRATEGY.md:20 still says `cargo fuzz` and nightly and lists path rules and name mapping, which have no target yet; no CI job builds, lints or license-checks `desktop/fuzz`.

Verified: lag accounting under 3 concurrent subscribers and 200,000 events; oracles reached and sound; runner fails on a finding; fuzz crate outside the workspace and the cargo deny graph; workspace tests, clippy, fmt, deny and style gate clean.

## wdt-security-reviewer (opus), round 1: REQUEST_CHANGES
Blocking:
- B1 `application_runner.rs:20`, cause `wdt-session/src/linux_process_hardening.rs:18`: the claim that the app makes no portal calls is false. tao 0.38.0 (`portal.rs`, `window.rs:214`) reads the portal color scheme at every window creation; traced: the hardened build gets `AccessDenied`, the unhardened build gets the answer, and tao drops the error silently. Required: remove `set_dumpable_behavior`, set the soft and hard core limit to 1 instead of 0, update the wdt-session test.

Portal options: (a) recommended, with limit 1. (b) rejected: the portal caches its check per connection, tao opens a new connection per read, and a portal restart refuses the old one. (c) toggling around key use rejected (process-wide, races with portal calls); a separate portal process does not cover tao's own calls.
Reasons for limit 1: with limit 0 the kernel still started systemd-coredump, which logged the crash and stored no core (verified); with limit 1 no coredump entry appeared (verified); other handlers such as Apport may keep memory despite limit 0 (inferred).
What is lost: with Yama ptrace_scope 0 a sibling process of the same user can read WDT memory through `/proc/PID/mem` (verified). With ptrace_scope 1 almost nothing (inferred). Such an attacker can also replace the launcher or preload a library (inferred), so the flag is not a boundary.

Non-blocking:
- S1 `seed_corpus.py:25`: `discovery/payloads.json` (25 payloads) is unused; adding it raised coverage from 1280 to 1306 edges. Add the seeds and rerun the discovery target.
- S2 `README.md:3`, `fuzz_campaign.py:42`: "memory blow-ups" is overstated; set `RLIMIT_AS` for the children.
- S3 `fuzz_campaign.py:41`: unit timeout 10 s hides slow inputs; use 1 s.
- S4 `libfuzzer_statistics.py:16`: exit 0 with zero or unparsed executions counts as clean; treat as failure.
- S5 not fuzzed: preamble, `FrameReader`, Noise handshake messages, stream order (the first three run before authentication). Follow-up.
- S6 `main_window_factory.rs:35`: `.theme(Some(Theme::Dark))` fits D-34 and, by reading, avoids tao's blocking portal read (up to 5 s on the main thread). Separate change.
- S7 the hard core limit is inherited by programs WDT starts. Accept and document.
- Windows no-op: WER dumps can hold key memory; keep the exclusion as a tracked item before H2.
- libfuzzer-sys 0.4.13 accepted; never ships.

## wdt-architect on B1 and S6 (2026-12-23)
- D-79: core limit soft 1 and hard 1, process stays dumpable, same-user processes outside the threat model. Apport reads the core even at limit 0 (from its source), so 1 is stricter than 0. Owner informed through Q-67.
- D-80: main window built with the dark theme set, separate WP before H2.

## Engineer fix round 1 (2026-12-23)
- B1, C1 to C6, S1 to S4 fixed; C7 unchanged. Also libFuzzer's memory limit lowered to 256 MB, `RLIMIT_AS` 512 MiB, unit timeout 1 s.
- Fuzz, final code, 601 s per target, 0 findings: record 54,190,812; control message 27,119,914; connection intent 171,678,843; discovery 93,900,787 (coverage 1282 to 1318 with the payload seeds); QR 135,205,329.
- 566 workspace tests, 22 fuzz unit tests, clippy, fmt, cargo deny, style gate pass.

## wdt-code-reviewer (opus), round 2: APPROVE
- C1 to C6 confirmed; without the fuse the new test fails with the original panic. Runner limits and the wdt-session change checked; 5 s smoke run of all targets clean.
- Non-blocking: the hardening test should fail where the hard core limit is already 0 (D-79), for example in a CI container that sets it.

## wdt-security-reviewer (opus), round 2: APPROVE
- B1 confirmed on a private bus with the real xdg-desktop-portal 1.20.3: the color-scheme read is answered. Core limit 1/1 in the app and both WebKit processes. With a hard limit of 0 the app logs one WARN and keeps running.
- S1 to S4 confirmed with a scratch target through the real runner. A unit just over 1 s that runs only once can be missed (accepted).
- Confirmed now, not in round 1 as D-79 words it: a sibling process of the same user reads the memory of the running app with ptrace_scope 0.
- Not verified: the kernel log line for limit 1, Apport's behaviour, the core socket path of Linux 6.16 and later (D-79 cites sources).
