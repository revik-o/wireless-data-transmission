# Feature: operating system integration

Owner: `wdt-architect`. Decision D-16. Goal: WDT appears wherever data is (files, folders, text, clipboard), so sending takes one or two clicks.

## Android

| Entry point | API | Behavior |
|---|---|---|
| Share sheet target | 19+ | "Wireless Data Transmission" (D-27) in the system share sheet for any file, image, video or text. Opens Share To (legacy 04). On Android 11 and later this, together with the system pickers, is how files from other file managers reach WDT (D-32) |
| Direct Share | 23-28 | One target per trusted device (`ChooserTargetService`) |
| Sharing shortcuts | 29+ | One shortcut per trusted device in the share sheet (modern 02) |
| Text selection menu | 23+ | "Send with WDT" sends the selected text as a clipboard item |
| Quick Settings tile | 24+ (modern) | "Send clipboard" |
| App shortcuts | 25+ | "Send clipboard", most recent device |
| Notifications | all | Receiver status with visibility; actions: Send clipboard, Stop receiving; incoming request with Accept and Decline |
| Quick Share chip | modern, when available | Hands items to Android's own Quick Share for devices without WDT (D-18) |

## Windows

| Entry point | How | Phase |
|---|---|---|
| Context menu on files, folders and folder background | Per-user registry verbs under `HKCU\Software\Classes` (`*`, `Directory`, `Directory\Background`). On Windows 11 they appear under "Show more options" | 5 |
| Send To | Shortcut in the user's SendTo folder. Passes all selected paths in one call | 5 |
| Single instance | Every launch forwards its paths to the running app, which collects them for 300 ms and opens the device picker | 3 and 5 |
| Tray icon and menu | Visibility, Send clipboard, Open, Quit | 3 |
| Global shortcut | "Send clipboard" | 5 |
| Launch at sign-in | Autostart entry, starts minimized to tray | 3 |
| Window | Custom title bar with native move, resize, Aero Snap, the system menu and the Windows 11 snap layouts flyout through an overlay over the maximize button (D-31, D-46, D-65, section "Desktop window" below) | 3 |
| Keep awake during transfers | Power request with `PowerRequestSystemRequired` while data moves, setting on by default. On battery with Modern Standby, Windows still sleeps 5 minutes after the sleep timeout; a closed lid always sleeps; the transfer resumes after wake (D-36, D-47) | 3 |
| Notifications | Toasts, registered through the Start menu shortcut created by the installer | 3 |
| Firewall | The installer adds an inbound rule for the app on private networks. The app explains public-network blocking | 5 |
| Windows 11 top-level context menu and Share target | Need package identity: a sparse package plus an `IExplorerCommand` handler, and code signing | 5 (optional) |

## Linux

| Entry point | How |
|---|---|
| Nautilus (GNOME Files) | A script in `~/.local/share/nautilus/scripts/` (no extra packages needed). A Python extension for a top-level item only when `nautilus-python` is installed |
| Dolphin (KDE) | Service menu `.desktop` file in `~/.local/share/kio/servicemenus/`, marked executable |
| Nemo (Cinnamon) | Action file in `~/.local/share/nemo/actions/` |
| Thunar (Xfce) | A `.desktop` file in `~/.local/share/Thunar/sendto/` (Send To menu). Never edit the user's `uca.xml` |
| Caja (MATE) | A script in `~/.config/caja/scripts/` |
| Open With | Desktop entry with MIME types for files and folders. Never registered as the default handler |
| Tray | StatusNotifierItem over D-Bus, through the `ksni` backend of the `tray-icon` crate; no AppIndicator library (D-44). GNOME needs the AppIndicator extension, which Ubuntu ships by default. Desktops with only the older XEmbed tray show none. Without a tray, every tray action stays in the window, and launch at sign-in starts with the window minimized (D-44) |
| Global shortcut | XDG Desktop Portal GlobalShortcuts where available, X11 key grab otherwise |
| Launch at sign-in | `~/.config/autostart/` entry |
| Window | Custom title bar with compositor move after 4 CSS px of pointer movement, resize handles drawn by the page, edge tiling, the window menu where the compositor offers it, and the desktop's button layout from the settings portal, `kwinrc` on KDE or GNOME's `button-layout` key (D-31, D-46, D-65) |
| Keep awake during transfers | XDG portal `Inhibit` while data moves (flag Suspend, or Suspend and Idle if WP-3.9 shows Suspend alone is not enough), with a logind `idle` lock when no portal answers. Never blocks a closed lid or an explicit suspend; setting on by default (D-36, D-47) |

## Rules for every integration

- Each integration can be turned on and off separately in Settings, under "System integration". Turning it off removes the files or registry entries.
- Uninstalling removes them: Windows through installer hooks, Linux packages through a documented "Remove integrations" action, because the files live in the user's home folder.
- Paths are always passed as separate arguments, never through a shell command string. The app validates every path it receives.
- Flatpak and Snap packaging are out of scope for v2.0, because their sandboxes block file manager integration and the Bluetooth telephony service (D-29, confirmed by the owner in Q-26).
- Labels of context menu entries, desktop entries and file manager actions are translated into Russian and Ukrainian (D-33): `Name[ru]` and `Name[uk]` in Linux files, the active language in Windows registry verbs, rewritten when the language changes. Wording of entries such as "Send with WDT" follows D-27.

## Desktop window (D-31, D-46, D-65)

The custom title bar from `app-refs/desktop-windows/01-nearby.png` is used on Windows and Linux. It must behave like a system title bar. WP-0.S6 ran the checks below; the results and how they were measured are in `docs/research/spike-S6-window-chrome.md`. WP-3.1, WP-3.2 and WP-3.9 turn them into tests. Each cell starts with its state after the spike, then names the expected result and, in brackets, the mechanism under test.

- M: measured by WP-0.S6. GNOME: headless `gnome-shell` 48.7 on Wayland. KDE: `kwin_wayland` 6.3.6, virtual. X11: a GDK X11 client under KWin's rootless Xwayland, a proxy and not an X11 window manager.
- D: documented or set in the configuration, not run on that system.
- H1: open. It needs a real desktop and is checked by hand (D-65 point 10, the spike README's nine-step Windows script). The label is the spike note's. MASTER_PLAN.md runs H1 on the two phones and H2 on the owner's Windows 11 and Arch Linux computers, and no checkpoint has a Windows 10 computer; which checkpoint runs these cells is open with the orchestrator (FU-40).
- none: the system has no such feature, so nothing is expected.

| Check | Windows 10 | Windows 11 | GNOME Wayland | KDE Wayland | X11 desktop |
|---|---|---|---|---|---|
| Drag the title bar to the top edge: maximizes | H1: yes [`startDragging` after 4 CSS px, system move loop] | H1: yes [same] | M: yes [`startDragging` after 4 CSS px, compositor move] | M: yes [same] | M: yes [same] |
| Drag to the left or right edge: tiles to half the screen | H1: yes [same] | H1: yes [same] | M: yes [same] | M: yes [same] | M: yes under KWin; other window managers H1, where they tile |
| Drag down from maximized: restores | H1: yes [same] | H1: yes [same] | M: yes [same] | M: yes [same] | M: yes [same] |
| Drag down from a half-screen tile: restores | H1: yes [same] | H1: yes [same] | M: yes [same] | H1: yes; not proven by the spike, where the move was requested and the window stayed tiled | H1: yes; not proven by the spike, where the window stayed tiled and later pointer steps stalled |
| Move works on the first try, also right after the window opens | H1: yes | H1: yes | M: yes; tao's zero timestamp accepted, so the fallback of D-46 is not built (D-65 point 8) | M: yes [same] | M: yes |
| Resize from each edge and corner, matching resize cursor shown | H1: yes [Tauri border window] | H1: yes [same] | M: yes, driven at the south-east corner and the west edge; the other handles share the code [handles drawn by the page, 6 px edges and 12 px corners, `startResizeDragging`] | M: yes [same] | M: yes [same] |
| Double-click the title bar | H1: maximize and restore | H1: maximize and restore | M: follows `action-double-click-titlebar` read through the settings portal; a change to `minimize` applied at once. Values: toggle maximize, minimize, window menu or nothing | M: maximize and restore | M: maximize and restore; D: GNOME on X11 follows the GNOME setting |
| Double-click on the title text selects no text | H1: yes [`user-select: none`] | H1: yes [same] | H1: yes, not captured [`-webkit-user-select: none`, D-65 point 3] | M: yes, screenshots after a double click on the title text [same] | H1: yes, not captured [same] |
| Right-click the title bar | H1: system menu at the pointer [`GetSystemMenu`, `TrackPopupMenuEx`] | H1: same | M: window menu opened (focus moved to it) [`gdk` `show_window_menu`]; its content H1; nothing if the compositor shows none | M: same | M: same under KWin; a real X11 window manager H1 |
| Alt+Space | H1: system menu [system; the page fallback stays only if the system shows none, D-65 point 7] | H1: same | H1: desktop shortcut, if any | H1: same | H1: same |
| Hover the maximize button | H1: button hover style only | H1: snap layouts flyout [overlay child window answering `HTMAXBUTTON`]; the HTML button shows hover from the overlay's enter and leave events | H1: hover style only, not captured | M: hover style only (screenshot) | H1: hover style only, not captured |
| Click the maximize button | H1: maximize and restore [HTML button] | H1: maximize and restore [overlay sends `SC_MAXIMIZE` or `SC_RESTORE`] | H1: maximize and restore, not driven by the spike | H1: same | H1: same |
| Win+Z | none | H1: snap layouts flyout [system] | none | none | none |
| Snap into each zone of the flyout at 100%, 150% and 200% scaling, and on a second monitor with another scale; the overlay stays exactly over the button after each move | none | H1: yes | none | none | none |
| Win+Arrow or Super+Arrow tiling | H1: yes [system] | H1: yes [system] | M: Super+Up maximizes, Super+Left tiles, the icon follows; the keys that restore H1 [compositor] | M: Meta+PgUp maximizes, Meta+PgDown restores, Meta+Left tiles, the icon follows; Meta+Down from a half tile gave a quarter tile, not a restore [compositor] | H1: where supported; the key steps were not delivered in the proxy run |
| Shadow and corners | D: shadow, 1 px border [`shadow: true`]; H1: border color checked on the dark theme | D: shadow, rounded corners [same]; H1: seen on screen | H1: compositor decides; screenshot recorded | M: no shadow and no rounded corners, even with `shadow: true`; WDT draws none of its own (D-65 point 5) | M: none, same probe under KWin's Xwayland |
| Maximize icon matches the state after Win+Up, a drag to the top or a compositor action | H1: yes [`onResized`, `isMaximized`] | H1: yes | M: yes | M: yes | M: yes |
| Button side and order | D: right | D: right | M: GNOME's `button-layout` read through the settings portal, live changes applied [`SettingChanged`]; H1: `button-placement`, which the installed portal does not serve | M: `ButtonsOnLeft` and `ButtonsOnRight` from `kwinrc`, read at start; H1: `button-placement`, as for GNOME | M: `kwinrc` under KWin; other window managers H1: portal value if present, otherwise right |
| Minimum window width 500 effective pixels or less; the narrow layout shows no clipped content | D: `minWidth` 500 in the configuration, checked by a configuration test; the narrow layout is WP-3.1 | D: same | D: same | D: same | D: same |
| Buttons usable with keyboard and screen reader, translated names | H1: yes (Narrator) | H1: yes; the overlay does not take keyboard focus | M: every button has an `aria-label` (configuration test); keyboard focus, screen reader and translated names H1 | M: `aria-label`; Tab reaches the buttons with a visible focus ring (screenshot); screen reader and translated names H1 | M: `aria-label`; the rest H1 |

Button layout rules (D-65 point 6): the first source that names a button wins, in this order: the portal's `button-placement`, `kwinrc` in a KDE Plasma session, GNOME's `button-layout` key in a GNOME session, then minimize, maximize and close on the right. A layout that leaves a button out is completed to all three on the side where it names close, so GNOME's default `appmenu:close` shows the reference layout; whether hidden buttons should stay hidden is the owner's question from FU-40.

The pure parts of `wdt-window-chrome` have unit tests without a window: the parsers for `button-placement`, the GNOME `button-layout` string and the `kwinrc` letters, the source order and the completion, the double-click values, the Windows build number check, the system menu item states, and the conversion of the reported maximize button rectangle with the window's DPI. The general hit-test function of D-31 is not built, because the overlay covers exactly the maximize button (D-65 point 7). The system-level checks run in tauri-driver tests where the runner allows it, and every H1 cell is checked by hand on a real desktop. A cell that fails is reported as a conflict with D-31, D-46 and D-65, with the operating system build or the compositor version.

## Needs design

- The "Send to device" picker window that context menus and Send To open (WP-5.3): selection summary and the list of nearby devices.
- The "Keep this computer awake during transfers" and "Language" rows in desktop Settings.
- A narrow layout of the main window at the minimum width of 500 effective pixels or less (D-46), and the resize handles along the window edges on Linux.
- Title bar details from the WP-0.S6 design review (`docs/plan/reviews/WP-0.S6.md`, design reviewer round 1; DESIGN_INVENTORY.md G9): the placement of the logo, search, visibility pill and actions when the window buttons sit on the left; caption button states and their tokens (hover, pressed, close hover, inactive window); the restore glyph; a focus ring token for the title bar; the title bar at the minimum width; and whether the Linux window, which has no system shadow (D-65 point 5), gets a 1 px edge line.
