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
| Window | Custom title bar with native move, resize, Aero Snap, the system menu and the Windows 11 snap layouts flyout through an overlay over the maximize button (D-31, D-46, section "Desktop window" below) | 3 |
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
| Window | Custom title bar with compositor move and resize, edge tiling, the window menu where the compositor offers it, and the desktop's button layout from the settings portal or `kwinrc` (D-31, D-46) |
| Keep awake during transfers | XDG portal `Inhibit` while data moves (flag Suspend, or Suspend and Idle if WP-3.9 shows Suspend alone is not enough), with a logind `idle` lock when no portal answers. Never blocks a closed lid or an explicit suspend; setting on by default (D-36, D-47) |

## Rules for every integration

- Each integration can be turned on and off separately in Settings, under "System integration". Turning it off removes the files or registry entries.
- Uninstalling removes them: Windows through installer hooks, Linux packages through a documented "Remove integrations" action, because the files live in the user's home folder.
- Paths are always passed as separate arguments, never through a shell command string. The app validates every path it receives.
- Flatpak and Snap packaging are out of scope for v2.0, because their sandboxes block file manager integration and the Bluetooth telephony service (D-29, confirmed by the owner in Q-26).
- Labels of context menu entries, desktop entries and file manager actions are translated into Russian and Ukrainian (D-33): `Name[ru]` and `Name[uk]` in Linux files, the active language in Windows registry verbs, rewritten when the language changes. Wording of entries such as "Send with WDT" follows D-27.

## Desktop window (D-31, D-46)

The custom title bar from `app-refs/desktop-windows/01-nearby.png` is used on Windows and Linux. It must behave like a system title bar. WP-0.S6 runs every check below and records the result per cell in `docs/research/spike-S6-window-chrome.md`; WP-3.1, WP-3.2 and WP-3.9 turn them into tests. Each cell names the expected result and, in brackets, the mechanism under test.

| Check | Windows 10 | Windows 11 | GNOME Wayland | KDE Wayland | X11 desktop |
|---|---|---|---|---|---|
| Drag the title bar to the top edge: maximizes | yes [drag region, system move loop] | yes [same] | yes [`startDragging`, compositor move] | yes [same] | yes [same] |
| Drag to the left or right edge: tiles to half the screen | yes [same] | yes [same] | yes [same] | yes [same] | where the window manager tiles |
| Move works on the first try, also right after the window opens | yes | yes | yes; if the compositor refuses tao's zero timestamp, the move starts from the captured button press [`wdt-window-chrome`] | yes [same] | yes |
| Resize from each edge and corner, matching resize cursor shown | yes [Tauri border window] | yes [same] | yes [frontend edge handles, `startResizeDragging`] | yes [same] | yes [same] |
| Double-click the title bar | maximize and restore | maximize and restore | follows `action-double-click-titlebar` read through the settings portal: toggle maximize, minimize, window menu or nothing | maximize and restore | maximize and restore; GNOME on X11 follows the GNOME setting |
| Right-click the title bar | system menu at the pointer [`GetSystemMenu`, `TrackPopupMenuEx`] | same | window menu [`gdk` `show_window_menu`]; nothing if the compositor shows none | same | window manager menu if the window manager offers one [`show_window_menu`] |
| Alt+Space | system menu [system] | same | desktop shortcut, if any | same | same |
| Hover the maximize button | button hover style only | snap layouts flyout [overlay child window answering `HTMAXBUTTON`]; the HTML button shows hover from the overlay's enter and leave events | hover style only | same | same |
| Click the maximize button | maximize and restore [HTML button] | maximize and restore [overlay sends `SC_MAXIMIZE` or `SC_RESTORE`] | maximize and restore | same | same |
| Win+Z | none | snap layouts flyout [system] | none | none | none |
| Snap into each zone of the flyout at 100%, 150% and 200% scaling, and on a second monitor with another scale; the overlay stays exactly over the button after each move | none | yes | none | none | none |
| Win+Arrow or Super+Arrow tiling | yes [system] | yes [system] | yes [compositor] | yes [compositor] | where supported |
| Shadow and corners | shadow, 1 px border, border color checked on the dark theme [`shadow: true`] | shadow, rounded corners [same] | compositor decides; screenshot recorded | same | same |
| Maximize icon matches the state after Win+Up, a drag to the top or a compositor action | yes [`onResized`, `isMaximized`] | yes | yes | yes | yes |
| Button side and order | right | right | `button-placement` from the settings portal; changes apply while the app runs [`SettingChanged`] | `ButtonsOnLeft` and `ButtonsOnRight` from `kwinrc`, read at start | portal value if present, otherwise right |
| Minimum window width 500 effective pixels or less; the narrow layout shows no clipped content | yes | yes | yes | yes | yes |
| Buttons usable with keyboard and screen reader, translated names | yes | yes; the overlay does not take keyboard focus | yes | yes | yes |

The hit-test logic (pointer position, button rectangles and window state to the system hit-test result) is a pure function in `wdt-window-chrome` with unit tests, and so are the parsers for `button-placement`, the `kwinrc` letters and the double-click values. The system-level checks run in tauri-driver tests where the runner allows it, and by hand at checkpoint H2. A cell that fails is reported as a conflict with D-31 and D-46, with the operating system build or the compositor version.

## Needs design

- The "Send to device" picker window that context menus and Send To open (WP-5.3): selection summary and the list of nearby devices.
- The "Keep this computer awake during transfers" and "Language" rows in desktop Settings.
- A narrow layout of the main window at the minimum width of 500 effective pixels or less (D-46), and the resize handles along the window edges on Linux.
