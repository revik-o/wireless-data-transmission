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
| Window | Custom title bar with native move, resize, Aero Snap, the system menu and the Windows 11 snap layouts flyout (D-31, section "Desktop window" below) | 3 |
| Keep awake during transfers | Power request with `PowerRequestSystemRequired` while data moves, setting on by default (D-36) | 3 |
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
| Tray | StatusNotifierItem. GNOME needs the AppIndicator extension, which Ubuntu ships by default |
| Global shortcut | XDG Desktop Portal GlobalShortcuts where available, X11 key grab otherwise |
| Launch at sign-in | `~/.config/autostart/` entry |
| Window | Custom title bar with compositor move and resize, edge tiling, the window menu where offered, and the desktop's button layout (D-31) |
| Keep awake during transfers | An idle-sleep inhibitor while data moves that never blocks a closed lid or an explicit suspend, setting on by default (D-36, mechanism to verify) |

## Rules for every integration

- Each integration can be turned on and off separately in Settings, under "System integration". Turning it off removes the files or registry entries.
- Uninstalling removes them: Windows through installer hooks, Linux packages through a documented "Remove integrations" action, because the files live in the user's home folder.
- Paths are always passed as separate arguments, never through a shell command string. The app validates every path it receives.
- Flatpak and Snap packaging are out of scope for v2.0, because their sandboxes block file manager integration and the Bluetooth telephony service. The owner wants every reasonable channel (D-29) and is asked to confirm this exclusion.
- Labels of context menu entries, desktop entries and file manager actions are translated into Russian and Ukrainian (D-33): `Name[ru]` and `Name[uk]` in Linux files, the active language in Windows registry verbs, rewritten when the language changes. Wording of entries such as "Send with WDT" follows D-27.

## Desktop window (D-31)

The custom title bar from `app-refs/desktop-windows/01-nearby.png` is used on Windows and Linux. It must behave like a system title bar. Acceptance, proven first by the window chrome spike and then by tests in WP-3.1, WP-3.2 and WP-3.9:

| Check | Windows 10 | Windows 11 | GNOME Wayland | KDE Wayland | X11 desktop |
|---|---|---|---|---|---|
| Drag the title bar to the top edge: maximizes | yes | yes | yes | yes | yes |
| Drag to the left or right edge: tiles to half the screen | yes | yes | yes | yes | where the window manager tiles |
| Resize from each edge and corner, system cursor shown | yes | yes | yes | yes | yes |
| Double-click the title bar: maximize and restore | yes | yes | follows the desktop setting (verify) | follows the desktop setting (verify) | yes |
| Right-click the title bar: system window menu | yes, also Alt+Space | yes, also Alt+Space | if offered (verify) | if offered (verify) | if offered (verify) |
| Hover the maximize button: snap layouts flyout; Win+Z | none | yes | none | none | none |
| Win+Arrow or Super+Arrow tiling | yes | yes | yes | yes | where supported |
| Maximize icon matches the state after a system-driven change | yes | yes | yes | yes | yes |
| Button side and order | right | right | desktop `button-layout` (verify) | desktop setting (verify) | right |
| Buttons usable with keyboard and screen reader, translated names | yes | yes | yes | yes | yes |

The hit-test logic (pointer position, button rectangles and window state to the system hit-test result) is a pure function in `wdt-window-chrome` with unit tests. The system-level checks run in tauri-driver tests where the runner allows it, and by hand at checkpoint H2.

## Needs design

- The "Send to device" picker window that context menus and Send To open (WP-5.3): selection summary and the list of nearby devices.
- The "Keep this computer awake during transfers" and "Language" rows in desktop Settings.
