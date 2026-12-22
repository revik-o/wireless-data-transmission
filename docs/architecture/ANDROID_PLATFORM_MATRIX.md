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
| Doze | API 23+: network access can be suspended in Doze. Test long transfers with the screen off. If tests show drops, explain why in the UI and open the system battery settings. Never declare `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` or launch `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`: Google Play forbids the exemption for this use case (D-45). Opening `ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS` needs no permission. |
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
| Photos and videos | The `PickVisualMedia` contracts of `androidx.activity` in both flavors. The system photo picker exists on API 33+ and on API 30-32 with the module update; elsewhere the contract falls back to `ACTION_OPEN_DOCUMENT` with image and video types. No Google Play services module entry for the backported picker (D-45). Returned URIs are read-only. |
| API 29 | Scoped storage. Built-in file manager with the same runtime permissions and `requestLegacyExternalStorage="true"` in the manifest. Android 10 sets the legacy flag from the explicit attribute whatever the targetSdk (R-3, AOSP source); an instrumented test on API 29 with targetSdk 37 asserts `Environment.isExternalStorageLegacy()` and lists a file in `Download` by path. If lint warns about the attribute, the suppression goes into the lint configuration with its reason in this table. Save through `MediaStore.Downloads` into `Download/WDT`. |
| API 30+ | No built-in file manager, no `MANAGE_EXTERNAL_STORAGE`, no storage or media permission. `FileSelectionCapabilities` reports the file manager as unavailable, and every entry to it opens the system pickers: `ACTION_OPEN_DOCUMENT` (multiple), `ACTION_OPEN_DOCUMENT_TREE`, the system photo picker. The folder picker cannot select the storage root, `Download`, or `Android/data`. A manifest test asserts that no storage permission applies above API 29. |
| API 33+ | `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO` and `READ_MEDIA_AUDIO` are not requested: media comes from the system photo picker, which needs no permission. |
| API 34+ | Partial media access (`READ_MEDIA_VISUAL_USER_SELECTED`) does not apply, because no media permission is requested. |
| User-facing text | Store listings, README, user guide, release notes and in-app help do not describe the API 30 difference (owner request, D-32). |
| Sending files | Read through `ContentResolver.openInputStream` for `content://` URIs from shares. Never assume a file path. Read grants from a share may end when the process dies: take a persistable permission where the URI allows it (Storage Access Framework documents), otherwise treat lost access after a restart as `entryUnavailable` and ask the user to share again (TRANSFER_RELIABILITY.md F-P2). |
| Write path, API 19 (legacy only) | `java.io.File`. Storage Access Framework tree operations (`ACTION_OPEN_DOCUMENT_TREE`, `DocumentsContract.createDocument`) start at API 21, and API 19 has no `android.system.Os`. Create each directory with `File.mkdir()`; before each create, check that the parent's `getCanonicalPath()` equals the expected path inside the save folder; reserve the final name with `File.createNewFile()` (fails when the name exists), then write with `FileOutputStream` (PROTOCOL.md 7.8, D-76 status note). |
| Write path, API 21-28 (both flavors) | `java.io.File` with the API 19 checks, plus `Os.lstat` on each existing component (reject `S_ISLNK`) and `Os.open` with `O_CREAT`, `O_EXCL`, `O_WRONLY` and `O_NOFOLLOW` for the final name. Or a Storage Access Framework tree: `DocumentsContract.createDocument`, then `ContentResolver.openFileDescriptor(uri, "w")`, writing through the returned `ParcelFileDescriptor`. The public `Os` API has no `openat`, `mkdirat` or `fstatat`, and `O_DIRECTORY` is not public and differs by architecture: never hard-code it. |
| Write path, API 29-37 (both flavors) | MediaStore: `insert` with `RELATIVE_PATH` (under a top-level folder that fits the media type, otherwise the insert is rejected), `DISPLAY_NAME` and `IS_PENDING` 1, write through `openFileDescriptor`, set `IS_PENDING` 0 after verification. Or a Storage Access Framework tree as on API 21-28. Apply the component rules of PROTOCOL.md 7.8 and 7.9 to every name before calling either provider. A provider may rename a document that collides on create, for example `name (1)` in `ExternalStorageProvider`: compare the returned display name with the mapped name (verify for other providers). `MediaColumns.DATA` is read-only for apps targeting API 30+; never write through it. |
| Links on shared storage | None can exist on API 19-37: the `sdcard` FUSE daemon (API 19), `sdcardfs` and the MediaProvider FUSE daemon (API 30-37) refuse to create them, and vfat and exFAT have none (AOSP source, `docs/research/protocol-decoding-and-storage.md` part b). Not measured on a device or on vendor kernels; rooted devices are outside the threat model. The canonical path check stays as defense in depth. App-private folders may hold links (`Os.symlink`, API 21), but only WDT writes there. |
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
| Call state | API 19-30: `PhoneStateListener`. API 31+: `TelephonyCallback` gives the state only, because `TelephonyCallback.CallStateListener.onCallStateChanged(int)` has no number. For the number the service also uses the deprecated `PhoneStateListener` (`deprecated="31"`) or the `ACTION_PHONE_STATE_CHANGED` broadcast; both still deliver on API 37 with targetSdk 37, and their removal in a later version is a WP-6.1 risk. `READ_PHONE_STATE` is a runtime permission from API 23. Without it, registration throws `SecurityException` on API 19 and 37; on API 26 the listener registers and delivers states with an empty number. Capability reporting handles both. Measured on API 19, 26 and 37 (WP-0.S4a, `spikes/S4/android/README.md`); other levels from the documentation. |
| Incoming number | API 19: the number arrives only with RINGING, in the listener and in the broadcast; later states carry an empty or null number, so the service keeps the number from the RINGING event (measured). API 26-27: `READ_PHONE_STATE` gives the number in every state (measured on 26). API 28+: also needs `READ_CALL_LOG`. On API 37 with `READ_CALL_LOG` the broadcast arrives twice per state change, once without and once with the number; the service de-duplicates by state (measured). Google Play restricts the call log group to default handlers; "cross-device synchronization or transfer of SMS or calls" is a listed exception that needs the Permissions Declaration Form and approval in review (D-45). If refused, the Play build omits it and shows "Unknown number" on API 28+. Play is deferred in v2.0 (D-45 point 10), so every v2.0 build has it. |
| Caller name | `READ_CONTACTS` and `PhoneLookup`. Display name and photo thumbnail work on API 19, 26 and 37; no API 37 restriction applies to either (measured). Without `READ_CONTACTS` the query throws `SecurityException`. |
| Answer | API 26+: `TelecomManager.acceptRingingCall()` with `ANSWER_PHONE_CALLS` (`since="26" deprecated="29"`). Still honoured on API 37: the call goes off hook (measured on 26 and 37). Without the permission `SecurityException`. No public API below 26 (`TelecomManager` is API 21), so unsupported on API 19-25 (measured on 19). |
| Decline or end | API 28+: `TelecomManager.endCall()` with `ANSWER_PHONE_CALLS` (`since="28" deprecated="29"`). On API 37 it ends a ringing and an active call, returns `true`, and the state goes idle (measured); API 28-36 from the documentation. No public API below 28, so unsupported on API 19-27 (measured on 19 and 26). |
| Silence ringer | Unsupported on every level for an app that is not the default dialer. API 19-22: no public API. API 23+: `TelecomManager.silenceRinger()` (not deprecated) throws `SecurityException`, because it needs `MODIFY_PHONE_STATE`, which only the default dialer or the system holds; the call keeps ringing (measured on 26 and 37). The phone answers `callCommandResult` with `outcome: unsupported`, and the computer never shows the action (CALLS.md). |
| SMS reply | Runtime `SEND_SMS`. Optional, behind a setting that is off by default (Q-14), requested only when the user turns it on. Google Play restricts the SMS group to default handlers; the same listed exception and declaration apply (D-45). If refused, the Play build omits it. Play is deferred in v2.0 (D-45 point 10), so every v2.0 build has it. |
| Incoming SMS (D-73, `docs/features/MESSAGES.md`) | `Telephony.Sms.Intents.SMS_RECEIVED_ACTION` with `RECEIVE_SMS`, delivered since API 19 also to apps that are not the default SMS app (they cannot abort it). Granted at install on API 19-22, run-time from API 23. The receiver foreground service registers the receiver in code while "Messages on this computer" is on for a computer, so the implicit broadcast limits of API 26+ do not apply. `getMessagesFromIntent` (API 19) gives the parts of one message. No `READ_SMS`, no MMS or RCS. All rows from the documentation; WP-6.5 measures API 19, 26 and 37. Research FU-55 (D-73 status note of 2026-12-22): from API 35 an APK installed from a file or by F-Droid gets `RECEIVE_SMS` and `SEND_SMS` only after "Allow restricted settings" (`READ_CALL_LOG` is not guarded); from API 37 messages with a one-time code are held back for 3 hours (accepted by the owner, Q-61); all parts of a message arrive in one broadcast; the SIM extra exists from API 26 and is not used. Google Play: the same SMS group exception as `SEND_SMS`; deferred in v2.0. |
| Emulator | Simulate calls with `adb emu gsm call <number>`, `adb emu gsm accept <number>` and `adb emu gsm cancel <number>`, and messages with `adb emu sms send <number> <text>`. |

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
| Language choice | The system language on every level. API 33+: per-app language in system settings through `generateLocaleConfig` in the `app` module with `unqualifiedResLocale=en-US`; the generated list must contain exactly `en-US`, `ru` and `uk` (D-48). On API 19-32 the generated `android:localeConfig` attribute has no effect. No in-app picker. |
| Formats | Dates, times and numbers through `java.text` and `android.text.format` with the current locale. No `java.time` in shared code. File sizes with translated units. |
| Fonts | Inter 4.1 and JetBrains Mono 2.304 contain every Russian and Ukrainian letter, including ґ, є, і, ї, and U+02BC (R-6). Roboto on API 19 covers Cyrillic. |
| Hard-coded text | Lint `HardcodedText` and `SetTextI18n` are errors in both UI modules. |

## Distribution channel constraints (D-29)

Google Play is deferred (D-45 point 10, owner answer Q-32). v2.0 ships through GitHub Releases and F-Droid. Rows marked "Play, deferred" describe a later Play release and need no work in v2.0; the other rows apply now.

| Topic | Rule |
|---|---|
| Same build everywhere | GitHub Releases and F-Droid receive the same build per flavor, and so will Google Play when it starts (the bundle there). No Google Play services, Firebase or store SDKs, and no Play services module entries in the manifest. |
| Google Play listing (Play, deferred) | The modern flavor only, as an app bundle (D-45, confirmed by the owner in Q-33). The internal testing track then checks whether one release can also carry the legacy flavor. |
| Restricted permission groups (Play, deferred) | `SEND_SMS`, `RECEIVE_SMS` (D-73) and `READ_CALL_LOG` need the Permissions Declaration Form under the listed exception for cross-device call and SMS sync, and approval (D-45). All three stay optional and off until the user enables the feature. A refusal adds the `distributionChannel` dimension, and the Play build omits only the refused permission and its feature. v2.0 adds no such dimension, and every build keeps every feature. |
| Runtime permissions | Every runtime permission is requested in context after an in-app explanation (Play prominent disclosure). |
| Foreground service | `connectedDevice` only. Manifest prerequisite `CHANGE_WIFI_MULTICAST_STATE` (no runtime prompt). Play, deferred: the Play Console declaration with description, user impact, use case and a video of pairing inside the app and sending a file (D-45). |
| Never declared | `MANAGE_EXTERNAL_STORAGE`, `QUERY_ALL_PACKAGES`, `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`, `USE_FULL_SCREEN_INTENT`. |
| KitKat store clients | The current F-Droid client needs API 24, and a later Play listing carries only the modern flavor, so API 19-23 users install from GitHub Releases (D-45). |
| Reproducible build | F-Droid publishes the owner-signed APK only when its own build from the tagged source matches byte for byte. CI builds the unsigned release APKs twice in different directories and compares them; no timestamps, no absolute paths, no dependency metadata block in APKs, `apksigner` for signing (D-45). |
| Target API | targetSdk 37 meets Play's rule (API 36 or higher from 2026-08-31). |

## Build

| Topic | Rule |
|---|---|
| SDK levels | compileSdk 37.1 for every module of both flavors (Compose UI 1.13.1 needs it), targetSdk 37 (D-52). |
| Multidex | Legacy multidex (`androidx.multidex` on API 19-20) is supported by AGP 9.5.3. A future AGP version may drop it; no release note says so yet, so that timing is unverified. Target: every legacy APK (release, debug, instrumented test) fits one dex. Until the exit, multidex stays, CI reports method references per legacy APK and fails if the legacy release APK has two dex files. Before adopting an AGP version that drops legacy multidex, legacy debug and test builds shrink with R8 and multidex is removed (D-55). |
| Legacy test runtime | `androidx.tracing:tracing` is held at 1.2.0 with `strictly`: 1.3.0 needs minSdk 21, and the test runner crashed on API 19 without the pin. Platform pin (D-38, allowed by D-03); exit when the legacy minSdk rises above 19. |
| Instrumented test names | camelCase sentence names, no backticks: DEX files below API 30 do not allow spaces in method names (D-54). JVM unit tests keep backtick names. |
| JVM modules and API 19 | `core/*` and `presentation` compile against the JDK 17 class library, and Android lint cannot check them (a JVM module has no minSdk). Animal Sniffer checks their main classes against the Android API 19 signature and fails `animalsnifferMain`, part of the static checks, on any reference that API 19 lacks (D-56). Shipped Kotlin JVM modules use `wdt.kotlin-jvm-module` (with the check). The unshipped `core/jvm-peer`, `core/interop-tests` and `core/simulation` use `wdt.kotlin-jvm-unshipped-module` (no check). Both build on `wdt.kotlin-jvm-base`. `wdt.module-boundaries` fails the build when a shipped module depends on an unshipped one in any configuration, tests included. |
| Desugaring | Avoid APIs that need core library desugaring in shared modules (`java.time`, `java.util.stream`). Use Kotlin stdlib alternatives. Enforced in Android modules by lint `NewApi` and in pure Kotlin modules by the API 19 signature check (D-56). |
| Native code | None in our modules. If a dependency ships native libraries, they must be 16 KB page aligned for API 35+ devices. |
