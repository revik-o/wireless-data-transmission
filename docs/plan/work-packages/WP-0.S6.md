# WP-0.S6: Spike S6, desktop window chrome

- Owner agent: wdt-rust-engineer (the native part and the spike app; a small plain HTML or TypeScript title bar is enough, no Angular needed)
- Lane: B desktop
- Path scope: `spikes/S6/desktop/` (its own Cargo project and Tauri app, not a member of the `desktop/` workspace)
- Tags: research, ui
- Depends on: WP-0.4 (Tauri 2 versions and the desktop shell), committed
- Blocks: WP-3.1

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Goal

Prove or disprove every row of the D-31 behaviour table for a window without system decorations and with our own title bar:
- Linux: X11 and Wayland, on what this host can run;
- Windows: through code, unit tests and compile checks here, with the real Windows 10 and 11 checks listed for checkpoint H1.

The result fills the "Desktop window" table of `docs/features/OS_INTEGRATION.md` per platform, in a report that the orchestrator turns into `docs/research/spike-S6-window-chrome.md`. The architect then confirms or adjusts D-31 and D-46.

## Scope

1. A minimal Tauri 2 app in `spikes/S6/desktop/`, with `decorations: false`, the Tauri version from VERSION_BASELINE.md, and a title bar drawn in the page. It has:
   - a drag region;
   - minimize, maximize-or-restore and close buttons with accessible names;
   - a maximize icon that follows the real window state, including changes the system makes, through window events.
2. A library module, the prototype of the future `wdt-window-chrome` crate (D-31, D-46), with:
   - **Linux:** move and resize through the compositor (Tauri or GTK `start_drag` and `begin_resize_drag`, or what D-46 and `docs/research/R-4-tauri-frameless-window.md` name); the window menu where the platform offers one; reading the desktop button layout through the XDG settings portal (`org.gnome.desktop.wm.preferences button-layout`), with a fallback to minimize, maximize and close on the right; a double-click on the bar that toggles maximize.
   - **Windows:** a `WM_NCHITTEST` subclass that answers `HTMAXBUTTON` for the maximize button rectangle that the page reports, `HTCAPTION` for the drag region and the resize borders; the system menu on right-click and Alt+Space; the D-46 mechanisms for shadow and rounded corners.

   Keep the hit-test decision a pure function (point, rectangles and DPI scale in; hit-test code out), with unit tests that also run on Linux. The `unsafe` rules of D-59 apply: only the Windows module may use `unsafe`, and only through the documented `windows` crate calls. Name the crate version under NEW DEPENDENCIES.
3. Linux measurement on this host. Find out what can be automated without touching the owner's own session:
   - Xephyr or Xvfb with a window manager for X11 (D-58 rule: never the owner's display; use a spare display as `tools/performance-lab` does);
   - a nested Wayland compositor (`weston --backend=wayland` or headless, `kwin_wayland --virtual`, or `mutter --headless`, whichever is installed).

   For each row of the D-31 table record M (measured, with how), D (documented) or H1 (needs a real desktop or Windows). Use `xdotool` or a compositor test client for drags only where it really drives the compositor's move or resize. Otherwise mark the row H1 and say why.
4. Windows: `cargo clippy --all-targets --target x86_64-pc-windows-msvc -- -D warnings` must pass (stub `llvm-rc` method, see `docs/plan/reviews/WP-0.5a.md` and LESSONS_LEARNED.md). List the Windows 10 and Windows 11 checks for H1 as a short manual script, one line per D-31 row.
5. `spikes/S6/desktop/README.md` with:
   - the commands;
   - the table per platform (Windows 10, Windows 11, GNOME on Wayland, KDE on Wayland, one X11 desktop) marked M, D or H1;
   - the known gaps;
   - a recommendation on whether D-31 and D-46 hold as written.

## Out of scope

The real WDT title bar design and tokens (WP-3.1), changes to `desktop/`, Android, and the owner's real desktop session.

## Inputs to read

- `docs/architecture/DECISIONS.md` D-31 and D-46 only.
- `docs/features/OS_INTEGRATION.md` section "Desktop window".
- `docs/research/R-4-tauri-frameless-window.md`.
- `docs/research/VERSION_BASELINE.md`, the Tauri and `windows` rows.
- `CLAUDE.md` code rules: no comments, full names, builder style for three or more fields.

## Acceptance criteria

1. The spike app builds and runs on this host under a nested or virtual display. The hit-test unit tests pass. clippy (Linux and the Windows target) and fmt are clean.
2. The README table covers every D-31 row for all five platforms, honestly marked.
3. Reviewers read the code by hand for style, because the style gate excludes `spikes/**` (LESSONS_LEARNED.md).

## Notes from the orchestrator

- Lesson from spike S2: a test that asserts "nothing happened" must first prove that the path was alive.
- Token budget rules: run each experiment once. Report in under 60 lines: CHANGED PATHS (`git add -N` new files, no `??`), COMMANDS RUN with results, the TABLE, the RECOMMENDATION, NEW DEPENDENCIES.
- Stop every display server, compositor and app you start, by its process id. Never use the owner's own display or Wayland socket.

## Outcome (filled by the orchestrator after the commit)
