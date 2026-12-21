# WP-0.S6 desktop window chrome spike

Frameless Tauri 2 window (`decorations: false`) with a page-drawn title bar, and the prototype of the future `wdt-window-chrome` crate (D-31, D-46). The spike is a standalone package (own `[workspace]`); the style gate excludes `spikes/**`.

## Layout

- `src/hit_test.rs`, `geometry.rs`: pure hit-test prototype (point, rectangles, DPI scale, maximized state in; `HT*` code out), unit-tested. It is not called by the spike's Windows code: it is the prototype for WP-3.1 if the app ever answers the full hit test itself.
- `src/button_layout.rs`, `button_layout_source.rs`, `double_click_action.rs`, `system_menu.rs`, `windows_version.rs`: pure parsers and decisions, tested on Linux.
- `src/linux/`: settings portal (zbus), GTK window menu, `PlatformWindowChrome` implementation.
- `src/main_thread.rs`: runs a closure on the main thread and returns its result. Every Win32 and GTK call goes through it, because commands are `async` and run on tokio workers.
- `src/windows/`: overlay child window answering `HTMAXBUTTON` for every point (the overlay is exactly the maximize button), system menu, `unsafe` confined to `native_calls.rs` and `snap_overlay.rs` (26 `#[expect(unsafe_code)]` items). On Windows, resize borders come from tao and move from `startDragging`; the spike does not answer `WM_NCHITTEST` for the main window. Compile-checked only.
- `frontend/`: title bar page. `scripts/`: measurement drivers. `tools/fake-input/`: KWin fake-input client (separate Cargo project).

## Screenshots

`screenshots/` (PNG, cropped to the window with ImageMagick, 64 colours, about 100 KB in total). Made by `bash scripts/capture_screenshots.sh <default|left> <output-directory> <scratch-directory>` (private KWin 6.3.6 virtual 1280x800, `spectacle -b -n -f`, input from `s6-fake-input`; `scripts/capture_screenshots.py`; the pointer is parked at (3,3) outside the window unless noted).

- `kde-default-rest.png`: 900x600 window, title bar at rest, default layout (minimize, maximize, close on the right).
- `kde-default-hover-maximize.png`, `kde-default-hover-close.png`: pointer over the maximize button and over close (CSS `:hover`; the Windows overlay hover event is not involved).
- `kde-default-maximized.png`: after a double-click on the title text: maximized (1280x800), the maximize button shows the restore glyph, no text selected.
- `kde-default-focus-visible.png`: click on the title text, Tab twice (keycode 15): the focus ring is on the maximize button.
- `kde-left-rest.png`, `kde-left-hover-maximize.png`, `kde-left-hover-close.png`, `kde-left-maximized.png`: same steps with `ButtonsOnLeft=XIA` in a private `kwinrc` (close, minimize, maximize on the left). No focus shot for this variant (Tab order starts after the title text).
- Not captured: GNOME button-layout variant. Headless gnome-shell has no screenshot driver on this host (see Known gaps), so the left-aligned layout is shown through KDE only. Windows and X11 are not captured.

## Dependencies

- All targets: `tauri` =2.13.1 and `tauri-build` =2.8.1 (exact pins match the lock file), `bon` 3.10.3, `serde` 1.0.230, `serde_json` 1.0.157, `thiserror` 2.0.21.
- Linux: `zbus` 6.6.0, `futures-lite` 2.7.0, `gtk` 0.19, `gdk` 0.19, `webkit2gtk` 3.
- Windows: `windows-sys` 0.101.0 (features Wdk_System_SystemServices, Win32_Foundation, Win32_Graphics_Gdi, Win32_System_SystemInformation, Win32_System_LibraryLoader, Win32_UI_HiDpi, Win32_UI_Input_KeyboardAndMouse, Win32_UI_Shell, Win32_UI_WindowsAndMessaging).
- `tools/fake-input` (separate project): see its `Cargo.toml`.
- Host tools for the scripts: `dbus-daemon`, `kwin_wayland`, `spectacle`, `gnome-shell`, `python3`, ImageMagick `identify` and `convert`.

## Commands

- Tests and checks: `cargo test`, `cargo clippy --all-targets -- -D warnings`, `cargo fmt --check`.
- Windows target: put a stub `llvm-rc` first on `PATH` (a shell script that creates the file after `/FO` and exits 0), then `cargo clippy --all-targets --target x86_64-pc-windows-msvc -- -D warnings`.
- Fake input tool: `cd tools/fake-input && cargo build`.
- KDE Wayland: `cargo build && bash scripts/run_kde_wayland.sh <output-directory> wayland`. X11 client proxy: same with `x11`. Needs `spectacle`.
- GNOME Wayland (headless gnome-shell): `bash scripts/run_gnome_wayland.sh <output-directory>`. Settings change check: `S6_SCENARIO_OVERRIDE=$PWD/scripts/gnome_setting_change.py bash scripts/run_gnome_wayland.sh <output-directory>`.
- Shadow: `python3 scripts/shadow_probe.py <label> <screenshot.png> <shadow|none>` counts non-backdrop pixels in 32 px strips beside the dark window content; a side counts as shadow when more than 2 pixels differ (1 is the window edge); the exit code is 0 when the verdict matches the expectation, 1 when not, 2 when no window is found. The positive control is `bash scripts/run_shadow_control.sh <output-directory>` (exits non-zero when a capture or a probe fails; `S6_UNDECORATED=1` is only an environment marker the app ignores, there to give `env` an argument) (same `S6_BACKDROP` page, a maximized light window behind the app, same KWin, app with `S6_DECORATED=1`; one run captures the control, 22, 23, 26, and the undecorated app, 0, 1, 1).
- Private session rule: the scripts never use `dbus-run-session` or the inherited bus. Each one creates `/tmp/s6-runtime.*`, starts its own `dbus-daemon --session --address=unix:path=<that dir>/bus`, and `require_private_session` (in `scripts/private_session.sh`) refuses (exit 3, nothing killed, no environment change) unless the session bus equals that address, the address is inside `s6-runtime.*`, and the daemon's command line carries it. Only then are processes whose environment holds that exact address stopped, then the daemon, all by process id. `S6_DRY_RUN=1` lists instead of stopping. Proof: `bash scripts/test_private_session.sh` (inherited bus: refused; forged marker pointing at the inherited bus: refused; private bus: only the private daemon would be stopped; it still runs afterwards; failures 0).
- The GNOME settings script starts a private `dconf-service` under a private `XDG_CONFIG_HOME` and refuses to write settings when the running `dconf-service` is not that one.
- Results: `<output-directory>/results.json` (one entry per step with the page's JSON-line events), `app.jsonl`, `results-initial.png`.

## Measured behaviour (M), how it was measured

Input is injected below the app: KWin `org_kde_kwin_fake_input` (KDE) and `org.gnome.Mutter.RemoteDesktop` (GNOME), so the compositor itself performs move, resize, snap and menus. A pointer probe maps screen to window coordinates; a step counts only with events logged after it began. The window state is read back from the page (size, `isMaximized`, icon label).

## Table: Linux

| Row | GNOME Wayland (M: gnome-shell 48.7 headless) | KDE Wayland (M: kwin 6.3.6 virtual) | X11 desktop (M as GDK X11 client under KWin Xwayland: proxy) |
|---|---|---|---|
| Move by `startDragging` | M: first drag after start moved the window (100,60) | M: moved (90,54) | M: moved |
| Alt+Space window menu | H1: compositor shortcut (GNOME), not driven here; the page handler calls `show_window_menu` with `windowOrigin`, which returns false on Linux (the GTK menu needs a pointer press) | H1: same | H1: same |
| Drag to top maximizes | M | M | M |
| Drag to a side tiles | M: left 640x771 | M: left 640x800 | M: left 640x800 |
| Restore by dragging down from maximized | M | M | M |
| Restore by dragging down from a tile | M (left tile restored to 930x650) | not proven: `drag-requested` and `drag-call-returned` were logged, no move events, window stayed 640x800 | H1: drag logged and move events seen, window stayed 640x800, later pointer steps stalled |
| Resize from edges and corners (page handles, `startResizeDragging`) | M: SE and W | M: SE and W | M: SE and W |
| Double-click toggles maximize | M: twice (maximize, restore); the action is read from `action-double-click-titlebar`, `minimize` read after a setting change | M: twice | M: twice |
| Window menu on right-click | M: page reported shown, focus changed; menu content not seen | M: same (focus left the app, Escape returned) | M: same |
| Keyboard tiling and maximize (Super+arrows) | M: Super+Up maximizes, Super+Left tiles, icon follows; the keys that restore are not driven: H1 | M: Meta+PgUp maximizes, Meta+PgDown restores (914x630), Meta+Left tiles, icon follows; Meta+Down from the tile gave 640x400 (a quarter tile, not a restore) | H1: key steps after the pointer stall were not delivered |
| Maximize icon follows system changes | M: every state change above updated the label | M | M |
| Button layout | M: portal has no `button-placement`; the gnome `button-layout` key served through the portal gave `appmenu:minimize,maximize,close` and live changes (`close,minimize:maximize`) re-rendered the bar | M: `kwinrc` `ButtonsOnLeft=XIA` rendered close, minimize, maximize on the left; portal `NotFound` | same as KDE |
| Double-click setting change followed | M: `minimize` read at once | D | D |
| System shadow | H1: no screenshot driver on this headless run | none seen: `scripts/shadow_probe.py` on `results-initial.png` (light `S6_BACKDROP`), 0 non-backdrop pixels left, 1 right and 1 bottom (edge); positive control in the same KWin run with `S6_DECORATED=1`: 22 left, 23 right, 26 bottom (decoration frame and shadow, not separated); the same run also captures the undecorated app: 0, 1, 1 (`scripts/run_shadow_control.sh`, control and measurement share one run) | none seen: same probe, 0, 1, 1 (control from the Wayland run) |
| Rounded corners | compositor decides: H1 | none seen | none seen |
| Accessible names | M: every button has an `aria-label` (configuration test); translation (D-33) not measured; screen reader H1 | same | same |
| Minimum width 500 | M: `minWidth` in config, test | same | same |

## Table: Windows (not run here: D = documented, H1 = manual; every Win32 call runs on the main thread through `run_on_main_thread`, unproven on Windows)

| Row | Windows 10 | Windows 11 |
|---|---|---|
| Move and snap through `startDragging` (no `HTCAPTION` answer in the spike) | H1 | H1 |
| Resize cursors and borders (from tao; `hit_test` is an unused prototype) | H1 | H1 |
| Double-click toggles maximize | H1 | H1 |
| System menu on right-click | H1 (`GetSystemMenu`, item states unit-tested, compiled) | H1 |
| Alt+Space | H1: page handler calls `show_window_menu(windowOrigin)` (compiled); whether the page sees the key or the system handles it first is unknown | H1 |
| Snap layouts flyout and Win+Z | not applicable (overlay not created below build 22000, unit-tested) | H1 (overlay compiled, never run; `HWND_TOP` ordering and position unverified) |
| Win+Arrow tiling | H1 | H1 |
| Shadow and rounded corners | D: `shadow: true` in config | D: Windows 11 draws them for a shadowed undecorated window; H1 |
| Maximize icon follows state | H1 (same page code as Linux, measured there) | H1 |
| Accessible names | H1 | H1 |

## Windows H1 script (Windows 10 and 11, `cargo run --bin s6-window`)

1. Drag the title bar to the top edge: window maximizes; to a side: tiles; drag down from maximized: restores.
2. Hover every edge and corner: system resize cursors; drag each.
3. Double-click the title bar: maximize, then restore; the icon label flips.
4. Right-click the title bar, then press Alt+Space: system menu both times, with Restore, Move, Size, Minimize, Maximize, Close, items greyed correctly, no second menu.
5. Windows 11 only: rest the pointer on the maximize button: snap layouts flyout; choose a cell; button hover state follows; click maximizes. Windows 10: no flyout and no overlay.
6. Win+Left, Win+Right, Win+Up, Win+Down: tile, maximize, restore; the icon follows.
7. Check the shadow, and rounded corners on Windows 11.
8. Tab to each title bar button and read it with Narrator: Minimize, Maximize or Restore, Close.
9. Change the display scale to 150 percent: the overlay still covers the maximize button, and the flyout still appears.

## Known gaps

- The X11 row is a proxy: GDK X11 client under KWin's rootless Xwayland. `kwin_x11` (missing `libxcb-cursor0`), rootful Xwayland, Xvfb, Xephyr without a host display, weston and mutter binaries are not available on this host. Pointer steps after several WM drags stopped arriving in some X11 runs (root cause unknown, Xwayland or fake input), so rows after the tiles are marked H1.
- GNOME headless: no screenshot driver, so shadow and the visible window menu are not seen. The settings portal answers `button-placement` with `NotFound` in `xdg-desktop-portal-gtk` and `-kde` on this host, so that key stays H1 on a real desktop; the fallbacks are what was measured.
- The Windows module is only compile-checked and clippy-clean.
- The page starts a drag only after the pointer moved 4 px with the button held, so a double-click does not start a compositor move that swallows the second click. The 4 px is a design choice: no kept run isolates the threshold (no run compares 0, 2 and 4 px), so the exact value is unmeasured and open for H1.

## Deviations and findings

- `windows-sys` 0.101.0 is used instead of the `windows` crate named in the brief: D-59 point 2 names `windows-sys` for plain Win32 calls.
- D-59 conflict, stated in full: the Windows module has 26 items carrying `#[expect(unsafe_code)]` (crate lint is `unsafe_code = "deny"`, not `forbid`). 22 are thin wrappers in `src/windows/native_calls.rs`, one per Win32 call or small group (version, DPI, module handle, create, destroy, place, subclass install, remove, next procedure, track mouse leave, zoomed, iconic, style, send and post system command, hide, window rectangle, cursor position, system menu, item state, foreground, track menu). 4 are in `src/windows/snap_overlay.rs`: the callback `subclass_procedure` (`unsafe extern "system" fn`, required by `SUBCLASSPROC`), `state_from`, `release_state` and `SnapOverlay::create` (which frees the state when the subclass install fails). D-59 must allow these 26 items in the one module `src/windows/`, not one callback. Nothing else in the crate is `unsafe`.
- Invariant of `state_from` and `release_state` (both `unsafe fn`): the `usize` is the pointer produced once by `Box::into_raw` of an `OverlayState` in `SnapOverlay::create`, stored as the subclass reference data; `state_from` is valid only while the subclass is installed (until `WM_NCDESTROY` on the overlay window, which the callback handles on the window's own thread), and `release_state` is called exactly once, from the `WM_NCDESTROY` branch after `RemoveWindowSubclass`, never afterwards. `SnapOverlay::create` calls `release_state` on the install-failure path, where the subclass was never installed so the callback can never run; no other code holds the value.
- zbus 6.6.0 has no `blocking` module: the portal is read through the async API with `futures-lite` `block_on`.
- WebKitGTK 2.54.3 ignores unprefixed `user-select: none`: a double-click on the title text selected a word. `titlebar.css` now also sets `-webkit-user-select: none`; the maximized screenshots of both layouts are taken after a double-click on the title text.
- Tauri `shadow: true` produced no system shadow on Linux under KWin (Wayland or Xwayland).

## Recommendation

D-31 and D-46 hold. Linux: `startDragging`, `startResizeDragging` (page-drawn handles), the GTK window menu and the double-click action work on GNOME and KDE Wayland as the decision says; add a 4 px drag threshold, and expect no system shadow on Linux (the decision already says the compositor decides). Button layout: the portal `button-placement` key is not served by the installed portals, so the order must be the portal key, then `kwinrc` on KDE, then the gnome `button-layout` key, then the default, as implemented. Windows: the overlay and system menu design is plausible but unproven until the H1 script runs; keep the X11 row and the Windows rows open for H1. Amend D-59 for the 26 `#[expect(unsafe_code)]` items confined to `src/windows/` (see Deviations and findings).
