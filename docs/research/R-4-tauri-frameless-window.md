# R-4: Tauri 2 frameless window

Owner: `wdt-researcher`. Task FU-3. Checked 2026-12-13. Feeds D-31, WP-0.S6 (spike), WP-3.1 and WP-3.2.

Nothing in this file was run on Windows or on a Linux desktop session. The research host is a headless Linux machine without the WebKitGTK headers. Facts come from the published source of the versions the baseline uses (`tauri` 2.13.1, `tauri-runtime-wry` 2.14.0, `tao` 0.38.0, `wry` 0.58.2), from Microsoft documentation and from the portal sources. Every row of the D-31 table still needs the spike.

## Summary

| Question | Finding | Confidence |
|---|---|---|
| Snap layouts flyout on a custom maximize button | The system shows it only when a window answers `WM_NCHITTEST` with `HTMAXBUTTON` for that spot (Microsoft). Windows does not send that message for pointer positions inside the WebView2 area, so Tauri cannot do it from HTML; the issue has been open since 2022 and the maintainers said in 2024 that it will not be solved in Tauri v2. Three MIT crates work around it with a small native child window placed above the HTML button, which answers `HTMAXBUTTON` | High for the mechanism; medium for behavior on a real Windows 11 machine (not run) |
| Wording of D-31 | D-31 says "the native part answers the hit test for the rectangle where the Angular title bar draws its maximize button". That is incomplete: a hit test on the top-level window is not enough. The native part must be a child window over the button (see section 2). This is a clarification, not a conflict, but WP-0.S6 should state it | High |
| Resize borders and shadow on Windows | Built into `tauri-runtime-wry` for undecorated resizable windows (a hit-test child window along the edges). Shadow is `shadow(true)`: on Windows 11 it also gives rounded corners; on Windows 10 a 1 px border | High (source) |
| Move and resize on Linux | `startDragging` and `startResizeDragging` map to GTK `begin_move_drag` and `begin_resize_drag`, which hand the gesture to the window manager or compositor on X11 and Wayland. Tauri also adds its own 5 px resize zones on undecorated resizable windows. No system window menu API exists in Tauri or tao | High for the APIs; Wayland behavior not tested |
| Window menu on Linux | Not in Tauri or tao. GDK has `gdk_window_show_window_menu`, available in the `gdk` crate 0.19.0 (MIT). It needs a real GDK event, so the right-click has to be captured on the WebView with a GTK signal. On Wayland the request is `xdg_toplevel.show_window_menu`, which the protocol says may not show a menu at all | Medium |
| Desktop button layout through the XDG portal | `org.freedesktop.appearance` `button-placement` (type `(asas)`) is in the Settings portal documentation. GNOME's portal implements it and also exposes `org.gnome.desktop.wm.preferences` completely. KDE's portal (master, 2026-12-13) does not implement it; the KDE layout is in `kwinrc` | High for GNOME and KDE; other desktops unchecked |
| Permissively licensed plugins | `tauri-plugin-snap-layout` 1.0.9, `tauri-plugin-frame` 1.1.8, `tauri-plugin-window-controls` 0.2.1, `tauri-plugin-decorum` 1.1.1 are all MIT. No GPL found. All are small single-maintainer projects | High (license); maintenance risk is the owner's call |

## 1. What Tauri 2 already provides

All from crates.io source, 2026-12-13 [T1].

| Need | Tauri API or built-in behavior | Platform notes |
|---|---|---|
| No system decorations | `decorations: false` | |
| Drag the window by the title bar | `data-tauri-drag-region` attribute handled by `window/scripts/drag.js` in `tauri`: left button down starts the drag, a double click toggles maximize ("drag on mousedown and maximize on double click on Windows and Linux"). Buttons, links and inputs inside a region do not start a drag unless they carry the attribute | |
| Start a drag from code | `startDragging()` → `tao::Window::drag_window` | Windows: sends the caption hit-test (`HTCAPTION`) to the window, so the system move loop runs (snapping and drag-to-top apply). Linux: `begin_move_drag` on the GTK window, with the pointer position read from the default seat. macOS not needed |
| Start a resize from code | `startResizeDragging(direction)` → `drag_resize_window` | Windows: system resize through the matching `HT*` code. Linux: `begin_resize_drag` with the GTK edge. Unsupported on macOS and mobile |
| Resize zones on an undecorated window | `tauri-runtime-wry` `undecorated_resizing.rs` attaches them automatically when the window is undecorated and resizable | Windows: a child window `TAURI_DRAG_RESIZE_BORDERS` answering `WM_NCHITTEST` with `HTLEFT` to `HTBOTTOMRIGHT` using `SM_CXFRAME` and `SM_CYFRAME` at the window's DPI; with undecorated shadow only the top edge is handled that way. Linux: a signal on the WebKit view handles button press and touch near the edge with a fixed 5 px inset (times the scale factor) and calls `begin_resize_drag` with the event time. Not active while maximized, not resizable or decorated |
| Shadow and rounded corners | `shadow: true` (config) or `set_shadow` | Windows: "`true` will make undecorated window have a 1px white border, and on Windows 11, it will have a rounded corners". Linux: "Unsupported" (the compositor decides, as D-31 states) |
| Maximize, minimize, close, state | `toggleMaximize`, `isMaximized`, `minimize`, `close`, events `onResized` | Whether the maximize icon follows a maximize caused by Win+Up or the compositor depends on `onResized` firing; check in the spike |

Windows window styles in `tao` 0.38.0 (`window_state.rs`): the HWND keeps `WS_CAPTION | WS_SYSMENU`, plus `WS_SIZEBOX` when resizable and `WS_MAXIMIZEBOX` when maximizable; the non-client area is removed by answering `WM_NCCALCSIZE` with 0 ("return 0 here to make the window borderless"). This means the window still has a system menu and a maximize box in the OS's view, which is what Win+Z and Alt+Space need. Not run.

Tauri has no API for the system window menu (searched `tao` 0.38.0, `tauri-runtime-wry` 2.14.0 and `tauri` 2.13.1 for `show_window_menu` and `TrackPopupMenu`).

## 2. Windows 11 snap layouts

### What the platform requires

Microsoft ("Support snap layouts for desktop apps on Windows 11", updated 2026-06-17) [M1]:

- "If the app's window has the maximize caption button available, the system will automatically show snap layouts" on hover or Win+Z. Custom title bars break this unless the app answers `WM_NCHITTEST` with `HTMAXBUTTON` for the maximize or restore button (sample in the page; the point is mapped from screen to client coordinates and tested against the button rectangle).
- Minimum window width: "at most 500 effective pixels" so that snapping works on common screens; Microsoft recommends 330 epx or less. This is a requirement on the desktop design: the minimum window width in WP-3.1 must be 500 epx or less, preferably 330.

### Why it cannot be done from the top-level window alone

Tauri issue #4531 (open, labels `platform: Windows` and `status: upstream`, opened 2022-06-30) [T2]:

- Maintainer, 2023-06-22: snap layouts open only for `WM_NCHITTEST`, and "Windows doesn't send that message for clicks inside the WebView2 webview", so Tauri cannot trigger it from HTML content.
- Maintainer, 2024-03-30: it will not be implemented for Tauri v2, still blocked by WebView2; 2024-07-10: the WebView2 team showed no interest in a general fix.
- Later comments (2026-01 to 2026-07, self-reported, not maintainer-endorsed) describe a no-fork workaround: a small transparent native child window over the HTML maximize button that returns `HTMAXBUTTON`.

The three crates below implement exactly that, and the code confirms it.

### Candidate crates (all MIT, checked on crates.io and in source)

| Crate | Version | Released | License | Mechanism (from source) | Notes |
|---|---|---|---|---|---|
| tauri-plugin-snap-layout | 1.0.9 | 2026-06-14 | MIT | Creates a `STATIC` child window (`WS_CHILD | WS_VISIBLE`) over the rectangle that the frontend reports, subclasses it, returns `HTMAXBUTTON` for `WM_NCHITTEST`, tracks the non-client mouse leave, emits enter and leave events to the frontend for hover styling, and on `WM_NCLBUTTONUP` sends `SC_MAXIMIZE` or `SC_RESTORE` to the parent. Scales by the window DPI | Windows 11 build 22000 or later only; no-op elsewhere. Uses `windows-sys` 0.61 |
| tauri-plugin-frame | 1.1.8 | 2026-05-17 | MIT | Registers its own window class, creates an overlay window over the buttons, subclasses the parent window, returns `HTMAXBUTTON`; also injects its own title bar buttons (not wanted: WDT draws its own) | Windows only; plugin injects scripts and needs `withGlobalTauri` |
| tauri-plugin-window-controls | 0.2.1 | 2026-09-02 | MIT | Draws all three caption buttons natively in layered child windows above WebView2 (Segoe Fluent Icons); the maximize region returns `HTMAXBUTTON`; needs an application manifest declaring Windows 8 compatibility | Draws its own buttons, which conflicts with the Angular title bar and the design. Requires `tauri` 2.11.2 or newer |
| tauri-plugin-decorum | 1.1.1 | 2024-09-22 | MIT | Overlay titlebar helpers for Windows and macOS; on Linux it shells out to the `dconf read` command for the GNOME button layout | Last release 2024; the `dconf` command is not a portal and not present everywhere. Not suitable |

Assessment for the spike (WP-0.S6): `tauri-plugin-snap-layout` is the closest fit, because it only adds the invisible hit-test window and leaves drawing to Angular. D-31 prefers an own crate `wdt-window-chrome` and allows a plugin "only with a permissive license and after the spike". Recommendation:

1. Implement the same mechanism in `wdt-window-chrome` (a few hundred lines of Win32, one `unsafe` module), with the hit test as a pure function over pointer position, button rectangles and window state, as D-31 requires. Use `tauri-plugin-snap-layout` 1.0.9 as the working reference and as the fallback dependency if the own implementation fails the Windows 11 test.
2. Required behavior of the overlay, taken from the plugin code and to be tested: the child window has to follow the button rectangle on resize and DPI change; mouse hover must be reported to Angular (the overlay hides the HTML button from the mouse); the click must call maximize or restore natively; keyboard and screen reader access stay on the HTML button (the overlay only takes the pointer).
3. Windows 10: no flyout, the overlay is not created (build 22000 and later only).

Self-reported claim that was not verified: a developer posts that the overlay approach worked on Windows 11 build 26200 with Tauri 2.11.5 at 100% and 150% scaling [T2][T3]. The authors of two PRs say they could not test on Windows 11. Treat all of it as unproven until the spike runs.

## 3. Linux (GTK3, WebKitGTK; X11 and Wayland)

| Behavior (D-31 row) | What exists | Gap |
|---|---|---|
| Move by dragging, tiling works | `startDragging` → `gtk_window_begin_move_drag(button 1, x, y, timestamp 0)` with the position from the default seat pointer (`tao` 0.38.0, `platform_impl/linux/event_loop.rs`) | The timestamp is 0, not the event time. On Wayland the compositor may refuse a move request that has no matching input event; the resize path passes the real `event.time()`. Test GNOME and KDE on Wayland in the spike |
| Resize from every edge with system cursors | Tauri's 5 px zones (scaled) on the WebKit view call `begin_resize_drag` with the event time | The cursor shape near the edge is not changed by this handler (the handler acts on button press only). The Angular title bar and a CSS border overlay must show the resize cursors. The zone is 5 px, small for pointing; WDT can add its own larger handles that call `startResizeDragging` |
| Double click toggles maximize | `drag.js` calls the maximize toggle for every desktop | The desktop's own double-click action (GNOME `action-double-click-titlebar`, KDE's setting) is not read. GNOME exposes the whole `org.gnome.desktop.wm.preferences` schema through its portal (section 4), so the key can be read there. KDE's `TitlebarDoubleClickCommand` in `kwinrc` was not found in the KWin source checked and stays unverified |
| System window menu on right click | none in Tauri and tao | `gdk::Window::show_window_menu(&mut Event)` exists in `gdk` 0.19.0 (MIT, `gtk` 0.19 series). It needs a GDK event, so capture the right button press on the WebKit view with a GTK signal, exactly as `tauri-runtime-wry` does for resizing. On Wayland it becomes `xdg_toplevel.show_window_menu(seat, serial, x, y)`; the protocol says "There are no guarantees as to what menu items the window menu contains, or even if a window menu will be displayed at all" [L1] |
| Keyboard tiling | Provided by the window manager or compositor | Nothing to do |
| Shadow | `shadow` is unsupported on Linux | Compositor decides. Whether an undecorated GTK window gets a shadow on GNOME and KDE was not checked; screenshot comparison in the spike |
| Maximize icon follows state | `isMaximized` and `onResized` | GTK state events on Wayland were not tested |

`tauri-runtime-wry` 2.14.0 depends on `gtk` 0.19 and `webkit2gtk` 3, both MIT (`gtk` 0.19.0 released 2026-09-08; `webkit2gtk` 3.1.0 released 2026-12-02) [T1].

## 4. Desktop button layout through the XDG portal

### Portal interface

- The Settings portal, version 2 of the interface, lists `org.freedesktop.appearance` `button-placement` of type `(asas)`: "the system's preferred arrangement of buttons on the titlebar", leading and trailing lists of `close`, `minimize`, `maximize`; unknown values must be ignored. In left-to-right locales the first list is on the left; in right-to-left locales it swaps [P1]. The same page says the portal "is not for general purpose settings" and that implementations may provide undocumented extra keys.
- Methods: `ReadAll`, `ReadOne` (since version 2; `Read` is deprecated), signal `SettingChanged(namespace, key, value)`. A client can subscribe to changes.

### Implementations (source read 2026-12-13)

| Desktop | Portal backend | Result |
|---|---|---|
| GNOME | `xdg-desktop-portal-gnome` `src/settings.c` | Implements `button-placement` from the `button-layout` GSettings key of `org.gnome.desktop.wm.preferences` (the string is split at `:` and `,`; unknown buttons are removed). It also exposes every key of `org.gnome.desktop.wm.preferences`, `org.gnome.desktop.interface` and others in `ReadAll` [P2] |
| KDE Plasma | `xdg-desktop-portal-kde` `src/settings.cpp` (master) | `org.freedesktop.appearance` has only `color-scheme`, `accent-color` and `reduced-motion`. No `button-placement` [P3]. KDE keeps the layout in `kwinrc`, group `org.kde.kdecoration2`, keys `ButtonsOnLeft` and `ButtonsOnRight`. Letter codes (KWin `decorations/settings.cpp`): `M` menu, `N` application menu, `S` on all desktops, `H` help, `I` minimize, `A` maximize, `X` close, `F` keep above, `B` keep below, `E` exclude from capture, `_` spacer. Defaults when unset: left menu, on-all-desktops, exclude-from-capture; right help, minimize, maximize, close [P4] |
| Other desktops (Xfce, Cinnamon, MATE, others) | not checked | Fall back to the right-hand side order minimize, maximize, close, as D-31 specifies |

Recommendation for `wdt-window-chrome` on Linux: read `org.freedesktop.appearance` `button-placement` with `ReadOne` (and subscribe to `SettingChanged`) through D-Bus; if the key is missing or empty, on a KDE session read `ButtonsOnLeft` and `ButtonsOnRight` from `kwinrc`; otherwise use the right-hand default. Libraries: `zbus` 6.6.0 (already planned) or `ashpd` 0.14.3 (MIT, 2026-11-21); `ashpd` 0.14.3 has no typed button-placement accessor (checked in its source), so a generic read is needed either way. Do not shell out to `dconf` (the approach of `tauri-plugin-decorum`).

Cross-check with R-5: the same D-Bus connection also serves the sleep inhibitor (portal Inhibit).

Not verified: other compositors' portals; behavior in a Flatpak or Snap sandbox (out of scope, D-29).

## 5. Spike checklist for WP-0.S6 (derived)

1. Windows 11: overlay child window returns `HTMAXBUTTON`; flyout shows on hover and on Win+Z; click maximizes and restores; hover styling from events; 100%, 150% and 200% scaling; two monitors with different DPI; minimum width at most 500 epx (330 preferred).
2. Windows 10: caption move, resize, double click, Alt+Space system menu, right-click menu (own `GetSystemMenu` plus `TrackPopupMenuEx` path, not provided by Tauri or tao).
3. Both Windows versions: shadow, 1 px border color in a dark theme, rounded corners on 11, maximized state icon after Win+Up and after dragging to the top edge.
4. GNOME Wayland, KDE Wayland, one X11 desktop: `startDragging` with timestamp 0, resize by Tauri's 5 px zone and by own handles, double click, right-click menu through `gdk::Window::show_window_menu`, tiling by drag and by keys, shadow, icon follows state, reading the button layout (portal on GNOME, `kwinrc` on KDE).
5. Record anything that fails as a conflict with D-31, with the platform and the compositor version.

## Conflicts with decisions

None. One clarification for D-31 (section 2): the Windows hit test needs a child window over the maximize button, not just an answer from the top-level window. And one requirement to add: minimum window width of 500 epx or less (Microsoft guidance).

## New dependencies for the baseline

| Item | Version | Released | License | Source |
|---|---|---|---|---|
| tauri-runtime-wry | 2.14.0 | 2026-12-12 | Apache-2.0 OR MIT | [T1] |
| tao | 0.38.0 | 2026-11-24 | Apache-2.0 | [T1] (single license, not dual) |
| wry | 0.58.2 | 2026-11-26 | Apache-2.0 OR MIT | [T1] |
| gtk (gtk3-rs fork used by tao and wry) | 0.19.0 | 2026-09-08 | MIT | [T1] |
| gdk | 0.19.0 | 2026-09-08 | MIT | [T1] |
| webkit2gtk | 3.1.0 | 2026-12-02 | MIT | [T1] |
| tauri-plugin-snap-layout (reference or fallback) | 1.0.9 | 2026-06-14 | MIT | [T1] |
| ashpd (optional, portal client) | 0.14.3 | 2026-11-21 | MIT | [T1] |
| window-vibrancy (not needed) | 0.8.1 | 2026-09-22 | Apache-2.0 OR MIT | [T1] |

Note: `tao` is Apache-2.0 only (crates.io license field), not dual-licensed. It is a dependency of `tauri`, so it ships in the app; Apache-2.0 is acceptable for the project, but the license table in the baseline must not label it "MIT OR Apache-2.0".

## Sources

- [M1] Microsoft Learn, "Support snap layouts for desktop apps on Windows 11": https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-snap-layout-menu (fetched 2026-12-13, page dated 2026-06-17)
- [T1] crates.io API and crate sources: https://crates.io/api/v1/crates/<name>; sources read from https://static.crates.io/crates/tao/tao-0.38.0.crate, `.../tauri/tauri-2.13.1.crate`, `.../tauri-runtime-wry/tauri-runtime-wry-2.14.0.crate`, `.../tauri-plugin-snap-layout/tauri-plugin-snap-layout-1.0.9.crate`, `.../tauri-plugin-frame/tauri-plugin-frame-1.1.8.crate`, `.../tauri-plugin-window-controls/tauri-plugin-window-controls-0.2.1.crate`, `.../tauri-plugin-decorum/tauri-plugin-decorum-1.1.1.crate`, `.../gdk/gdk-0.19.0.crate`, `.../ashpd/ashpd-0.14.3.crate` (2026-12-13)
- [T2] Tauri issue "Snap layouts support on Windows when using frameless windows": https://github.com/tauri-apps/tauri/issues/4531 (fetched 2026-12-13)
- [T3] Repositories of the plugins, for license and README: https://github.com/Hyph-M/tauri-plugin-snap-layout, https://github.com/clarifei/tauri-plugin-frame, https://github.com/insd47/tauri-plugin-window-controls, https://github.com/clearlysid/tauri-plugin-decorum
- [P1] XDG Desktop Portal, Settings interface: https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Settings.html and https://raw.githubusercontent.com/flatpak/xdg-desktop-portal/main/data/org.freedesktop.impl.portal.Settings.xml
- [P2] xdg-desktop-portal-gnome settings backend: https://gitlab.gnome.org/GNOME/xdg-desktop-portal-gnome/-/raw/main/src/settings.c
- [P3] xdg-desktop-portal-kde settings backend: https://invent.kde.org/plasma/xdg-desktop-portal-kde/-/raw/master/src/settings.cpp
- [P4] KWin decoration settings: https://invent.kde.org/plasma/kwin/-/raw/master/src/decorations/settings.cpp
- [L1] Wayland xdg-shell protocol, `xdg_toplevel.show_window_menu`: https://wayland.app/protocols/xdg-shell
