# Feature: clipboard sync

Owner: `wdt-architect`. Decisions D-15, D-67 (Linux monitoring after spike S5a) and D-68 (copied files, owner answer Q-48). References: `android-legacy-phone/07-clipboard.png`, `android-modern-phone/03-clipboard-android-10-plus.png`, `desktop-windows/04-clipboard.png`, tablet Activity panel.

## Item kinds

| Kind | Source | Display |
|---|---|---|
| Link | text that is a single http or https URL | blue link, Open and Copy; desktop detail pane with optional preview |
| Text | any other text | text, Copy and Share |
| Code | text classified as code by the receiver (multiple lines with code-like structure, or a shell command) | monospace block, Copy and Share |
| Image | PNG or JPEG, at most 16 MiB | preview, Save and Copy |
| Files | a copy of files or folders in a file manager, at most 64 MiB and 1,000 entries (section "Copied files") | names, count and total size; Copy, Save, and Share on Android |

Classification into link, text or code happens on the receiver and only affects display. Images and files travel as clipboard transfers with `clipboardContentKind` `image` or `files` (PROTOCOL.md 7.11).

## Sending

| Platform | How a copy is sent |
|---|---|
| Android 4.4-9 (API 19-28) | Automatic: the receiver service listens for clipboard changes while sync is on |
| Android 10+ (API 29+) | One tap, because Android only lets the focused app read the clipboard: "Send current clipboard" button, notification action, Quick Settings tile (modern flavor), "Send with WDT" in the text selection menu (API 23+) |
| Windows 11 | Automatic monitoring of clipboard changes |
| Linux X11 | Automatic: XFixes selection events (section "Desktop monitoring on Linux") |
| Linux Wayland, KDE Plasma and wlroots compositors | Automatic through a data-control protocol: `ext_data_control_manager_v1` when the compositor offers it, otherwise `zwlr_data_control_manager_v1` |
| Linux Wayland, GNOME | GNOME offers no data-control protocol (gnome-shell 48.7 measured), so nothing runs in the background. "Send clipboard" from the window, the tray menu or a global shortcut opens a small focused window that reads and sends. A GNOME Shell extension can add automatic sync later |

The notification action and the tile on Android 10+ open a transparent activity that reads the clipboard while focused, sends it, and closes. Every row also sends copied files (section "Copied files").

## Desktop monitoring on Linux (D-67)

Spike S5a measured these backends on Debian 13 (`docs/research/spike-S5-os-integration.md`): X11 through Xephyr, KDE through `kwin_wayland` 6.3.6, GNOME through headless `gnome-shell` 48.7.

| Backend | When | How | Spike S5a |
|---|---|---|---|
| X11 | X11 session | XFixes selection events on `CLIPBOARD`, waiting blocked, never polling. Reads through `ConvertSelection`. Large items, images up to 16 MiB included, are read with the INCR protocol | Change by another client seen in 0.4 to 0.6 ms; an idle watcher used no CPU in 2 s; text, URI list and password hint read. INCR not built |
| Wayland data-control | Wayland session whose compositor offers a data-control global | Its own connection to the compositor, without a window and independent of the window's toolkit. Binds `ext_data_control_manager_v1` when offered, otherwise `zwlr_data_control_manager_v1` at any version; only the regular selection is used | KWin 6.3.6 offers `zwlr_data_control_manager_v1` version 2 and no `ext_data_control_manager_v1`; change seen in 1.3 ms without focus; text, URI list and password hint read. `ext` not built; it has the same events, and newer KWin lists it |
| Focused window only | Wayland session without a data-control global, which includes GNOME | No background monitoring. "Send clipboard" reads the clipboard in a focused WDT window, because Wayland hands selection data only to a window with keyboard focus. The Xwayland selection bridge is not used | gnome-shell 48.7: 37 globals, neither protocol. Mutter 51 is documented without `ext_data_control_manager_v1`. Whether X11 clients see Wayland copies through Xwayland: not measured (H2) |

- Only the clipboard selection is watched and read. The primary selection (the text under the mouse selection) is never read on X11 or Wayland.
- Targets read: text, as the first offered of `text/plain;charset=utf-8`, `UTF8_STRING` and `text/plain`, where a value that is not valid UTF-8 is ignored; `image/png` and `image/jpeg` for images; the password manager hint `x-kde-passwordManagerHint` (section "Sensitive content"); and `text/uri-list` or `x-special/gnome-copied-files` for a copy of files (section "Copied files", D-68). The earlier default, under which such a copy was not sent, is overridden by the owner's answer to Q-48.
- A cleared selection is reported, not dropped: no owner on X11, or a selection event without an offer on Wayland (for example the copying app quit). Clearing is never sent and clears no other device's clipboard in v2.0. It ends the loop prevention for the last item written from the network, so a later local copy of the same content is sent.
- Contract: `wdt-clipboard` produces the event stream `ClipboardChange` (copied, with the offered content, a copy of files as the ordered list of its locations, and the password hint; or cleared) and the state `ClipboardMonitoringMode` (`automatic` or `focusedWindowOnly`). The clipboard sync service in `wdt-node` consumes both, and writes received items through `ClipboardWriter` in `wdt-clipboard` (D-68). The frontend receives the mode over IPC and shows the "Send clipboard" action in place of the automatic sync status when the mode is `focusedWindowOnly`. The backend is chosen once at start: X11 when the session has no Wayland display, otherwise data-control when a global is offered, otherwise focused window only.

## Receiving

- Write the item to the local clipboard (when sync is on) and add it to the history. On Wayland without data-control (GNOME) a program without keyboard focus cannot set the selection (to be confirmed, research item of D-68), so the item goes to the history, and its notification's Copy action writes it from the focused window.
- Links follow the setting: open in the browser automatically, show a notification, or only copy. Android has "Open links automatically".
- Loop prevention: remember the hash of the last item written from the network, and ignore the local clipboard change it causes. For files the hash covers the ordered list of locations as written. On Linux a cleared selection ends it (section "Desktop monitoring on Linux").

## Copied files (D-68)

A copy in a file manager puts references on the clipboard, not content. Clipboard sync sends the files themselves through the transfer engine, as a clipboard transfer (PROTOCOL.md 7.11), and the receiver puts its own copies on its clipboard.

- Recognised: a file list with at least one local file entry. Such a copy is never sent as text or as an image. A URI list without a `file:` entry, such as a copied browser link, follows the text rules. A cut is treated like a copy.
- Synced only when: clipboard sync and "Sync copied files" (Clipboard group, on by default, needs design) are on; no sensitive signal is present; every entry is a location that can be sent (OS_INTEGRATION.md "Send requests from the system": local, existing, readable, name readable); not every entry lies inside WDT's clipboard cache; and the walk stays within 64 MiB of file data and 1,000 entries with every size known. The walk never follows links to folders and skips special files (PROTOCOL.md 7.7 item 4), and stops at the first limit passed.
- Not synced: the local history shows the copy as not synced, with one reason (too large, too many items, size unknown, or the reason of the first location that cannot be sent) and "Send…", which opens the send flow with those locations. No notification.
- Receivers: the devices that get a text item. Each gets one transfer, accepted without a prompt only if it trusts the sender and its own settings allow it. A newer clipboard item cancels an unfinished one to the same device.
- Receiving: into `<application cache directory>/clipboard/<transferIdentifier>/`, private to the user, never the save folder. Only when every entry is verified does WDT write the top-level items to its clipboard as a copy and add the history entry (Copy, Save, and Share on Android). Clipboard images use the same cache.
- Cache cleanup: at most 256 MiB of cached files; the oldest items lose their files first, never the newest, and their history entries show "Files no longer available". At start, folders without a history entry are deleted. A paste after that fails in the pasting program as file not found.

| Platform | Read on copy | Written on receipt | State |
|---|---|---|---|
| Windows 11 | `CF_HDROP` paths, UNC included; virtual files without `CF_HDROP` (inside a zip folder) are not recognised | `CF_HDROP` with the cached paths, `Preferred DropEffect` copy | D; H3 by hand |
| Linux X11 | `text/uri-list` (RFC 2483 lines, `#` comments ignored), otherwise `x-special/gnome-copied-files` (first line `copy` or `cut`, then one URI per line); INCR for long lists | WDT owns `CLIPBOARD` through an unmapped window and offers both formats | D; CI on Xvfb |
| Linux Wayland, data-control | Same formats through the data-control offer | Both formats through a data-control source, no focus needed | D; CI on `kwin_wayland`; H3 on KDE Plasma |
| Linux Wayland, GNOME | "Send clipboard" in the focused window | The history entry or the notification's Copy action writes from the focused window | Research: background write impossible on GNOME |
| Android 4.4-9 (API 19-28) | Background listener; `ClipData` items with `content:` or `file:` URIs | `ClipData` with one `content:` URI per top-level file from WDT's `FileProvider` (not exported, `grantUriPermissions`); folders only from the history, where Save keeps the structure | Research: background read of another app's URIs |
| Android 10+ (API 29+) | One-tap flows read the URIs while focused | Same as above; the system shows its copy overlay (API 33+) | Research: read access and its lifetime |

Research items for `wdt-researcher` (D-68): on Android, whether the clipboard grants read access to `content:` URIs in a clip that another app wrote (background service on API 19 to 28, focused activity on API 29+) and for how long, whether an app that pastes WDT's `FileProvider` URIs gets read access on API 19 and 37 without an explicit grant, and which common apps write or paste file URIs; on the desktop, whether Firefox and Chromium let a web page write a file list format to the system clipboard, which format each Linux file manager reads on paste (Dolphin, Nautilus, Nemo, Thunar, Caja), and whether a client without focus can set the selection on GNOME Wayland.

Needs design: the "Sync copied files" settings row, a file item in the history (received, and not synced with "Send…"), "Files no longer available", and whether the filters gain "Files".

## Sensitive content (never sent)

| Platform | Signal |
|---|---|
| Android 13+ | `ClipDescription.EXTRA_IS_SENSITIVE` |
| Windows 11 | Clipboard formats `ExcludeClipboardContentFromMonitorProcessing`, or `CanIncludeInClipboardHistory` / `CanUploadToCloudClipboard` set to 0 |
| Linux KDE and password managers such as KeePassXC | MIME type `x-kde-passwordManagerHint` with value `secret`. Read on X11 and through `zwlr_data_control_manager_v1` in spike S5a; GNOME not measured |

The setting "Never sync passwords and codes" is on by default. Every signal applies to every item kind, copied files included.

## History

Local only. Default retention: 100 items or 7 days. Filters: All, Links, Text, Images; file items appear under All (a "Files" filter needs design). The desktop has a clear-all action (trash icon). Removing an entry, by retention or by clear-all, deletes its cached files.

## Link previews (desktop, opt-in)

Fetched by Rust, never by the WebView. Only http and https, no cookies, 5-second timeout, at most 512 KiB, title, description and image only. Never for links from untrusted devices.

## Tests

Emulator on API 28 (automatic) and API 37 (one tap). Desktop unit tests per backend, and CI on X11 (Xvfb), on `kwin_wayland --virtual` for `zwlr_data_control_manager_v1`, on a compositor that offers `ext_data_control_manager_v1` (which one CI can run is a research task), and on a compositor without data-control for the focused-window mode. Each run starts its own private session, as the spike S5a harness does (FU-44). Tests cover a cleared selection, an item larger than one X11 transfer (INCR), and a copy marked secret. Copied files: recognition per format (a browser link in `text/uri-list` stays text), each reason for not syncing, the walk stopping at each limit, a cut treated as a copy, the write of each format and its loop prevention, the receiver's decision table (PROTOCOL.md 7.11), all or nothing, a newer item cancelling a running one, cache cleanup at 256 MiB and at start; interop in all four pairings (WP-4.4). Manual at H3, on the owner's Debian KDE Plasma Wayland desktop, Windows 11 and both phones: copy on each device and check every other device, and copy two files and a folder in the file manager and paste them on another computer. GNOME and X11 are covered by CI only (D-66 point 3 status note).
