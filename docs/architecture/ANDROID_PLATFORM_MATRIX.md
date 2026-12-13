# Android platform matrix (API 19 to 37)

Purpose: one place to check API-level rules before writing platform code. Items marked (verify) must be confirmed by `wdt-researcher` or a spike before relying on them. When you confirm or correct an item, edit it here and add the source.

Flavors: `legacy` runs on API 19-23 in practice, `modern` on API 24-37. The shared `platform` module must handle every level from 19 to 37, because a legacy APK can be installed on a newer phone.

## Networking and discovery

| Topic | Rule |
|---|---|
| Basic permissions | `INTERNET`, `ACCESS_NETWORK_STATE`, `ACCESS_WIFI_STATE`, `CHANGE_WIFI_MULTICAST_STATE`. All are install-time permissions. |
| Multicast | Hold `WifiManager.MulticastLock` while discovering, on every API level. Release it when discovery stops. |
| Local network access | Targeting API 37: LAN access is blocked until the runtime permission `ACCESS_LOCAL_NETWORK` (NEARBY_DEVICES group) is granted. Apps targeting 36 or lower keep implicit access. Do not request it while targeting below 37. Blocked UDP sends fail with `EPERM`. |
| Network changes | API 21+: `ConnectivityManager.NetworkCallback`. API 19-20: the `CONNECTIVITY_ACTION` broadcast. Restart discovery and resume transfers on change. |
| Binding sockets to Wi-Fi | API 21+: bind every TCP socket to the Wi-Fi or Ethernet `Network` with `Network.bindSocket(Socket)` before connecting, so LAN traffic stays on Wi-Fi when the system prefers mobile data (Wi-Fi without internet, captive portals). `bindSocket(DatagramSocket)` exists from API 22, `bindSocket(FileDescriptor)` from API 23. On API 21 pick the multicast interface with `MulticastSocket.setNetworkInterface`. API 19-20 have no per-socket binding. When the phone is the hotspot, its tethering interface has no `Network` object: use unbound sockets on that interface. |
| Keeping Wi-Fi awake | During an active transfer only: a partial `WakeLock` and a `WifiLock` (`WIFI_MODE_FULL_HIGH_PERF` up to API 28, `WIFI_MODE_FULL_LOW_LATENCY` from API 29). Release both when the transfer ends or pauses. KitKat may switch Wi-Fi off with the screen off without them. |
| Socket timeouts | `soTimeout` for silence, a watchdog for write stalls, `keepAlive = true` (CROSS_LANGUAGE_NETWORKING.md section 4). |
| Wi-Fi name (SSID) | Needs location permission from API 27, and more on newer versions. Do not request location for it. Show the SSID only when it is available without extra permissions, otherwise show "Wi-Fi". |
| Wi-Fi band (5 GHz) | `WifiInfo.getFrequency()` from API 21. Show the band when known. (verify which permissions it needs on 33+) |

## Background work

| Topic | Rule |
|---|---|
| Receiver service | Foreground service hosting the node (D-23). API 19-25: `startForeground`. API 26+: `startForegroundService`, then `startForeground` within 5 seconds. API 28+: `FOREGROUND_SERVICE` permission. API 29+: `foregroundServiceType="connectedDevice"`. API 34+: also `FOREGROUND_SERVICE_CONNECTED_DEVICE`, plus one prerequisite permission such as `CHANGE_WIFI_MULTICAST_STATE`. |
| Starting from background | API 31+: a foreground service cannot be started from the background except in exempted cases. Start it when the user opens the app, from a notification action, or on boot when "receive in background" is enabled (`RECEIVE_BOOT_COMPLETED`). (verify the boot exemption for connectedDevice on 34+) |
| Time limits | API 35+: `dataSync` and `mediaProcessing` services are limited to 6 hours per 24 hours. We use `connectedDevice` (D-23). (verify that connectedDevice has no limit on 36 and 37) |
| Doze | API 23+: network access can be suspended in Doze. Test long transfers with the screen off. If tests show drops, explain why in the UI and open the system battery settings. Do not use `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`, which Google Play restricts (D-29, verify the current rule). |
| Memory | API 37: per-app memory limits based on device RAM. Always stream files. Never load a whole file into memory. |

## Notifications

| Topic | Rule |
|---|---|
| Channels | API 26+: channels for receiver status (low), incoming requests (high), transfer progress (low), completed transfers (default), calls (high). |
| Permission | API 33+: runtime `POST_NOTIFICATIONS`. Ask in context, the first time the user turns on receiving. |
| Full-screen intents | API 34+: limited to calling and alarm apps. Incoming transfer requests use a heads-up notification with Accept and Decline actions. |
| PendingIntent | API 31+: `FLAG_IMMUTABLE` or `FLAG_MUTABLE` is required on every PendingIntent. |

## Storage (D-32)

| Topic | Rule |
|---|---|
| API 19-22 | Built-in file manager. `READ_EXTERNAL_STORAGE` and `WRITE_EXTERNAL_STORAGE` with `android:maxSdkVersion="29"` (install-time). Removable SD cards are read-only outside the app's own folders on KitKat. |
| API 23-28 | Built-in file manager. Same permissions, requested at runtime. |
| API 19+ | Storage Access Framework `ACTION_OPEN_DOCUMENT`. API 21+: `ACTION_OPEN_DOCUMENT_TREE` for folders. |
| API 29 | Scoped storage. Built-in file manager with the same runtime permissions and `requestLegacyExternalStorage="true"` in the manifest (verify that API 29 devices honor it when targetSdk is 37). Save through `MediaStore.Downloads` into `Download/WDT`. |
| API 30+ | No built-in file manager, no `MANAGE_EXTERNAL_STORAGE`, no storage or media permission. `FileSelectionCapabilities` reports the file manager as unavailable, and every entry to it opens the system pickers: `ACTION_OPEN_DOCUMENT` (multiple), `ACTION_OPEN_DOCUMENT_TREE`, the system photo picker. The folder picker cannot select the storage root, `Download`, or `Android/data`. A manifest test asserts that no storage permission applies above API 29. |
| API 33+ | `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO` and `READ_MEDIA_AUDIO` are not requested: media comes from the system photo picker, which needs no permission. |
| API 34+ | Partial media access (`READ_MEDIA_VISUAL_USER_SELECTED`) does not apply, because no media permission is requested. |
| User-facing text | Store listings, README, user guide, release notes and in-app help do not describe the API 30 difference (owner request, D-32). |
| Sending files | Read through `ContentResolver.openInputStream` for `content://` URIs from shares. Never assume a file path. Read grants from a share may end when the process dies: take a persistable permission where the URI allows it (Storage Access Framework documents), otherwise treat lost access after a restart as `entryUnavailable` and ask the user to share again (TRANSFER_RELIABILITY.md F-P2). |
| Durable writes | Flush received data with `FileDescriptor.sync()` or `FileChannel.force(true)` before the journal commit (PROTOCOL.md 7.1). Pre-allocate with `Os.posix_fallocate` from API 21, `RandomAccessFile.setLength` on API 19-20. |
| Free space | `StatFs.getAvailableBytes()` (API 18+) for the destination volume before accepting and while receiving. |
| Removable storage | Listen for `ACTION_MEDIA_EJECT`, `ACTION_MEDIA_UNMOUNTED` and `ACTION_MEDIA_MOUNTED`; pause with `storageUnavailable` and resume after validation. Removable cards are often FAT32, so files of 4 GiB and more fail with `fileTooLargeForDestination`. |
| Final names | MediaStore (API 29+): insert with `IS_PENDING` 1, write, then set `IS_PENDING` 0 only after verification. Storage Access Framework: write a temporary document, then `DocumentsContract.renameDocument`. Shared and removable storage use the `windowsCompatible` name mapping profile (PROTOCOL.md 7.9). |
| Opening received files | Through a `FileProvider` with the narrowest possible paths. |

## Sharing and system entry points

| Topic | Rule |
|---|---|
| Share target | `ACTION_SEND` and `ACTION_SEND_MULTIPLE` on all API levels. |
| Direct Share | API 23-28: `ChooserTargetService`. API 29+: sharing shortcuts (`ShortcutManager` with share targets). One shortcut per trusted device, as in `app-refs/android-modern-phone/02-android-share-sheet.png`. |
| Text selection menu | API 23+: `ACTION_PROCESS_TEXT` gives a "Send with WDT" entry. |
| Quick Settings tile | API 24+ (modern flavor). API 34+: use `startActivityAndCollapse(PendingIntent)`. The Intent overload fails there. |
| App shortcuts | API 25+: long-press shortcuts for "Send clipboard" and the most used device. |
| Package visibility | API 30+: declare `<queries>` for the Quick Share intents before checking whether they resolve. |
| Exported components | API 31+: `android:exported` is required on every component with an intent filter. Export only what must be. |
| Intents | API 34+: use explicit intents for internal components. Validate every extra from other apps. |

## Clipboard (D-15)

| Topic | Rule |
|---|---|
| Reading | API 19-28: `OnPrimaryClipChangedListener` works in the background service. API 29+: only the focused app or the default keyboard can read. Use the one-tap flows. |
| Read toast | API 31+: the system shows a toast when an app reads the clipboard. Read only after a user action. |
| Writing | Allowed on every API level. API 33+ shows a system overlay after copying. |
| Sensitive flag | API 33+: `ClipDescription.EXTRA_IS_SENSITIVE`. Never send flagged items. Also respect the extra on older versions when password managers set it. |

## Telephony (D-14, `docs/features/CALLS.md`)

| Topic | Rule |
|---|---|
| Call state | API 19-30: `PhoneStateListener`. API 31+: `TelephonyCallback`. `READ_PHONE_STATE` is a runtime permission from API 23. |
| Incoming number | API 28+: also needs `READ_CALL_LOG`. Google Play restricts the call log group to default handlers and listed exceptions (D-29, verify). |
| Caller name | `READ_CONTACTS` and `PhoneLookup`. API 37 restricts some personal-data columns in the contacts Data view. (verify that PhoneLookup display name still works) |
| Answer | API 26+: `TelecomManager.acceptRingingCall()` with `ANSWER_PHONE_CALLS`. Deprecated since API 29. (verify it still works on 37) No public API below 26. |
| Decline or end | API 28+: `TelecomManager.endCall()` with `ANSWER_PHONE_CALLS`. Deprecated since API 29. (verify on 37) |
| Silence ringer | (verify) Find a method that works without being the default dialer, or drop the feature. |
| SMS reply | Runtime `SEND_SMS`. Optional, behind a setting that is off by default (Q-14), requested only when the user turns it on. Google Play restricts the SMS group to default handlers and listed exceptions (D-29, verify). |
| Emulator | Simulate calls with `adb emu gsm call <number>`, `adb emu gsm accept <number>` and `adb emu gsm cancel <number>`. |

## Keys and identity

| Topic | Rule |
|---|---|
| API 19-22 | Store the identity private key in app-private storage (`Context.MODE_PRIVATE`). AndroidKeyStore cannot wrap symmetric keys there. |
| API 23+ | Wrap the identity private key with an AES-GCM key held in AndroidKeyStore. |
| Backup | Exclude keys and the trust store from Auto Backup and device transfer (`dataExtractionRules`, `fullBackupContent`). |

## UI behavior

| Topic | Rule |
|---|---|
| Edge to edge | Enforced when targeting API 35+. Both UIs handle window insets. |
| Predictive back | Supported by both UIs. Compose uses `BackHandler`. Legacy uses `OnBackPressedDispatcher` from the pinned AndroidX version. |
| Large screens | Targeting API 36+: on screens 600dp and wider the system ignores orientation and resizability restrictions, and API 37 removes the opt-out. Layouts must adapt to any size. The modern UI uses window size classes. |
| Theme | Dark only in v2.0 (D-34) on every API level: a dark parent theme without day and night switching in the legacy flavor, the dark color scheme in the modern flavor, a dark launch window background, light system bar icons. No theme setting. |

## Localization (D-33)

| Topic | Rule |
|---|---|
| Resources | One Android library module `localization` with `values`, `values-ru`, `values-uk`, shared by both UI flavors and notifications. Qualifiers work on every level from API 19. |
| Plurals | `<plurals>` with `getQuantityString`. Russian and Ukrainian use the quantities one, few, many and other. |
| Language choice | The system language on every level. API 33+: per-app language in system settings through a generated `locales_config` (verify the build support). No in-app picker. |
| Formats | Dates, times and numbers through `java.text` and `android.text.format` with the current locale. No `java.time` in shared code. File sizes with translated units. |
| Fonts | Bundled Inter and JetBrains Mono must contain Cyrillic, including ґ, є, і, ї (verify). Roboto on API 19 covers Cyrillic. |
| Hard-coded text | Lint `HardcodedText` and `SetTextI18n` are errors in both UI modules. |

## Distribution channel constraints (D-29)

| Topic | Rule |
|---|---|
| Same APK everywhere | GitHub Releases, F-Droid and Google Play receive the same build per flavor. No Google Play services, Firebase or store SDKs. |
| Google Play bundles | Play needs app bundles; verify that both flavors can ship in one release and that Play still installs on API 19 to 23. Otherwise Play carries only the modern flavor. |
| Restricted permission groups | `SEND_SMS` and `READ_CALL_LOG` need a Play declaration or exception (verify). Both stay optional and off until the user enables the feature. |
| Runtime permissions | Every runtime permission is requested in context after an in-app explanation (Play prominent disclosure). |
| Foreground service | Declare the `connectedDevice` use in the Play Console (verify the requirement for targetSdk 34+). |
| Never declared | `MANAGE_EXTERNAL_STORAGE`, `QUERY_ALL_PACKAGES`, `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`, `USE_FULL_SCREEN_INTENT`. |
| KitKat store clients | Verify whether the F-Droid and Play clients still run on API 19; GitHub Releases is the guaranteed KitKat channel. |

## Build

| Topic | Rule |
|---|---|
| Multidex | The legacy flavor needs `androidx.multidex` on API 19-20 when it exceeds 64K methods. Keep the primary dex small. Debug builds included. |
| Desugaring | Avoid APIs that need core library desugaring in shared modules (`java.time`, `java.util.stream`). Use Kotlin stdlib alternatives. |
| Native code | None in our modules. If a dependency ships native libraries, they must be 16 KB page aligned for API 35+ devices. |
