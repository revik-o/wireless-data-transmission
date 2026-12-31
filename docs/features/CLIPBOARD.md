# Feature: clipboard sync

Owner: `wdt-architect`. Decisions D-15, D-67 (Linux monitoring after spike S5a), D-68 (copied files, owner answer Q-48) and D-71 (copied files move on request, owner answers Q-50 and Q-51). References: `android-legacy-phone/07-clipboard.png`, `android-modern-phone/03-clipboard-android-10-plus.png`, `desktop-windows/04-clipboard.png`, tablet Activity panel.

## Item kinds

| Kind | Source | Display |
|---|---|---|
| Link | text that is a single http or https URL | blue link, Open and Copy; desktop detail pane with optional preview |
| Text | any other text | text, Copy and Share |
| Code | text classified as code by the receiver (multiple lines with code-like structure, or a shell command) | monospace block, Copy and Share |
| Image | PNG or JPEG, at most 16 MiB | preview, Save and Copy |
| Files | a copy of files or folders in a file manager, announced to the other devices and sent on request (section "Copied files") | names, count, and total size when known; Copy, Save, and Share on Android, each fetching the files first |

Classification into link, text or code happens on the receiver and only affects display. Images travel as clipboard transfers with `clipboardContentKind` `image`. A copy of files travels as a `clipboardItem` of kind `files` that names the items, and its files follow as a clipboard transfer with `clipboardContentKind` `files` when a receiving device asks for them (PROTOCOL.md 7.11).

## Sending

| Platform | How a copy is sent |
|---|---|
| Android 4.4-9 (API 19-28) | Automatic: the receiver service listens for clipboard changes while sync is on |
| Android 10+ (API 29+) | One tap, because Android only lets the focused app read the clipboard: "Send current clipboard" button, notification action, Quick Settings tile (modern flavor), "Send with WDT" in the text selection menu (API 23+) |
| Windows 11 | Automatic monitoring of clipboard changes |
| Linux X11 | Automatic: XFixes selection events (section "Desktop monitoring on Linux") |
| Linux Wayland, KDE Plasma and wlroots compositors | Automatic through a data-control protocol: `ext_data_control_manager_v1` when the compositor offers it, otherwise `zwlr_data_control_manager_v1` |
| Linux Wayland, GNOME | GNOME offers no data-control protocol (gnome-shell 48.7 measured), so nothing runs in the background. "Send clipboard" from the window, the tray menu or a global shortcut opens a small focused window that reads and sends. A GNOME Shell extension can add automatic sync later |

The notification action and the tile on Android 10+ open a transparent activity that reads the clipboard while focused, sends it, and closes. Every row also announces copied files (section "Copied files").

Recipients: clipboard items go only to devices trusted by pairing, over their presence session (PROTOCOL.md 4.3 and 7.11). A device trusted with "Trust this device" on an incoming transfer is trusted for transfers only: it gets no clipboard items, cannot request copied files, and gets no presence status or phone alerts until the two devices pair (PAIRING.md 2.3, D-76 point 19). Removing a device from the trusted devices stops all of it at once.

A text or link item travels in one control message, so its limit is that message's limit (65,518 bytes of JSON, PROTOCOL.md 7.11 step 11 and section 8). A longer text is not sent: the local history shows it as not synced because it is too large, with "Send…", and no notification.

## Desktop monitoring on Linux (D-67)

Spike S5a measured these backends on Debian 13 (`docs/research/spike-S5-os-integration.md`): X11 through Xephyr, KDE through `kwin_wayland` 6.3.6, GNOME through headless `gnome-shell` 48.7.

| Backend | When | How | Spike S5a |
|---|---|---|---|
| X11 | X11 session | XFixes selection events on `CLIPBOARD`, waiting blocked, never polling. Reads through `ConvertSelection`. Large items, images up to 16 MiB included, are read with the INCR protocol | Change by another client seen in 0.4 to 0.6 ms; an idle watcher used no CPU in 2 s; text, URI list and password hint read. INCR not built |
| Wayland data-control | Wayland session whose compositor offers a data-control global | Its own connection to the compositor, without a window and independent of the window's toolkit. Binds `ext_data_control_manager_v1` when offered, otherwise `zwlr_data_control_manager_v1` at any version; only the regular selection is used | KWin 6.3.6 offers `zwlr_data_control_manager_v1` version 2 and no `ext_data_control_manager_v1`; change seen in 1.3 ms without focus; text, URI list and password hint read. `ext` not built; it has the same events, and newer KWin lists it |
| Focused window only | Wayland session without a data-control global, which includes GNOME | No background monitoring. "Send clipboard" reads the clipboard in a focused WDT window, because Wayland hands selection data only to a window with keyboard focus. The Xwayland selection bridge is not used | gnome-shell 48.7: 37 globals, neither protocol. Mutter 51 is documented without `ext_data_control_manager_v1`. Whether X11 clients see Wayland copies through Xwayland: not measured (H2) |

- Only the clipboard selection is watched and read. The primary selection (the text under the mouse selection) is never read on X11 or Wayland.
- Targets read: text, as the first offered of `text/plain;charset=utf-8`, `UTF8_STRING` and `text/plain`, where a value that is not valid UTF-8 is ignored; `image/png` and `image/jpeg` for images; the password manager hint `x-kde-passwordManagerHint` (section "Sensitive content"); and `text/uri-list`, `x-special/gnome-copied-files` or `x-special/mate-copied-files` for a copy of files (section "Copied files", D-68 and its status note of 2026-12-22). The earlier default, under which such a copy was not sent, is overridden by the owner's answer to Q-48.
- A cleared selection is reported, not dropped: no owner on X11, or a selection event without an offer on Wayland (for example the copying app quit). Clearing is never sent and clears no other device's clipboard in v2.0. It ends the loop prevention for the last item written from the network, so a later local copy of the same content is sent.
- Contract: `wdt-clipboard` produces the event stream `ClipboardChange` (copied, with the offered content, a copy of files as the ordered list of its locations, and the password hint; or cleared) and the state `ClipboardMonitoringMode` (`automatic` or `focusedWindowOnly`). The clipboard sync service in `wdt-node` consumes both, and writes received items through `ClipboardWriter` in `wdt-clipboard` (D-68). The frontend receives the mode over IPC and shows the "Send clipboard" action in place of the automatic sync status when the mode is `focusedWindowOnly`. The backend is chosen once at start: X11 when the session has no Wayland display, otherwise data-control when a global is offered, otherwise focused window only.

## Receiving

- Write the item to the local clipboard (when sync is on) and add it to the history. An image or files whose transfer ended without a session are only added to the history (PROTOCOL.md 7.11 step 7). A copy of files is only added to the history until the user picks an action (section "Copied files"). On Wayland without data-control (GNOME) a program without keyboard focus cannot set the selection (Mutter refuses it; research FU-50, D-68 status note), so the item goes to the history, and its notification's Copy action writes it from the focused window.
- Text from another device (item text, `sourceDeviceName`, names of copied files) is shown as plain text after the cleaning of PROTOCOL.md 10.1: item text as several lines, names as a single line. The clipboard and the history keep the text as received. Clipboard text never appears in logs or traces.
- Links follow the setting: open in the browser automatically, show a notification, or only copy. Android has "Open links automatically". An item counts as a link only when the receiver's own check finds exactly one `http` or `https` URL and nothing else; the sender's `link` kind is a hint for display (PROTOCOL.md 7.11 step 11).
- Loop prevention: remember the hash of the last item written from the network, and ignore the local clipboard change it causes. For files the hash covers the ordered list of locations as written. On Linux a cleared selection ends it (section "Desktop monitoring on Linux").

## Copied files (D-68, D-71)

A copy in a file manager puts references on the clipboard, not content. Clipboard sync announces the copy to the other devices. The files move only when a user on one of them asks for them, as a clipboard transfer on the transfer engine (PROTOCOL.md 7.11), and that device then puts its own copies on its clipboard.

- Recognised: a file list with at least one local file entry. Such a copy is never sent as text or as an image. A URI list without a `file:` entry, such as a copied browser link, follows the text rules. A cut is treated like a copy.
- Announced only when: clipboard sync and "Sync copied files" (Clipboard group, on by default) are on; no sensitive signal is present; every top-level entry is a location that can be sent (OS_INTEGRATION.md "Send requests from the system": local, existing, readable, name readable); and not every entry lies inside WDT's clipboard cache. The announcement goes to the devices that get a text item. It carries the number of top-level items and up to 20 of them, with name, kind and, for a file, size. The source does not walk folders at copy time.
- Not announced: when a location cannot be sent, the local history shows the copy as not synced, with that location's reason and "Send…", which opens the send flow with the locations. No notification.
- On the other devices: a history entry with the names, the count, the total size when every item is a listed file, and the source device. Actions: Copy, Save, and Share on Android. Nothing is written to the clipboard and nothing is transferred until the user picks an action. A device with "Sync copied files" off ignores announcements. While a device is Hidden, other devices cannot connect to it, so the actions explain that and do nothing.
- Request: an action on an entry whose files are not cached asks the source for them, and the entry shows progress with Cancel. The source checks that the requester is trusted and gets its clipboard items, that its own sync and "Sync copied files" are on, that the copy is still in its history, that every location can still be sent, and that the copy stays within 1 GiB and 10,000 entries (D-71 point 5, confirmed by the owner in Q-53). It asks its user nothing. It runs one folder walk per requester at a time, and a newer request from the same device replaces the running one; it serves at most 10 requests per minute per device and leaves further ones unanswered (PROTOCOL.md 7.11 step 2). A refused request shows one reason on the entry: no longer available, file sync off on that device, or too large, with the hint to use Send on that device. "No longer available" is also what the entry shows when the source refuses the session with `untrustedPeer`, because it no longer trusts this device (PROTOCOL.md 4.3). If the source does not start the transfer within 30 seconds, the request fails and can be repeated. A newer request to the same source replaces the older one.
- Finishing: the files arrive in `<application cache directory>/clipboard/<transferIdentifier>/`, private to the user, never in the save folder. Only when every entry is verified does the action run: Copy writes the top-level items to the clipboard as a copy, Save copies them into the save folder, and Share opens the Android share sheet. An entry whose files are cached runs its action at once.
- Cache cleanup: at most 256 MiB of cached files. The oldest entries lose their files first, never the newest, so one requested copy may exceed 256 MiB until the next one arrives. An entry whose files were removed requests them again on its next action, while the source still has the copy. At start, folders without a history entry are deleted. A paste after the files are gone fails in the pasting program as file not found.

| Platform | Read on copy | Written after Copy | State |
|---|---|---|---|
| Windows 11 | `CF_HDROP` paths, UNC included; virtual files without `CF_HDROP` (inside a zip folder) are not recognised | `CF_HDROP` with the cached paths, `Preferred DropEffect` copy | D; H3 by hand |
| Linux X11 | `text/uri-list` (RFC 2483 lines, `#` comments ignored), otherwise `x-special/gnome-copied-files` (first line `copy` or `cut`, then one URI per line), otherwise `x-special/mate-copied-files` (same payload); INCR for long lists | WDT owns `CLIPBOARD` through an unmapped window and offers `text/uri-list`, `x-special/gnome-copied-files` and `x-special/mate-copied-files` (`copy`, then the URIs) | D; CI on Xvfb |
| Linux Wayland, data-control | Same formats through the data-control offer | The same three formats through a data-control source, no focus needed | D; CI on `kwin_wayland`; H3 on KDE Plasma |
| Linux Wayland, GNOME | "Send clipboard" in the focused window | Written from the focused window when the transfer ends, otherwise by the notification's Copy action | D; no background write on GNOME, because Mutter refuses a selection from a client without keyboard focus (source read, FU-50) |
| Android 4.4-9 (API 19-28) | Background listener; `ClipData` items with `content:` or `file:` URIs | `ClipData` with one `content:` URI per top-level file from WDT's `FileProvider` (not exported, `grantUriPermissions`); folders only through Save, which keeps the structure | D; reading the clip grants WDT read access to exactly its `content:` URIs until the clip changes, also after WDT's process ends (source read, FU-50) |
| Android 10+ (API 29+) | One-tap flows read the URIs while focused | Same as above; the system shows its copy overlay (API 33+) | D; the same grant, taken while focused (source read, FU-50) |

Paste formats per Linux file manager (FU-50, source read): Nautilus reads `x-special/gnome-copied-files` or `text/uri-list`, Nemo and Thunar only the gnome format, Caja only `x-special/mate-copied-files`, Dolphin `text/uri-list`. Offering the three formats covers all five; `application/x-kde-cutselection` is not needed, because WDT writes copies only.

The research items of D-68 and D-71 are answered in `docs/research/clipboard-files.md` (D-68 status note of 2026-12-22), without a change to the rules above. Android: the grant covers the exact URIs only, never a folder's children; a pasting app gets read access to WDT's `FileProvider` URIs because the provider sets `grantUriPermissions`, on API 19 and 37 alike. The source reads and stores the URI list at copy time and opens the streams when a request arrives; `SecurityException` or `FileNotFoundException` then means "no longer available". Desktop: a web page cannot write a file list format, so only `wdt-clipboard` writes them, never the frontend. Still unverified: which Android apps besides the AOSP Files app write or paste file URIs (device test in WP-4.1).

Needs design: the "Sync copied files" settings row; a file entry in each state (announced, requested, in progress with Cancel, available, not synced with "Send…", unavailable with its reason); and whether the filters gain "Files".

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

Emulator on API 28 (automatic) and API 37 (one tap). Desktop unit tests per backend, and CI on X11 (Xvfb), on `kwin_wayland --virtual` for `zwlr_data_control_manager_v1`, on a headless labwc or Sway built on wlroots 0.19 or newer for `ext_data_control_manager_v1` (no `ubuntu-24.04` package is new enough, so a newer container such as `debian:forky` or a source build; a lane E job with WP-5.x, D-66 status note), and on a compositor without data-control for the focused-window mode. Each run starts its own private session, as the spike S5a harness does (FU-44). Tests cover a cleared selection, an item larger than one X11 transfer (INCR), and a copy marked secret. Copied files: recognition per format (a browser link in `text/uri-list` stays text), each reason for not announcing, a cut treated as a copy, the announcement with 1, 20 and 21 items, each check of the source with its refusal reason, the walk stopping at each limit, the request timeout, a newer request replacing an older one, a newer clipboard item not cancelling a requested transfer, an unsolicited `files` offer declined, the read order of the three Linux formats, the write of each format and its loop prevention, all or nothing, each action on a cached and an uncached entry, cache cleanup at 256 MiB and at start, and a request again after cleanup; interop in all four pairings (WP-4.4). Manual at H3, on the owner's Debian KDE Plasma Wayland desktop, Windows 11 and both phones: copy on each device and check every other device, and copy two files and a folder in the file manager, pick Copy on that entry on another computer, and paste them there. GNOME and X11 are covered by CI only (D-66 point 3 status note).
