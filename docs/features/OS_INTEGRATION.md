# Feature: operating system integration

Owner: `wdt-architect`. Decision D-16. Goal: WDT appears wherever data is (files, folders, text, clipboard), so sending takes one or two clicks.

## Android

| Entry point | API | Behavior |
|---|---|---|
| Share sheet target | 19+ | "WDT" in the system share sheet for any file, image, video or text. Opens Share To (legacy 04) |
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

## Rules for every integration

- Each integration can be turned on and off separately in Settings, under "System integration". Turning it off removes the files or registry entries.
- Uninstalling removes them: Windows through installer hooks, Linux packages through a documented "Remove integrations" action, because the files live in the user's home folder.
- Paths are always passed as separate arguments, never through a shell command string. The app validates every path it receives.
- Flatpak packaging is out of scope for v2.0, because the sandbox blocks file manager integration and the Bluetooth telephony service.

## Needs design

The "Send to device" picker window that context menus and Send To open (WP-5.3): selection summary and the list of nearby devices.
