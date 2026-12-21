# Reviews: WP-0.S5b, Spike S5 Windows 11 shell entries, Send To, path forwarding, sparse package

## wdt-code-reviewer (sonnet, spike, OR-5), round 1, 2026-12-21

VERDICT: APPROVE

Blocking: none.

Non-blocking (carried to WP-5.1 as notes, not fixed in the spike; see the research note section 7):
- `src/file_location.rs:41-45`: `file://C:/x` (drive letter in the host slot) becomes the bogus UNC `\\C:\x`; untested. Return none when the host contains `:`, or decide together with the UNC mapping question.
- `src/file_location.rs:40,43,45`: `%5C` and `%2F` decode into path separators; the UNC host is neither decoded nor validated. WP-5.1 canonicalization and the "not found" reason must cover it.
- `artifacts/shell_entries.nsh:2-5`: the macro writes `$0` without Push and Pop, so it can clobber a register the Tauri hook template uses.
- `artifacts/shell_entries.nsh:15` and README "Entry artifacts": `$SENDTO` is used without a cited source (NSIS "Constants" reference). `$SENDTO` has no all-users variant: a per-machine install puts the shortcut into the installing admin's profile.
- `src/send_request.rs:288-297`, `:266-274`: relative-name and UNC tests mostly assert `PathBuf` behavior on Linux (near-tautological); `\foo` and `C:foo` correctly listed as not done.
- `tests/entry_artifacts.rs:11`: a three-string tuple alias; a small struct would be cleaner.
- `tests/entry_artifacts.rs:157-159`: the pinned CreateShortCut line breaks on benign whitespace changes (intended pin).

Verified: every M cell backed by a unit test (6 in file_location, 14 in send_request); the only unrun test (Windows surrogate) labelled compiled-only and CI-W; plugin citations match tauri-plugin-single-instance 2.5.5 `windows.rs` (lines 34/37, 82-90, 101/106, 124, 128, 133, 148/154, 160, 217, 224); Microsoft verb selection model page confirms Document 15, Player 100, Document as default; `.reg` and `.nsh` agree on 11 values, uninstall removes exactly what install writes; D-67 point 1 parser behavior; scope 13 files, none untracked; thiserror 2.0.21 matches the baseline; no `unsafe`, no comments.

Checks run: `cargo test` (20 unit, 5 artifact, 0 ignored), `cargo clippy --all-targets -- -D warnings`, `cargo fmt --check`, `cargo check --target x86_64-pc-windows-msvc --all-targets`: all clean. The real style gate on spike code was not rerun by the reviewer (its scratch-config run was denied by the permission check); the engineer's run reported 6 files checked, no problems.
