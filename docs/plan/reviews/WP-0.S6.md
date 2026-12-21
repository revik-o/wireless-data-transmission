# WP-0.S6 reviews

## Engineer report, round 0 (summary, 2026-12-15)

**Change.** A Tauri 2 spike app in `spikes/S6/desktop/` (43 files):
- a frameless window with a page title bar;
- Linux modules: compositor move and resize, the window menu, button layout from the portal, `kwinrc` or the GNOME key, and double-click handling;
- a Windows module: a `WM_NCHITTEST` subclass and the snap-layout overlay on build 22000 or later;
- the hit-test logic as pure functions;
- `tools/fake-input`, its own Cargo project, which drives KWin's fake-input protocol.

New dependencies:
- tauri =2.13.1;
- zbus 6.6.0 and gtk/gdk 0.19 (Linux);
- windows-sys 0.101.0 (Windows; D-59 point 2 names `windows-sys`);
- wayland-client 0.31.15 (tool only).

**Tests.** 39 unit tests and 5 configuration tests. clippy (Linux and Windows target) and fmt are clean. The Windows code is compile-checked only.

**Measured** on private compositors (`kwin_wayland --virtual`, headless gnome-shell 48.7) and an Xwayland proxy for X11:
- move;
- drag to maximize or tile;
- resize from edges and corners;
- double-click;
- the window menu (reported shown, content not seen);
- keyboard tiling on GNOME and KDE;
- the maximize icon following the window state;
- the button layout on KDE and GNOME;
- no shadow on KDE or Xwayland.

The owner's display and dconf were not touched.

**Needs checkpoint H1:** all Windows rows, the GNOME shadow and menu content, a real X11 window manager, and the portal `button-placement` key.

**Recommendation:**
- D-31 and D-46 hold on Linux;
- add a 4 px drag threshold before `startDragging`;
- expect no Linux shadow;
- the button layout source order is: portal, then `kwinrc`, then the GNOME key, then the default;
- amend D-59 for one `unsafe extern "system" fn` subclass callback.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. All Win32 work (overlay create, move, destroy, `TrackPopupMenuEx`) runs on tokio worker threads from `async` commands. It must run on the main thread (`commands.rs:21-79`, `windows/mod.rs:61-93`).
2. Alt+Space is claimed in the README and the H1 script but not implemented.
3. The README overstates the Windows hit test: the only call always yields `HTMAXBUTTON`.
4. The D-59 request understates the unsafe surface (about 23 items). `state_from` and `release_state` are safe functions over a raw `usize`, which is unsound.
5. The "no shadow" pixel check has no script and no positive control.
6. Safety: the cleanup scripts kill every process on the current D-Bus session bus without checking that the bus is private. Without `dbus-run-session` they would kill the owner's desktop session, and the GNOME script would rewrite the owner's activation environment.

Non-blocking:
- honest X11 and KDE restore cells;
- cite the run behind the 4 px threshold;
- "translated" is unmeasured;
- the restore keys;
- the full dependency list;
- the name `wide`;
- a 120 dpi test;
- hide the overlay when the maximize button is absent.

Confirmed:
- the button layout order follows the results;
- hit-test coverage, the subclass removal on `WM_NCDESTROY`, and the signed LPARAM;
- no comments; builders used;
- 39 + 5 tests pass, and clippy is clean.
