# Feature: choosing files to send on Android

Owner: `wdt-architect`. Decision D-32. References: `android-legacy-phone/01-nearby.png`, `02-send-to-device-sheet.png`, `03-built-in-file-manager.png`, `android-tablet/01-nearby-two-pane.png`, `02-files-three-pane.png`.

This is an internal engineering specification. At the owner's request, user-facing documentation (README, user guide, store listings, release notes, in-app help) does not describe the difference between Android versions described here. The app simply opens the system pickers where the built-in file manager is not offered.

## 1. Rule

| Android | API | Built-in file manager | Storage permissions |
|---|---|---|---|
| 4.4 to 5.1 | 19 to 22 | Yes | `READ_EXTERNAL_STORAGE`, `WRITE_EXTERNAL_STORAGE`, install-time |
| 6 to 9 | 23 to 28 | Yes | Same, runtime |
| 10 | 29 | Yes, with `requestLegacyExternalStorage="true"`. Android 10 honors the explicit attribute whatever the targetSdk (R-3, from the AOSP source); the API 29 instrumented test proves it on an emulator | Same, runtime |
| 11 to 17 | 30 to 37 | No | None. No `MANAGE_EXTERNAL_STORAGE`, no `READ_MEDIA_*` |

Both storage permissions carry `android:maxSdkVersion="29"`. The rule depends on the API level of the device, not on the flavor: the legacy APK installed on a new phone hides the file manager as well. `FileSelectionCapabilities` in `platform` is the only place that reads the API level for this rule; presentation and both UIs ask it.

## 2. Entry points

| Entry point | Reference | API 19 to 29 | API 30 and later |
|---|---|---|---|
| Send sheet, "Files" card | legacy 02 | System document picker (`ACTION_OPEN_DOCUMENT`, any type, multiple) | Same |
| Send sheet, "Folder" card | legacy 02 | API 21 to 29: folder picker (`ACTION_OPEN_DOCUMENT_TREE`). API 19 and 20 have no folder picker: built-in file manager in folder mode | Folder picker |
| Send sheet, "Photos & videos" card | legacy 02 | The `PickMultipleVisualMedia` contract of `androidx.activity`. Without a system photo picker (always on API 19 to 29, because no build declares the Play services backport, D-45) it opens the document picker (`ACTION_OPEN_DOCUMENT`) filtered to images and videos, with multiple selection | Same contract: the system photo picker on API 33 and later and on API 30 to 32 with the module update, otherwise the same document picker fallback |
| Send sheet footer "Browse with built-in file manager" | legacy 02 | Shown, opens the file manager | Hidden |
| Bottom navigation "Files" tab | legacy 01, modern (gap G2) | Shown | Hidden, three tabs remain (proposed default, waiting for the owner) |
| Tablet navigation rail "Files" and the three-pane Files screen | tablet 02 | Shown (modern flavor on API 24 to 29) | Hidden (proposed default, waiting for the owner) |
| Tablet drop zone "Choose files", "Choose folder" | tablet 01 | Document and folder pickers (file manager in folder mode on API 19 and 20) | Document and folder pickers |
| Share sheet from any app or file manager | system | Yes (OS_INTEGRATION.md) | Yes |
| "Save to" setting | legacy 09 | API 19 and 20: file manager in folder mode. API 21 to 29: folder picker | Folder picker |

On API 30 and later the folder picker cannot select the storage root, `Download` or `Android/data`. Users pick a subfolder or the files themselves.

## 3. Built-in file manager (API 19 to 29)

Scope as in WP-2.8: storage chips with free space (internal, SD card), breadcrumbs, select all, multi-select with folder sizes, list and grid view, search, the selection summary bar with Clear and Send. It reads the file system by path. On KitKat, removable SD cards are readable but not writable outside the app's own folders.

## 4. Reading what the user picked

- Document picker and folder picker results are `content://` URIs. They are streamed through `ContentResolver`, never copied whole into memory. The app takes a persistable permission (`takePersistableUriPermission`) where the result allows it, so a restarted sender can resume (TRANSFER_RELIABILITY.md F-P2). Otherwise a lost grant after a restart becomes `entryUnavailable` and the "share again" state.
- A folder from `ACTION_OPEN_DOCUMENT_TREE` is walked with paged `DocumentsContract` child queries, and the manifest streams while the walk continues (PROTOCOL.md section 7 step 3).
- Source identity for change detection (PROTOCOL.md 7.7) comes from the document's size and last-modified columns where the provider fills them; paths from the built-in file manager use the file's size and modification time.

## 5. Receiving

Unchanged by this decision: API 19 to 28 save to `Download/WDT` by path, API 29 and later through MediaStore Downloads into `Download/WDT`, or into a folder the user picked (persisted grant). Durable writes and publishing follow PROTOCOL.md 7.1 and 7.2 and ANDROID_PLATFORM_MATRIX.md.

## 6. Tests

- Merged manifest test for both flavors: both storage permissions carry `maxSdkVersion="29"`; `MANAGE_EXTERNAL_STORAGE`, `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO`, `READ_MEDIA_AUDIO`, `READ_MEDIA_VISUAL_USER_SELECTED` and `QUERY_ALL_PACKAGES` are absent, and so is any Google Play services module entry (`com.google.android.gms.metadata.ModuleDependencies`).
- Unit tests of `FileSelectionCapabilities` for API 19, 20, 21, 29, 30 and 37, and presentation tests with a fake for both answers.
- Instrumented tests: API 19 (file manager, folder mode for the Folder card, the Photos card opening the document picker), API 29 with the modern flavor and targetSdk 37 (`Environment.isExternalStorageLegacy()` is true and a file in `Download` is listed by path), API 37 with the modern APK and API 37 with the legacy APK (file manager hidden, pickers launched, checked with intent stubs).
- Screenshots of the send sheet with and without the footer, and of the navigation with and without the Files tab.
