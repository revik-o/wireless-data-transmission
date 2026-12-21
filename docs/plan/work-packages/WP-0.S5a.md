# WP-0.S5a: Spike S5, Linux file manager actions and clipboard monitoring

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `spikes/S5/desktop/linux/` only (its own Cargo project with its own `[workspace]`, not a member of the `desktop/` workspace)
- Tags: research
- Depends on: WP-0.4 (desktop skeleton, single-instance plugin, versions in VERSION_BASELINE.md), committed
- Size estimate: M (under 800 changed lines)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews. WP-0.S5 is split: this is the Linux half; WP-0.S5b (Windows shell entries, Send To, sparse package) follows.

## Goal

Find out, per Linux file manager and per display server, what WDT can integrate today and how, so that WP-5.2 (Linux desktop integration) and WP-4.2 (desktop clipboard monitoring) start from measured facts. The result is a feasibility matrix that the orchestrator turns into `docs/research/spike-S5-os-integration.md` (Linux part) and that the architect uses for OS_INTEGRATION.md and CLIPBOARD.md.

## Scope

1. File manager "Send with WDT" entries for Nautilus, Dolphin, Nemo, Thunar and Caja:
   - write the entry file for each in its own documented format (Nautilus: scripts folder or a `nautilus-python` extension, whichever works without extra packages, and note which needs what; Dolphin: KIO service menu `.desktop` file; Nemo: `.nemo_action`; Thunar: custom action in `uca.xml`; Caja: `caja-actions` or scripts);
   - each entry calls one command line, for example `wdt-desktop --send <paths>`, that the spike stubs with a small binary recording the paths it received (spaces, non-ASCII names, many files, folders);
   - install the entries only into a private `XDG_DATA_HOME`, `XDG_CONFIG_HOME` and `HOME` under a temporary directory, never into the owner's real folders;
   - validate the files with the tools available (`desktop-file-validate` for `.desktop` files, XML well-formedness for `uca.xml`);
   - where a file manager can be started headless or inside a private nested session (Xephyr on a spare display number, or `kwin_wayland --virtual`), check that it loads the entry and, if it can be driven, that invoking it passes the paths correctly. Otherwise mark the row D (documented) or H2 (needs a real desktop) and say why. Caja is not installed on this host: D only.
2. Path forwarding to a running instance: show with the stub how a second invocation hands its paths to the first one. Use the mechanism `desktop/src-tauri` already uses for single instance (read it, do not change it; D-62 covers the hand-over rules) or explain why the spike cannot reach it, and record what WP-5.2 must do.
3. Clipboard monitoring:
   - X11: watch clipboard ownership changes (XFixes selection notify) in a private Xephyr session; measure that a change by another client is seen without polling, and how text and a file list (`text/uri-list`) are read;
   - Wayland: inside `kwin_wayland --virtual`, check whether `ext-data-control-v1` or `wlr-data-control-unstable-v1` is offered and whether a client can watch changes without focus; record the protocol names and versions seen;
   - GNOME on Wayland: record from documentation and, if a headless gnome-shell run can show it, from measurement that Mutter offers no data-control protocol, and what that means (monitoring only while the WDT window has focus, or not at all);
   - pick Rust crates from VERSION_BASELINE.md where they exist (for example `wayland-client`, `x11rb`); new crates go into the report with version and license.
4. `spikes/S5/desktop/linux/README.md`: commands, the matrix (file manager by row; X11, KDE Wayland, GNOME Wayland for the clipboard) with M, D or H2 per cell and how each M was measured, the exact entry files, known gaps, and what WP-5.2 and WP-4.2 should take over.

## Out of scope

- Windows (WP-0.S5b), packaging the entry files into deb, rpm or AppImage (WP-0.5c and WP-8.4), the `desktop/` workspace, any change to the owner's desktop, file manager settings, clipboard or D-Bus session.

## Inputs to read

- `docs/style/CODING_STYLE.md` (always)
- `docs/features/OS_INTEGRATION.md` sections "Linux" and "Rules for every integration"
- `docs/features/CLIPBOARD.md` sections "Sending" and "Sensitive content"
- `docs/architecture/DECISIONS.md` D-15 (clipboard), D-16 (operating system integration), D-62 (single instance hand-over)
- `docs/research/VERSION_BASELINE.md` rows for the crates you use
- `docs/knowledge/LESSONS_LEARNED.md` (spike, private session and style gate lines)
- `spikes/S6/desktop/scripts/private_session.sh` as the pattern for a private D-Bus session and its refusal rule

## Acceptance criteria

1. Entry files exist for all five file managers and validate where a validator exists; installed only under a temporary private home.
2. Each matrix cell is M, D or H2 with its evidence; nothing is claimed as measured that was not run.
3. Clipboard monitoring on X11 is measured without polling; the Wayland data-control availability under KWin is measured; GNOME is stated with sources.
4. `cargo test`, `cargo clippy --all-targets -- -D warnings`, `cargo fmt --check` are clean; no `unsafe`.
5. No comments and full names everywhere, checked with the real style gate run (see commands).

## Required tests

- Unit tests for the path handling of the stub (quoting, spaces, non-ASCII, many paths, URIs versus paths) and for entry file generation if the spike generates them.
- Integration checks that run in private sessions only. A check that expects "nothing arrived" must first prove the path was alive (LESSONS_LEARNED, WP-0.S2).
- Reliability: none.

## Commands to run

- `cd spikes/S5/desktop/linux && cargo test && cargo clippy --all-targets -- -D warnings && cargo fmt --check`
- Real style gate on spike code: copy `tools/style-gate/configuration.json` to the scratchpad without the `spikes/**` exclusion and run the gate with it on `spikes/S5/desktop/linux` (see `tools/style-gate/README.md`, "Checking spike code for real"). The parser is in `tools/style-gate/.python-packages`. Report the real number of files checked.

## Notes from the orchestrator

- Never touch the owner's display (`:0`, `wayland-0`), clipboard, session bus or real XDG folders. Use a spare X display number, private `XDG_RUNTIME_DIR`, private `dbus-daemon` with the refusal check, and stop only processes you started, by process id.
- Report under 80 lines: commands with results, CHANGED PATHS, NEW DEPENDENCIES (name, exact version, license), SHARED FILE CHANGES PROPOSED. Mark new files with `git add -N` so none stays `??`.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
