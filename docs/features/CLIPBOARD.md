# Feature: clipboard sync

Owner: `wdt-architect`. Decisions D-15 and D-67 (Linux monitoring after spike S5a). References: `android-legacy-phone/07-clipboard.png`, `android-modern-phone/03-clipboard-android-10-plus.png`, `desktop-windows/04-clipboard.png`, tablet Activity panel.

## Item kinds

| Kind | Source | Display |
|---|---|---|
| Link | text that is a single http or https URL | blue link, Open and Copy; desktop detail pane with optional preview |
| Text | any other text | text, Copy and Share |
| Code | text classified as code by the receiver (multiple lines with code-like structure, or a shell command) | monospace block, Copy and Share |
| Image | PNG or JPEG, at most 16 MiB | preview, Save and Copy |

Classification into link, text or code happens on the receiver and only affects display. Images travel as a transfer with `clipboardImage: true`.

## Sending

| Platform | How a copy is sent |
|---|---|
| Android 4.4-9 (API 19-28) | Automatic: the receiver service listens for clipboard changes while sync is on |
| Android 10+ (API 29+) | One tap, because Android only lets the focused app read the clipboard: "Send current clipboard" button, notification action, Quick Settings tile (modern flavor), "Send with WDT" in the text selection menu (API 23+) |
| Windows 11 | Automatic monitoring of clipboard changes |
| Linux X11 | Automatic: XFixes selection events (section "Desktop monitoring on Linux") |
| Linux Wayland, KDE Plasma and wlroots compositors | Automatic through a data-control protocol: `ext_data_control_manager_v1` when the compositor offers it, otherwise `zwlr_data_control_manager_v1` |
| Linux Wayland, GNOME | GNOME offers no data-control protocol (gnome-shell 48.7 measured), so nothing runs in the background. "Send clipboard" from the window, the tray menu or a global shortcut opens a small focused window that reads and sends. A GNOME Shell extension can add automatic sync later |

The notification action and the tile on Android 10+ open a transparent activity that reads the clipboard while focused, sends it, and closes.

## Desktop monitoring on Linux (D-67)

Spike S5a measured these backends on Debian 13 (`docs/research/spike-S5-os-integration.md`): X11 through Xephyr, KDE through `kwin_wayland` 6.3.6, GNOME through headless `gnome-shell` 48.7.

| Backend | When | How | Spike S5a |
|---|---|---|---|
| X11 | X11 session | XFixes selection events on `CLIPBOARD`, waiting blocked, never polling. Reads through `ConvertSelection`. Large items, images up to 16 MiB included, are read with the INCR protocol | Change by another client seen in 0.4 to 0.6 ms; an idle watcher used no CPU in 2 s; text, URI list and password hint read. INCR not built |
| Wayland data-control | Wayland session whose compositor offers a data-control global | Its own connection to the compositor, without a window and independent of the window's toolkit. Binds `ext_data_control_manager_v1` when offered, otherwise `zwlr_data_control_manager_v1` at any version; only the regular selection is used | KWin 6.3.6 offers `zwlr_data_control_manager_v1` version 2 and no `ext_data_control_manager_v1`; change seen in 1.3 ms without focus; text, URI list and password hint read. `ext` not built; it has the same events, and newer KWin lists it |
| Focused window only | Wayland session without a data-control global, which includes GNOME | No background monitoring. "Send clipboard" reads the clipboard in a focused WDT window, because Wayland hands selection data only to a window with keyboard focus. The Xwayland selection bridge is not used | gnome-shell 48.7: 37 globals, neither protocol. Mutter 51 is documented without `ext_data_control_manager_v1`. Whether X11 clients see Wayland copies through Xwayland: not measured (H2) |

- Only the clipboard selection is watched and read. The primary selection (the text under the mouse selection) is never read on X11 or Wayland.
- Targets read: text, as the first offered of `text/plain;charset=utf-8`, `UTF8_STRING` and `text/plain`, where a value that is not valid UTF-8 is ignored; `image/png` and `image/jpeg` for images; the password manager hint `x-kde-passwordManagerHint` (section "Sensitive content"); and `text/uri-list` only to recognise a copy of files. A copy whose content is only a list of `file://` URIs is not a clipboard item kind and is not sent in v2.0; files travel through Send. This is the proposed default of an open owner question.
- A cleared selection is reported, not dropped: no owner on X11, or a selection event without an offer on Wayland (for example the copying app quit). Clearing is never sent and clears no other device's clipboard in v2.0. It ends the loop prevention for the last item written from the network, so a later local copy of the same content is sent.
- Contract: `wdt-clipboard` produces the event stream `ClipboardChange` (copied, with the offered content and the password hint; or cleared) and the state `ClipboardMonitoringMode` (`automatic` or `focusedWindowOnly`). The clipboard sync service in `wdt-node` consumes both. The frontend receives the mode over IPC and shows the "Send clipboard" action in place of the automatic sync status when the mode is `focusedWindowOnly`. The backend is chosen once at start: X11 when the session has no Wayland display, otherwise data-control when a global is offered, otherwise focused window only.

## Receiving

- Write the item to the local clipboard (when sync is on) and add it to the history.
- Links follow the setting: open in the browser automatically, show a notification, or only copy. Android has "Open links automatically".
- Loop prevention: remember the hash of the last item written from the network, and ignore the local clipboard change it causes. On Linux a cleared selection ends it (section "Desktop monitoring on Linux").

## Sensitive content (never sent)

| Platform | Signal |
|---|---|
| Android 13+ | `ClipDescription.EXTRA_IS_SENSITIVE` |
| Windows 11 | Clipboard formats `ExcludeClipboardContentFromMonitorProcessing`, or `CanIncludeInClipboardHistory` / `CanUploadToCloudClipboard` set to 0 |
| Linux KDE and password managers such as KeePassXC | MIME type `x-kde-passwordManagerHint` with value `secret`. Read on X11 and through `zwlr_data_control_manager_v1` in spike S5a; GNOME not measured |

The setting "Never sync passwords and codes" is on by default.

## History

Local only. Default retention: 100 items or 7 days. Filters: All, Links, Text, Images. The desktop has a clear-all action (trash icon).

## Link previews (desktop, opt-in)

Fetched by Rust, never by the WebView. Only http and https, no cookies, 5-second timeout, at most 512 KiB, title, description and image only. Never for links from untrusted devices.

## Tests

Emulator on API 28 (automatic) and API 37 (one tap). Desktop unit tests per backend, and CI on X11 (Xvfb), on `kwin_wayland --virtual` for `zwlr_data_control_manager_v1`, on a compositor that offers `ext_data_control_manager_v1` (which one CI can run is a research task), and on a compositor without data-control for the focused-window mode. Each run starts its own private session, as the spike S5a harness does (FU-44). Tests cover a cleared selection, an item larger than one X11 transfer (INCR), and a copy marked secret. Manual at H3: copy on each device and check every other device, on the desktops the owner runs.
