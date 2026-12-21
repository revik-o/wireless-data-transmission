# WP-0.S5b: Spike S5, Windows 11 shell entries, Send To, path forwarding, sparse package

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `spikes/S5/desktop/windows/` only (its own Cargo project with its own `[workspace]`, not a member of the `desktop/` workspace)
- Tags: research
- Depends on: WP-0.4 (desktop skeleton, single-instance plugin), WP-0.S5a (Linux half), D-66, D-67, all committed
- Size estimate: S to M (cap 800 changed lines; stop and report before passing it)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews. This is the Windows half of WP-0.S5; the Linux half (WP-0.S5a) is committed under `spikes/S5/desktop/linux/`.

## Goal

Find out what WP-5.1 (Windows shell) needs, so it starts from checked facts rather than guesses. The target is Windows 11 x64 only (D-66). The workstation runs Linux and has no Windows machine. Most of this spike is therefore exact, documented artifacts plus Rust code that compiles for Windows. Anything that needs a real Windows desktop is marked H2. The result is a matrix that the orchestrator turns into the Windows part of `docs/research/spike-S5-os-integration.md`.

## Scope

1. Context menu registration: the exact per-user registry layout under `HKCU\Software\Classes` for `*`, `Directory` and `Directory\Background` ("Send with WDT", icon, command line `"<install path>\wdt-desktop.exe" send -- "%1"` or `%V` for the background). Write it twice: as an NSIS fragment (`.nsh`, install and uninstall sections, D-48 NSIS installer) and as a `.reg` file for reading. State with sources how Windows 11 calls a classic verb for a multi-file selection: one process per file, or `MultiSelectModel`, and the default limit of 15 items. This is what the merge window of D-67 joins.
2. Send To: the shortcut (`.lnk`) in `%APPDATA%\Microsoft\Windows\SendTo` that runs `wdt-desktop.exe send --`. Give the NSIS `CreateShortCut` line and its removal. State with sources how Send To passes many paths (one call, and the command line length limit of 32,767 UTF-16 units).
3. Argument handling: a small Rust library in the spike that parses `send -- <location>...` from `std::env::args_os()` per D-67 ("Send requests from the system" in OS_INTEGRATION.md). Cover absolute paths, `file://` URIs, relative paths against the working folder, refusal of other schemes, and non-UTF-16 input. On Windows that is an `OsString` with unpaired surrogates, and it maps to the D-67 "name could not be read" reason. Keep it as pure functions, unit tested on Linux by building `OsString` values; on Windows use `std::os::windows::ffi::OsStringExt::from_wide` behind `cfg(windows)`.
4. Hand-over loss (D-67): read how `tauri-plugin-single-instance` (the version in `desktop/src-tauri/Cargo.toml`; read only, do not change `desktop/`) passes the second launch's arguments on Windows, and whether arguments with unpaired surrogates survive. Record what WP-5.1 must do. Cite the plugin source file and line.
5. Sparse package (optional Phase 5 feature: Windows 11 top-level menu and Share target): list from Microsoft documentation the manifest, the `IExplorerCommand` COM handler, the signing requirement, the development certificate steps and the tools needed. Mark the whole row D, or H2 for a later real-machine trial. Write no COM code.
6. Compile check: `cargo check --target x86_64-pc-windows-msvc` for the spike crate (the target is installed; `check` does not link). If a dependency cannot build for that target on Linux, say which one and why.
7. `spikes/S5/desktop/windows/README.md`: the matrix (entry point by row, with M, D, CI-W (could be measured on the hosted Windows runner later) or H2 in each cell, and the evidence for each), the exact entry artifacts, known gaps, and what WP-5.1 should take over.

## Out of scope

- Windows 10 (D-66), the `desktop/` workspace, CI workflows (`.github/` is lane E; if a Windows runner job would turn D cells into M, propose it in the report), the global shortcut, the firewall rule, toasts, real installers or bundles (WP-0.5c, WP-8.4), and any COM, shell extension or `unsafe` code.

## Inputs to read

- `docs/style/CODING_STYLE.md` (always)
- `docs/features/OS_INTEGRATION.md` sections "Windows", "Rules for every integration" and "Send requests from the system (D-62, D-67)"
- `docs/architecture/DECISIONS.md` D-16, D-48, D-62, D-66, D-67
- `spikes/S5/desktop/linux/README.md` (the Linux half: matrix format, hand-over findings)
- `docs/research/VERSION_BASELINE.md` rows for the crates you use
- `docs/knowledge/LESSONS_LEARNED.md` lines on spikes and the style gate

## Acceptance criteria

1. Registry layout, NSIS fragment (install and uninstall) and Send To shortcut lines exist, and each behaviour claim has a source link.
2. Every matrix cell is M, D, CI-W or H2 with its evidence; nothing is claimed as measured that was not run.
3. The argument parser follows D-67 and its unit tests pass on Linux.
4. The hand-over loss for non-UTF-16 arguments is stated with the plugin source reference.
5. `cargo test`, `cargo clippy --all-targets -- -D warnings`, `cargo fmt --check` are clean, and `cargo check --target x86_64-pc-windows-msvc` passes or its failure is explained. No `unsafe`.
6. No comments and full names everywhere, checked with the real style gate run (see commands).

## Required tests

- Unit tests for the parser: spaces, non-ASCII, many locations, `file://` URIs with percent encoding, relative paths, refused schemes, a missing `--`, arguments without `send`, and an unpaired surrogate (built with `cfg(windows)` where needed, plus a Linux equivalent with invalid UTF-8).
- Reliability: none.

## Commands to run

- `cd spikes/S5/desktop/windows && cargo test && cargo clippy --all-targets -- -D warnings && cargo fmt --check && cargo check --target x86_64-pc-windows-msvc`
- Real style gate on spike code: copy `tools/style-gate/configuration.json` to the scratchpad without the `spikes/**` exclusion and run the gate with it on `spikes/S5/desktop/windows` (see `tools/style-gate/README.md`, "Checking spike code for real"). Report the real number of files checked.

## Notes from the orchestrator

- Nothing in this spike touches the owner's desktop session, display, clipboard or D-Bus. No private sessions are needed. Do not start GUI programs.
- Do not write to `desktop/`, `docs/` or any shared file. Put the text for the research note into the README; the orchestrator writes the research note.
- Report under 40 lines (OR-5): commands with results, CHANGED PATHS, NEW DEPENDENCIES (name, exact version, license), SHARED FILE CHANGES PROPOSED. Mark new files with `git add -N` so none stays `??`.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
