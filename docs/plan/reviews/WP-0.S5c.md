# Reviews: WP-0.S5c, Harden the spike private-session scripts (was FU-44)

## wdt-code-reviewer (sonnet, spike tooling, OR-5), round 1, 2026-12-21

VERDICT: APPROVE

Blocking: none.

Non-blocking (not fixed; carried as notes for the WP-4.2 and WP-5.2 harnesses):
- `spikes/S5/desktop/linux/scripts/private_session.sh:77-83`: `runtime_directory_is_safe` rejects only empty, `/` and relative values as briefed; `/tmp` would pass and match any command line under `/tmp/`. Unreachable today (the value always comes from `mktemp -d "$TMPDIR/s5-runtime.XXXXXXXX"`); a basename check for `s5-runtime.` would close it.
- `private_session.sh:50` (S5) and `:38` (S6): `environment_names_private_bus` has no own empty-address guard; every caller passes `require_private_session` first. Safe as written.
- `spikes/S5/desktop/linux/tests/support/mod.rs:244`: a runtime path with a trailing slash would not match `<path>/mount`; unreachable (`unique_directory` never adds one).
- `spikes/S6/desktop/README.md:41` still says "that exact address" (out of scope; stale).
- The reviewer did not reproduce the real style gate with the scratch config; the diff was read by hand (no comments, full names). The engineer's real gate run reported clean.

Checks run: scope 5 files, none untracked; `cargo test --lib` 34 passed; `cargo test --test session_process_matching` 7 passed; clippy and fmt clean; `bash -n` on both scripts and the guards test; `bash spikes/S5/desktop/linux/tests/private_session_guards.sh` 0 failures (stub `fusermount3`, two `sleep` processes killed by pid). Owner-session safety: release paths still call `require_private_session` before killing anything; nothing new reaches the owner's bus or runtime folder.
