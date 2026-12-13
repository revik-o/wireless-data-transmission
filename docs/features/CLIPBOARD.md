# Feature: clipboard sync

Owner: `wdt-architect`. Decision D-15. References: `android-legacy-phone/07-clipboard.png`, `android-modern-phone/03-clipboard-android-10-plus.png`, `desktop-windows/04-clipboard.png`, tablet Activity panel.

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
| Windows | Automatic monitoring of clipboard changes |
| Linux X11 | Automatic (selection change notifications) |
| Linux Wayland, KDE Plasma and wlroots compositors | Automatic through the data-control protocol |
| Linux Wayland, GNOME | GNOME does not offer data-control. "Send clipboard" from the window, the tray menu or a global shortcut opens a small focused window that reads and sends. A GNOME Shell extension can add automatic sync later |

The notification action and the tile on Android 10+ open a transparent activity that reads the clipboard while focused, sends it, and closes.

## Receiving

- Write the item to the local clipboard (when sync is on) and add it to the history.
- Links follow the setting: open in the browser automatically, show a notification, or only copy. Android has "Open links automatically".
- Loop prevention: remember the hash of the last item written from the network, and ignore the local clipboard change it causes.

## Sensitive content (never sent)

| Platform | Signal |
|---|---|
| Android 13+ | `ClipDescription.EXTRA_IS_SENSITIVE` |
| Windows | Clipboard formats `ExcludeClipboardContentFromMonitorProcessing`, or `CanIncludeInClipboardHistory` / `CanUploadToCloudClipboard` set to 0 |
| Linux KDE and password managers such as KeePassXC | MIME type `x-kde-passwordManagerHint` with value `secret` |

The setting "Never sync passwords and codes" is on by default.

## History

Local only. Default retention: 100 items or 7 days. Filters: All, Links, Text, Images. The desktop has a clear-all action (trash icon).

## Link previews (desktop, opt-in)

Fetched by Rust, never by the WebView. Only http and https, no cookies, 5-second timeout, at most 512 KiB, title, description and image only. Never for links from untrusted devices.

## Tests

Emulator on API 28 (automatic) and API 37 (one tap). Desktop unit tests per backend, and CI on X11 (Xvfb) and a Wayland compositor with data-control. Manual at H3: copy on each device and check every other device.
