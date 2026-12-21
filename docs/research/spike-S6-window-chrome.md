# Spike S6: desktop window chrome

Work package WP-0.S6 (Rust, `spikes/S6/desktop/`), December 2026. Review: `docs/plan/reviews/WP-0.S6.md`. Full tables, scripts and the Windows H1 script: `spikes/S6/desktop/README.md`. Screenshots: `spikes/S6/desktop/screenshots/`.

## 1. Question

Does a frameless Tauri 2 window (`decorations: false`) with a title bar drawn in the page keep the native window behaviour that D-31 promises on Linux (GNOME and KDE on Wayland, X11) and Windows 10 and 11? Which mechanisms from D-46 work, and what must the future `wdt-window-chrome` crate do?

## 2. Answer

- D-31 and D-46 hold on Linux. `startDragging`, `startResizeDragging` from page-drawn handles, the GTK window menu on right-click and the desktop's double-click action work on GNOME 48.7 and KDE 6.3.6 on Wayland. Drag to the top maximizes, drag to a side tiles, keyboard tiling works, and the maximize icon follows every system change.
- Start a drag only after the pointer has moved 4 px with the button held. Otherwise a double-click starts a compositor move that swallows the second click. The 4 px value is a design choice, not measured.
- Linux draws no system shadow and no rounded corners for the undecorated window under KWin (Wayland or Xwayland), even with `shadow: true`. A positive control (a decorated window in the same KWin run) showed 22 to 26 px of frame and shadow; the app showed 0 to 1 px.
- The order of the button layout source: the portal `button-placement` key, then `kwinrc` (`ButtonsOnLeft`/`ButtonsOnRight`) on KDE, then the GNOME `button-layout` key, then the default. The installed portals (`xdg-desktop-portal-gtk` and `-kde`) do not serve `button-placement` yet.
- WebKitGTK 2.54.3 ignores unprefixed `user-select: none`; the title bar must also set `-webkit-user-select: none`, or a double-click selects the title text.
- Windows: an overlay child window over the maximize button answers `HTMAXBUTTON` (snap layouts flyout on build 22000 and later); the system menu comes from `GetSystemMenu` and `TrackPopupMenuEx`; every Win32 call runs on the main thread. This is compile-checked and unit-tested only: every Windows row is open for checkpoint H1.
- D-59 needs an amendment: the Windows module needs 26 `#[expect(unsafe_code)]` items (22 thin Win32 wrappers, the `SUBCLASSPROC` callback, two `unsafe fn` helpers over the subclass reference data and the overlay constructor), not one callback.

## 3. How it was measured

Private compositors only, never the owner's session: `kwin_wayland --virtual` 1280x800, headless `gnome-shell` 48.7, and a GDK X11 client under KWin's rootless Xwayland as an X11 proxy. Each script starts its own `dbus-daemon` and refuses to clean up unless the bus is that private one (`scripts/test_private_session.sh` proves the refusal). Input goes in below the app through KWin `org_kde_kwin_fake_input` and `org.gnome.Mutter.RemoteDesktop`, so the compositor itself performs move, resize, snap and menus. The page logs each event and the window state is read back from the page.

## 4. Results, Linux

M = measured, D = documented, H1 = needs a real desktop at checkpoint H1.

| Row | GNOME Wayland | KDE Wayland | X11 (proxy) |
|---|---|---|---|
| Move by `startDragging` | M | M | M |
| Drag to top maximizes, to a side tiles, down from maximized restores | M | M | M |
| Restore by dragging down from a tile | M | not proven (window stayed tiled) | H1 |
| Resize from edges and corners | M | M | M |
| Double-click toggles maximize | M, setting change followed | M | M |
| Window menu on right-click | M (content not seen) | M (content not seen) | M (content not seen) |
| Alt+Space window menu | H1 | H1 | H1 |
| Keyboard tiling, icon follows | M (restore keys H1) | M (Meta+PgDown restores) | H1 |
| Button layout | M (GNOME key) | M (`kwinrc`) | M (`kwinrc`) |
| System shadow, rounded corners | H1 | none | none |
| Accessible names | M (`aria-label`), screen reader H1 | same | same |

## 5. Results, Windows

All rows H1 on Windows 10 and 11: move and snap, resize borders (from tao), double-click, system menu on right-click and Alt+Space, snap layouts flyout (Windows 11 only; no overlay below build 22000), Win+Arrow tiling, shadow and rounded corners (Windows 11 draws them for a shadowed undecorated window), icon state, Narrator names, 150 percent scale. The nine-step manual script is in the spike README.

## 6. Gaps and carry-over for WP-3.1

- A real X11 window manager (`kwin_x11`, Xephyr, weston and mutter are not usable on this host) and the GNOME shadow and menu content: H1.
- Production code should answer the hit test through the pure `hit_test` prototype only if the app ever needs more than the overlay; wrap raw window handles in a newtype; replace the blocking main-thread hop inside `async` commands with a oneshot channel and `.await`.
- Design notes from the design review (tokens, icons, drag area, resize band, missing states, design gaps): `docs/plan/reviews/WP-0.S6.md`, design reviewer round 1.
