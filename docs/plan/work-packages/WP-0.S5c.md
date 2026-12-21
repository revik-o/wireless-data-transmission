# WP-0.S5c: Harden the private-session scripts of spikes S5 and S6 (was FU-44)

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `spikes/S6/desktop/scripts/private_session.sh`, `spikes/S5/desktop/linux/scripts/private_session.sh`, `spikes/S5/desktop/linux/tests/support/mod.rs`, and new test files under `spikes/S5/desktop/linux/tests/` if needed
- Tags: none (spike tooling)
- Depends on: WP-0.S5a, WP-0.S6, committed
- Size estimate: S (under 300 changed lines)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

Spike scripts start private D-Bus and runtime sessions, then clean them up by matching processes and mounts. Each spike's script has a matching gap that the other spike's script does not have. After this WP, both scripts and the Rust test support match only what the private session started, and they refuse to act on an empty value. WP-4.2 and WP-5.2 test harnesses will start from the S5 version.

## Scope

1. `spikes/S6/desktop/scripts/private_session.sh`: the cleanup matches the bus address exactly, so it misses processes whose environment holds `DBUS_SESSION_BUS_ADDRESS=<address>,guid=...` or only `DBUS_STARTER_ADDRESS`. Port the S5 fix: match the address followed by end of value or `,`, in both variables.
2. `spikes/S5/desktop/linux/scripts/private_session.sh`: add direct guards in `list_runtime_directory_processes` and `unmount_runtime_directory_mounts`. If the runtime folder value is empty, not absolute, or `/`, the function returns without listing or unmounting anything.
3. `spikes/S5/desktop/linux/tests/support/mod.rs`, `session_process_identifiers`: match the runtime folder path followed by `/` (or the exact path), so that `/tmp/run-1` does not match `/tmp/run-10`. Do the same for any other prefix match on the runtime path in that function. Add unit tests for the matching helpers: exact address, address with `,guid=`, `DBUS_STARTER_ADDRESS` only, a different address sharing a prefix, and a runtime path sharing a prefix.

## Out of scope

- Any other spike file, `desktop/`, `docs/`, shared files, and changes in behaviour beyond the three items.

## Inputs to read

- `docs/style/CODING_STYLE.md` (shell and Rust sections)
- `docs/knowledge/LESSONS_LEARNED.md`, the WP-0.S5a lines on private sessions and `,guid=`
- The two scripts and `tests/support/mod.rs` themselves

## Acceptance criteria

1. Both scripts refuse an empty or unsafe runtime folder value and match bus addresses with and without `,guid=`, in both variables.
2. The Rust matching helpers have unit tests for the five cases above, and those tests pass.
3. `bash -n` passes on both scripts, and `shellcheck` too if it is installed (say whether it is).
4. `cargo test --lib` or the unit tests only, plus `cargo clippy --all-targets -- -D warnings` and `cargo fmt --check` in `spikes/S5/desktop/linux`, are clean.
5. The real style gate on the changed spike files is clean (scratch config without the `spikes/**` exclusion, as in `tools/style-gate/README.md`, "Checking spike code for real").

## Required tests

- Unit tests for the Rust matching helpers. Shell functions: source the script in a subshell with stubbed inputs (an empty value, `/`, and a scratch folder under the scratchpad) and show that nothing is listed or unmounted for the unsafe values. No real unmount or kill is needed.
- Reliability: none.

## Commands to run

- `bash -n spikes/S6/desktop/scripts/private_session.sh spikes/S5/desktop/linux/scripts/private_session.sh` (and `shellcheck` on both if installed)
- In `spikes/S5/desktop/linux`: run the unit tests only (not the session integration tests), then `cargo clippy --all-targets -- -D warnings && cargo fmt --check`
- The real style gate on the changed spike files

## Notes from the orchestrator

- Do not start any private session, `dbus-daemon`, X server, compositor, file manager or the S5 and S6 integration tests in this WP. During WP-0.S5a, the owner's real session was touched three times. Verify with static checks, unit tests and stubbed function calls only.
- Never touch the owner's display, session bus, runtime folder or processes. Stop only processes you started, by process id.
- Report under 40 lines (OR-5): commands with results, CHANGED PATHS, SHARED FILE CHANGES PROPOSED. Mark new files with `git add -N`.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
