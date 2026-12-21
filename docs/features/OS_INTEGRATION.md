# Feature: operating system integration

Owner: `wdt-architect`. Decision D-16, amended by D-67 (Linux, spike S5a) and D-69 (Windows, spike S5b). Goal: WDT appears wherever data is (files, folders, text, clipboard), so sending takes one or two clicks.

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

Windows 11 on x64 only (D-66). Windows 10 is not a target: nothing below is built or tested for it.

| Entry point | How | Phase |
|---|---|---|
| Context menu on files, folders and folder background | Per-user registry verbs under `HKCU\Software\Classes` (`*`, `Directory`, `Directory\Background`). On Windows 11 they appear under "Show more options". `MultiSelectModel` is `Player` on `*` and `Directory`, so the entry is offered for up to 100 selected items (15 with the default `Document`); above 100 Windows hides it, and the user guide names Send To, drag and drop and the send sheet. Commands: `"<exe>" send -- "%1"` on `*` and `Directory`; `"<exe>" send -- "%V\."` on the background, because `"%V"` at a drive root is `"C:\"`, whose backslash escapes the closing quote under the C runtime rules. H2: one process per item with `%1` and the spread of the launches for 15 and 100 items (merge window), `"%V\."` at a drive root, a normal folder and a name with a space, the `Icon` value (D-69) | 5 |
| Send To | Shortcut in the user's SendTo folder (`$SENDTO`, no all-users variant) that runs `wdt-desktop send --`; Explorer appends the selected paths. No Microsoft source says that every path arrives in one call: H2, and the merge window joins several calls. Length limit: 32,767 UTF-16 units for `CreateProcessW` against 2,000 on the static verb page, H2 with 400 files of 100-character names (D-69) | 5 |
| Single instance | Every launch forwards its locations and working folder to the running app, which joins them with the merge window and opens the send flow (section "Send requests from the system", D-62, D-67). tauri-plugin-single-instance 2.5.5 sends them by `WM_COPYDATA` to a hidden window and converts them with `to_string_lossy`, so an unpaired surrogate arrives as U+FFFD and the location is listed as "name could not be read" (D-69 point 6, WP-5.1). On a 10-second timeout or a missing window the second process only logs a warning and exits, so the request is lost (D-69 point 5, WP-3.2). Elevated first instance with a normal second one: H2 | 3 and 5 |
| Tray icon and menu | Visibility, Send clipboard, Open, Quit | 3 |
| Global shortcut | "Send clipboard" | 5 |
| Launch at sign-in | Autostart entry, starts minimized to tray | 3 |
| Window | Custom title bar with native move, resize, Aero Snap, the system menu and the Windows 11 snap layouts flyout through an overlay over the maximize button (D-31, D-46, D-65, section "Desktop window" below) | 3 |
| Keep awake during transfers | Power request with `PowerRequestSystemRequired` while data moves, setting on by default. On battery with Modern Standby, Windows still sleeps 5 minutes after the sleep timeout; a closed lid always sleeps; the transfer resumes after wake (D-36, D-47) | 3 |
| Notifications | Toasts, registered through the Start menu shortcut created by the installer | 3 |
| Firewall | The installer adds an inbound rule for the app on private networks. The app explains public-network blocking | 5 |
| Windows 11 top-level context menu and Share target | Need package identity: a sparse package plus an `IExplorerCommand` handler, and code signing | 5 (optional) |

## Linux

Linux is the primary desktop platform (D-66). The file manager entries follow D-67; spike S5a measured them on Wayland (a private `kwin_wayland --virtual` session on Debian 13) with a 44-item selection of hostile names (spaces, Cyrillic, Japanese, quotes, `$`, backtick, leading dash, `%20`, newline, one byte that is not valid UTF-8), see `docs/research/spike-S5-os-integration.md`. Under X11 the file managers take the same code path, but they were not run there. Every entry runs `wdt-desktop send -- <location>...` (section "Send requests from the system"). `%F` below becomes `%U` where WP-5.2 finds the 44-item run exact with URIs (D-67 point 5).

| Entry point | How |
|---|---|
| Nautilus (GNOME Files) | A script in `~/.local/share/nautilus/scripts/` (no extra packages needed). The script ignores its arguments, which are base names with `%` corrupted. It splits `NAUTILUS_SCRIPT_SELECTED_URIS` at newlines and runs `wdt-desktop send --` with one URI per argument, without `eval` or any other shell evaluation of the values. The script's file name is its menu label: it carries the label in the app's language and is renamed when the language changes. When the URI list exceeds 131072 bytes, Nautilus does not start the script ("Argument list too long"), so WDT never sees the request; the user guide names the limit and the alternatives (D-67 point 6). Spike S5a: one launch, 44 of 44 exact. A Python extension for a top-level item, which has no such limit, only when `nautilus-python` is installed (not run) |
| Dolphin (KDE) | Service menu `~/.local/share/kio/servicemenus/wdt-send.desktop`, marked executable (whether the bit is needed was not tested): `Type=Application`, which passes `desktop-file-validate` (KDE's documented `Type=Service` loads too but fails the validator), `MimeType=application/octet-stream;inode/directory;`, `X-KDE-Priority=TopLevel`, and one action with `Exec=wdt-desktop send -- %F`. Spike S5a: top-level entry, one launch, 43 of 44 exact; the name that is not valid UTF-8 arrives with U+FFFD and is reported as not sendable |
| Nemo (Cinnamon) | Action file `~/.local/share/nemo/actions/wdt-send.nemo_action` with `Selection=any`, `Extensions=any;`, `Quote=double` and `Exec=wdt-desktop send -- %F`. It is not a desktop entry, so `desktop-file-validate` does not apply. Spike S5a: top-level entry, one launch, 44 of 44 exact |
| Thunar (Xfce) | Send To entry `~/.local/share/Thunar/sendto/wdt-send.desktop` with `Type=Application`, no `MimeType` key (with one, the entry was not offered for a text file) and `Exec=wdt-desktop send -- %F`. A selection that mixes folders and files starts two launches, the folders and then the files, which the merge window joins. Never edit the user's `uca.xml`: a custom action there starts once, but it is the user's own file, which Thunar rewrites (D-67). Spike S5a: 44 of 44 exact in two launches |
| Caja (MATE) | A script in `~/.config/caja/scripts/`, built like the Nautilus script from `CAJA_SCRIPT_SELECTED_URIS`. From Caja's documentation only; not run |
| Open With | Desktop entry with MIME types for files and folders and `Exec=wdt-desktop send -- %F`. Never registered as the default handler |
| Single instance | The Tauri single-instance plugin owns the session bus name `com.revik.wdt.SingleInstance` (D-60). A later launch calls `ExecuteCallback` with its arguments and working folder and exits; the running app treats both as untrusted (D-62 point 5). The plugin converts the arguments to UTF-8 with replacement, so a path that is not valid UTF-8 arrives with U+FFFD, while a `file://` URI crosses unchanged (D-67 point 5) |
| Tray | StatusNotifierItem over D-Bus, through the `ksni` backend of the `tray-icon` crate; no AppIndicator library (D-44). GNOME needs the AppIndicator extension, which Ubuntu ships by default. Desktops with only the older XEmbed tray show none. Without a tray, every tray action stays in the window, and launch at sign-in starts with the window minimized (D-44) |
| Global shortcut | XDG Desktop Portal GlobalShortcuts where available, X11 key grab otherwise |
| Launch at sign-in | `~/.config/autostart/` entry |
| Window | Custom title bar with compositor move after 4 CSS px of pointer movement, resize handles drawn by the page, edge tiling, the window menu where the compositor offers it, and the desktop's button layout from the settings portal, `kwinrc` on KDE or GNOME's `button-layout` key (D-31, D-46, D-65) |
| Keep awake during transfers | XDG portal `Inhibit` while data moves (flag Suspend, or Suspend and Idle if WP-3.9 shows Suspend alone is not enough), with a logind `idle` lock when no portal answers. Never blocks a closed lid or an explicit suspend; setting on by default (D-36, D-47) |

## Rules for every integration

- Each integration can be turned on and off separately in Settings, under "System integration". Turning it off removes the files or registry entries.
- Uninstalling removes them: Windows through installer hooks, Linux packages through a documented "Remove integrations" action, because the files live in the user's home folder. The action deletes exactly the files WDT wrote and edits no file of the user's.
- Paths are always passed as separate arguments, never through a shell command string. The app validates every path it receives.
- Flatpak and Snap packaging are out of scope for v2.0, because their sandboxes block file manager integration and the Bluetooth telephony service (D-29, confirmed by the owner in Q-26).
- Labels of context menu entries, desktop entries and file manager actions are translated into Russian and Ukrainian (D-33): `Name[ru]` and `Name[uk]` in Linux files, the active language in Windows registry verbs and in the file names of Nautilus and Caja scripts, rewritten or renamed when the language changes. Wording of entries such as "Send with WDT" follows D-27.

## Send requests from the system (D-62, D-67, D-69)

Context menus, Send To, file manager actions and Open With all start the app with a send request. The rules are the same on Windows and Linux.

- Command: `wdt-desktop send -- <location>...`, one location per argument. A location is an absolute path or a `file://` URI. A relative path is resolved against the working folder of that launch. Every other URI scheme (`sftp`, `smb`, `trash`, `recent` and the rest) is refused as not local. Arguments without `send` select nothing. The parser reads the operating system's raw arguments on a first launch; the hand-over to a running instance carries strings (see "Single instance" above).
- `file:` URIs (D-69 point 4): the host must be empty or `localhost`; any other host, a drive letter in the host slot (`file://C:/x`) included, is refused as not local, and no URI is mapped to a UNC path. Percent-decoding happens once; a segment that decodes to NUL, `/` or, on Windows, `\` is refused as not found. On Windows `file:///C:/x` is `C:\x`.
- Windows paths: a UNC path or a mapped network drive that arrives as a path is accepted when it canonicalizes to a readable location, as a mounted network share is on Linux. A rooted path without a drive (`\x`) and a drive-relative path (`C:x`) are refused as not found.
- Merge window: the running instance collects the locations of every send request, its own first launch and each hand-over, into one pending selection. It opens the send flow when no request has arrived for 300 ms, and at the latest 2 seconds after the first request. A later request starts a new selection. This joins Thunar's two launches for a mixed selection and Windows launches that come one per file. How the send flow shows a second selection while one is open is a design question for WP-5.3 ("Needs design").
- Not sendable: a location that does not canonicalize to an existing, readable file or folder is listed in the send flow with its name and one reason: the name could not be read (it contains U+FFFD), not found, not readable, or not local. It is never dropped silently and never matched to a similar name. A file whose real name contains U+FFFD is sent normally. The reasons are stable error codes in the IPC contract.
- No send request starts a transfer, changes trust or settings: the send flow waits for the user (D-62 point 5).
- A lost hand-over (D-69 point 5, WP-3.2): the callback only records the request, so the plugin's 10-second timeout can only hit a blocked first instance. If the adopted plugin version reports a failed hand-over, the second process shows a native message and exits with a non-zero code. If it does not, this is a known limit of v2.0: a request sent while the first instance hangs, or while it is starting or quitting, opens nothing, and the user tries again.
- Owners: `src-tauri` parses the command (WP-3.2), receives the hand-over and runs the merge window (WP-5.2, reused by WP-5.1). The merge window is a pure function of the arrival times on the monotonic clock, unit tested without a process.

## Desktop window (D-31, D-46, D-65, D-66)

The custom title bar from `app-refs/desktop-windows/01-nearby.png` is used on Windows and Linux. It must behave like a system title bar. WP-0.S6 ran the checks below; the results and how they were measured are in `docs/research/spike-S6-window-chrome.md`. WP-3.1, WP-3.2 and WP-3.9 turn them into tests. Each cell starts with its state after the spike, then names the expected result and, in brackets, the mechanism under test.

- M: measured by WP-0.S6. GNOME: headless `gnome-shell` 48.7 on Wayland. KDE: `kwin_wayland` 6.3.6, virtual. X11: a GDK X11 client under KWin's rootless Xwayland, a proxy and not an X11 window manager.
- D: documented or set in the configuration, not run on that system.
- H2: open. It needs a real desktop and is checked by hand at checkpoint H2 on the owner's Windows 11 computer and the owner's Linux computer, Debian with KDE Plasma on Wayland (D-65 point 10 with the spike README's nine-step Windows script, D-66 point 4 and the point 3 status note). The spike note labels these cells H1. The KDE Wayland column is checked by hand; an H2 cell in the GNOME Wayland or X11 column stays open until a CI job or a checkpoint on such a desktop covers it. Windows 10 has no column, because it is not a target (D-66).
- none: the system has no such feature, so nothing is expected.

| Check | Windows 11 | GNOME Wayland | KDE Wayland | X11 desktop |
|---|---|---|---|---|
| Drag the title bar to the top edge: maximizes | H2: yes [`startDragging` after 4 CSS px, system move loop] | M: yes [`startDragging` after 4 CSS px, compositor move] | M: yes [same] | M: yes [same] |
| Drag to the left or right edge: tiles to half the screen | H2: yes [same] | M: yes [same] | M: yes [same] | M: yes under KWin; other window managers H2, where they tile |
| Drag down from maximized: restores | H2: yes [same] | M: yes [same] | M: yes [same] | M: yes [same] |
| Drag down from a half-screen tile: restores | H2: yes [same] | M: yes [same] | H2: yes; not proven by the spike, where the move was requested and the window stayed tiled | H2: yes; not proven by the spike, where the window stayed tiled and later pointer steps stalled |
| Move works on the first try, also right after the window opens | H2: yes | M: yes; tao's zero timestamp accepted, so the fallback of D-46 is not built (D-65 point 8) | M: yes [same] | M: yes |
| Resize from each edge and corner, matching resize cursor shown | H2: yes [Tauri border window] | M: yes, driven at the south-east corner and the west edge; the other handles share the code [handles drawn by the page, 6 px edges and 12 px corners, `startResizeDragging`] | M: yes [same] | M: yes [same] |
| Double-click the title bar | H2: maximize and restore | M: follows `action-double-click-titlebar` read through the settings portal; a change to `minimize` applied at once. Values: toggle maximize, minimize, window menu or nothing | M: maximize and restore | M: maximize and restore; D: GNOME on X11 follows the GNOME setting |
| Double-click on the title text selects no text | H2: yes [`user-select: none`] | H2: yes, not captured [`-webkit-user-select: none`, D-65 point 3] | M: yes, screenshots after a double click on the title text [same] | H2: yes, not captured [same] |
| Right-click the title bar | H2: system menu at the pointer [`GetSystemMenu`, `TrackPopupMenuEx`] | M: window menu opened (focus moved to it) [`gdk` `show_window_menu`]; its content H2; nothing if the compositor shows none | M: same | M: same under KWin; a real X11 window manager H2 |
| Alt+Space | H2: system menu [system; the page fallback stays only if the system shows none, D-65 point 7] | H2: desktop shortcut, if any | H2: same | H2: same |
| Hover the maximize button | H2: snap layouts flyout [overlay child window answering `HTMAXBUTTON`]; the HTML button shows hover from the overlay's enter and leave events | H2: hover style only, not captured | M: hover style only (screenshot) | H2: hover style only, not captured |
| Click the maximize button | H2: maximize and restore [overlay sends `SC_MAXIMIZE` or `SC_RESTORE`] | H2: maximize and restore, not driven by the spike | H2: same | H2: same |
| Win+Z | H2: snap layouts flyout [system] | none | none | none |
| Snap into each zone of the flyout at 100%, 150% and 200% scaling, and on a second monitor with another scale; the overlay stays exactly over the button after each move | H2: yes | none | none | none |
| Win+Arrow or Super+Arrow tiling | H2: yes [system] | M: Super+Up maximizes, Super+Left tiles, the icon follows; the keys that restore H2 [compositor] | M: Meta+PgUp maximizes, Meta+PgDown restores, Meta+Left tiles, the icon follows; Meta+Down from a half tile gave a quarter tile, not a restore [compositor] | H2: where supported; the key steps were not delivered in the proxy run |
| Shadow and corners | D: shadow, rounded corners [`shadow: true`]; H2: seen on screen | H2: compositor decides; screenshot recorded | M: no shadow and no rounded corners, even with `shadow: true`; WDT draws none of its own (D-65 point 5) | M: none, same probe under KWin's Xwayland |
| Maximize icon matches the state after Win+Up, a drag to the top or a compositor action | H2: yes [`onResized`, `isMaximized`] | M: yes | M: yes | M: yes |
| Button side and order | D: right | M: GNOME's `button-layout` read through the settings portal, live changes applied [`SettingChanged`]; H2: `button-placement`, which the installed portal does not serve | M: `ButtonsOnLeft` and `ButtonsOnRight` from `kwinrc`, read at start; H2: `button-placement`, as for GNOME | M: `kwinrc` under KWin; other window managers H2: portal value if present, otherwise right |
| Minimum window width 500 effective pixels or less; the narrow layout shows no clipped content | D: `minWidth` 500 in the configuration, checked by a configuration test; the narrow layout is WP-3.1 | D: same | D: same | D: same |
| Buttons usable with keyboard and screen reader, translated names | H2: yes (Narrator); the overlay does not take keyboard focus | M: every button has an `aria-label` (configuration test); keyboard focus, screen reader and translated names H2 | M: `aria-label`; Tab reaches the buttons with a visible focus ring (screenshot); screen reader and translated names H2 | M: `aria-label`; the rest H2 |

Button layout rules (D-65 point 6): the first source that names a button wins, in this order: the portal's `button-placement`, `kwinrc` in a KDE Plasma session, GNOME's `button-layout` key in a GNOME session, then minimize, maximize and close on the right. A layout that leaves a button out is completed to all three on the side where it names close, so GNOME's default `appmenu:close` shows the reference layout. The owner confirmed this (Q-45): all three buttons are always drawn.

Design system button (D-74, non-release builds only): it sits directly on the inner side of the window button group, the side facing the title, so it is next to minimize in the reference layout and right of the group when the buttons are on the left. It never sits between two window buttons or at the outer edge, it is a button for the drag rules of D-65 point 2, and it opens the component catalog as a route of the main window. Release builds contain neither the button nor the catalog route; a frontend test checks the production build (D-74 point 5).

The pure parts of `wdt-window-chrome` have unit tests without a window: the parsers for `button-placement`, the GNOME `button-layout` string and the `kwinrc` letters, the source order and the completion, the double-click values, the Windows build number check, the system menu item states, and the conversion of the reported maximize button rectangle with the window's DPI. The general hit-test function of D-31 is not built, because the overlay covers exactly the maximize button (D-65 point 7). The system-level checks run in tauri-driver tests where the runner allows it, and every H2 cell is checked by hand on a real desktop at checkpoint H2. A cell that fails is reported as a conflict with D-31, D-46 and D-65, with the operating system build or the compositor version.

## Needs design

- The "Send to device" picker window that context menus and Send To open (WP-5.3): selection summary and the list of nearby devices, the locations that cannot be sent with their reasons (D-67 point 4), and what happens when a new selection arrives while the picker is open.
- The "Keep this computer awake during transfers" and "Language" rows in desktop Settings.
- A narrow layout of the main window at the minimum width of 500 effective pixels or less (D-46), and the resize handles along the window edges on Linux.
- Title bar details from the WP-0.S6 design review (`docs/plan/reviews/WP-0.S6.md`, design reviewer round 1; DESIGN_INVENTORY.md G9): the placement of the logo, search, visibility pill and actions when the window buttons sit on the left; caption button states and their tokens (hover, pressed, close hover, inactive window); the restore glyph; a focus ring token for the title bar; the title bar at the minimum width; and whether the Linux window, which has no system shadow (D-65 point 5), gets a 1 px edge line.
- The Design system button of non-release builds (D-74): its icon and its states next to the window buttons on either side.
