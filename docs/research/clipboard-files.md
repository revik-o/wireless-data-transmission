# Clipboard files research (FU-50, D-68, D-71)

Checked 2026-12-22. Question source: the research items in `docs/features/CLIPBOARD.md` (Copied files). Android facts are read from AOSP source; nothing here was run on a device, so each row is marked Source (read) or Unverified.

## Android

| Question | Answer | Basis |
|---|---|---|
| Can WDT read `content:` URIs another app put on the clipboard? | Yes. When a package calls `getPrimaryClip`, the clipboard service grants it read access to every `content:` URI in the clip (`addActiveOwnerLocked`, then `grantItemPermission`, flag `FLAG_GRANT_READ_URI_PERMISSION`). The same design is in android-4.4_r1 (API 19), so API 19 to 37 share it. | Source (read), S1, S2 |
| For how long? | Until the primary clip changes or is cleared: `setPrimaryClipInternalNoClassifyLocked` calls `revokeUris` and clears the active owners. The grant belongs to the system's permission owner, not to WDT's activity, so it survives the one-tap activity closing and WDT's process dying, as long as the clip is unchanged. Android 13 and later also clear the clip on their own after a while (the Android developer page on clipboard handling says the clear is automatic from API 33; the delay is not stated there). | Source (read), S1, S3 |
| Limits of the grant | Exact URI only. The service passes no `FLAG_GRANT_PREFIX_URI_PERMISSION`, so a directory URI does not give access to its children. Folders therefore cannot be walked through a clipboard grant; this matches the CLIPBOARD.md rule that folders go through Save. The granting app's data may vanish (temporary file removed) while the grant stays. | Source (read), S1 |
| Who may read at all? | API 19 to 28: any app, in the background, subject to the `OP_READ_CLIPBOARD` app op. API 29 and later: only the focused app or the default input method; others get null. API 31 and later: a toast when an app reads another app's clip. | S3 (Android developer page), S2 |
| Can pasting apps read WDT's `FileProvider` URIs? | Yes, if WDT's `setPrimaryClip` succeeds. The service first checks that WDT may grant each URI (`checkDataOwner`, `checkGrantUriPermission` with read flag), which needs `android:grantUriPermissions="true"` (or path permissions) on the provider; otherwise `setPrimaryClip` throws `SecurityException`. Every app that later calls `getPrimaryClip` gets the read grant without any flag set by WDT. The grant is read-only. | Source (read), S1, S2 |
| Which common apps write or paste file URIs? | Verified: the AOSP Files app (DocumentsUI, which Google's Files app is built on) writes document URIs with `ClipboardManager` for copy and cut and pastes them (`DocumentClipper`). Unverified, needs a device test: Samsung My Files, Solid Explorer, Total Commander, Gmail, Telegram, WhatsApp. Many chat apps take images from the clipboard through the keyboard's content insertion path, which is a different mechanism. | S4 (read); rest unverified |

Consequences for D-68 and D-71: the "request arrives minutes later" case works on API 19 to 37 as long as the user has not copied something else and WDT read the clip while allowed to (focused on API 29 and later). WDT should read and store the URI list at copy time, then open the streams when the request is answered, and treat `SecurityException` and `FileNotFoundException` as "no longer available". Nothing contradicts D-68 or D-71. CLIPBOARD.md says "background listener" for API 19 to 28 and "one-tap" for 29 and later, which agrees with S3.

## Desktop

| Question | Answer | Basis |
|---|---|---|
| Can a web page write a file-list clipboard format? | No, by the specification. `ClipboardItem` and `clipboard.write()` accept `text/plain`, `text/html` and `image/png`; other types reject with `NotAllowedError` unless they are optional types the browser chooses to support. `text/uri-list` is optional ("MAY"), and a `web ` custom format is private to web pages, so no file manager reads it. A `File` cannot be put on the clipboard as a file list. Per-browser behavior of Firefox and Chromium was not run: Unverified. Conclusion: the Angular frontend must never be the writer; WDT's Rust clipboard crate writes the formats. | S5, S6 |
| Linux: format each file manager reads on paste | See next table. | source read, tags noted below |
| Windows Explorer | `CF_HDROP` (a `DROPFILES` structure with double-null-terminated paths) for existing files. `Preferred DropEffect` (`CFSTR_PREFERREDDROPEFFECT`, a DWORD) tells copy, move or link; without it the Shell picks a default by context. `CFSTR_FILEDESCRIPTOR` with `CFSTR_FILECONTENTS` carries virtual files. This matches the CLIPBOARD.md row. | S7 |
| Can an unfocused program write the clipboard on GNOME Wayland? | No. Mutter ignores, and since a later change cancels, `wl_data_device.set_selection` from a client without a valid serial or without keyboard focus; GNOME offers neither `zwlr_data_control` nor `ext_data_control` (wayland.app table: Mutter 51 no). The write must happen from a focused WDT window on a user input event, as CLIPBOARD.md already states. I did not confirm which Mutter version contains the serial check: Unverified. | S8, S9 |

### Paste formats per Linux file manager (source read 2026-12-22)

| File manager | Reads on paste | Cut signal | Consequence for the writer |
|---|---|---|---|
| Nautilus (GNOME main) | The `x-special/gnome-copied-files` deserializer (`NAUTILUS_TYPE_CLIPBOARD`) first; otherwise `GDK_TYPE_FILE_LIST`, which GTK 4 maps to `text/uri-list` | first line `cut` in the gnome format | Offer both formats |
| Nemo (Cinnamon) | `x-special/gnome-copied-files` only (GTK 3 `gtk_clipboard_request_contents` with that atom) | first line `cut` | The gnome format is required |
| Thunar (Xfce) | `x-special/gnome-copied-files` (requested on paste); also offers `text/uri-list` and `UTF8_STRING` when it copies | first line `cut` | The gnome format is required |
| Caja (MATE) | `x-special/mate-copied-files` (the atom in `fm-directory-view.c`, `fm-tree-view.c`, `caja-clipboard-monitor.c`); no `gnome-copied-files` string in the tree | first line `cut` | Offer `x-special/mate-copied-files` too, same payload. CLIPBOARD.md names only the gnome format: a gap |
| Dolphin (KDE) | `text/uri-list` and `application/x-kde4-urilist` through `KUrlMimeData::urlsFromMimeData` (KIO `paste.cpp`) | `application/x-kde-cutselection` | `text/uri-list` suffices; no gnome format string in Dolphin, KIO or KCoreAddons |

Recommendation for the Linux writer (D-68 point 4): offer `text/uri-list`, `x-special/gnome-copied-files` and `x-special/mate-copied-files` (payload `copy` then one URI per line), `application/x-kde-cutselection` is not needed because WDT writes copies only. This adds one format to the CLIPBOARD.md "Written after Copy" cells and needs a status note on D-68 (formats per platform). Nautilus was read at the current default branch, the others likewise; which release of each distribution ships is not checked.

## Sources

- S1. AOSP ClipboardService, main: https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/clipboard/ClipboardService.java , checked 2026-12-22
- S2. AOSP ClipboardService at android-4.4_r1 (`services/java/com/android/server/ClipboardService.java`), same host with `refs/tags/android-4.4_r1`, checked 2026-12-22
- S3. Android developer page, secure clipboard handling: https://developer.android.com/privacy-and-security/risks/secure-clipboard-handling , checked 2026-12-22
- S4. AOSP DocumentsUI `DocumentClipper`: https://android.googlesource.com/platform/packages/apps/DocumentsUI/+/refs/heads/main/src/com/android/documentsui/clipping/DocumentClipper.java , checked 2026-12-22
- S5. W3C Clipboard API and events: https://www.w3.org/TR/clipboard-apis/ , checked 2026-12-22
- S6. MDN ClipboardItem: https://developer.mozilla.org/en-US/docs/Web/API/ClipboardItem , checked 2026-12-22
- S7. Microsoft Learn, Shell clipboard formats (page updated 2026-05-13): https://learn.microsoft.com/en-us/windows/win32/shell/clipboard , checked 2026-12-22
- S8. Mutter commits on `set_selection` from unfocused clients (2019 to 2021): https://mail.gnome.org/archives/commits-list/2021-March/msg05897.html , checked 2026-12-22
- S9. Data-control compositor table: https://wayland.app/protocols/ext-data-control-v1 , checked 2026-12-22
- S10. File manager source, shallow clones at the default branch on 2026-12-22: https://gitlab.gnome.org/GNOME/nautilus (`src/nautilus-clipboard.c`, `src/nautilus-files-view.c`), https://github.com/linuxmint/nemo (`src/nemo-view.c`), https://gitlab.xfce.org/xfce/thunar (`thunar/thunar-clipboard-manager.c`), https://github.com/mate-desktop/caja (`src/file-manager/fm-directory-view.c`), https://invent.kde.org/frameworks/kio (`src/widgets/paste.cpp`), https://invent.kde.org/frameworks/kcoreaddons (`src/lib/io/kurlmimedata.cpp`), https://invent.kde.org/system/dolphin
