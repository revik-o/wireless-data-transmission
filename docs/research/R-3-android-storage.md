# R-3: Android storage (API 29 legacy storage, photo picker on API 19)

Owner: `wdt-researcher`. Task FU-3. Checked 2026-12-13. Feeds D-32 and `docs/features/ANDROID_FILE_SELECTION.md`.

## Summary

| Question | Finding | Confidence |
|---|---|---|
| Does `requestLegacyExternalStorage="true"` still work on an API 29 device when the app's `targetSdk` is 37? | Yes, by the platform source. Android 10's package parser sets the legacy flag when the attribute is `true`, and the default depends on `targetSdk < 29` only when the attribute is absent. Nothing in Android 10 compares the target SDK with an upper limit. Android 11 ignores the flag for apps targeting 30 or higher, which is not relevant to API 29 devices. Not run on a device | High for the platform code; medium until an API 29 emulator or device test confirms it |
| Photo picker on API 19 | The system photo picker does not exist there. On API 19 to 29 a backported picker exists only on devices with Google Play services and an extra manifest entry. Without it, `androidx.activity` falls back to `ACTION_OPEN_DOCUMENT` (the document picker, available from API 19). WDT has no Play services dependency, so on API 19 the document picker is what users get | High |

## 1. `requestLegacyExternalStorage` on API 29 with targetSdk 37

### What the documentation says

- Android 11 storage page: "Apps that run on Android 11 but target Android 10 (API level 29) can still request the `requestLegacyExternalStorage` attribute ... After you update your app to target Android 11, the system ignores the `requestLegacyExternalStorage` flag." It also recommends: "it's recommended that you continue to set `requestLegacyExternalStorage` to `true` in your app's manifest file. That way, your app can continue to behave as expected on devices that run Android 10." [S1]
- This describes what Android 11 and later do. It does not describe what an Android 10 device does with an app whose `targetSdk` is higher than 29.

### What the Android 10 source does

AOSP tag `android-10.0.0_r47` [S2]:

- `PackageParser.parseBaseApplication`: the legacy flag is read as `sa.getBoolean(R.styleable.AndroidManifestApplication_requestLegacyExternalStorage, owner.applicationInfo.targetSdkVersion < Build.VERSION_CODES.Q)` and, when true, sets `ApplicationInfo.PRIVATE_FLAG_REQUEST_LEGACY_EXTERNAL_STORAGE`. The target SDK is only the default when the attribute is missing. An explicit `true` sets the flag for any `targetSdk`.
- `ApplicationInfo.hasRequestedLegacyExternalStorage()` reads that flag.
- `MediaProvider` (`LocalCallingIdentity.isLegacyInternal`): a caller is "legacy" when the app op `OP_LEGACY_STORAGE` is allowed and the app holds the storage permission. `StorageManagerService` uses the same op to decide whether to mount external storage with write or read access (`MOUNT_EXTERNAL_WRITE` and `MOUNT_EXTERNAL_READ`). The app op follows the manifest flag (`PermissionManagerService.checkIfLegacyStorageOpsNeedToBeUpdated` refers to `hasRequestedLegacyExternalStorage()` for apps that request `READ_EXTERNAL_STORAGE` or `WRITE_EXTERNAL_STORAGE`).

The step that maps the flag to the app op was not located in the files read, so the chain from flag to app op rests on the code above and the comment in `PermissionManagerService`, not on a line-by-line trace.

Conclusion: on an Android 10 device, a manifest with `requestLegacyExternalStorage="true"`, `READ_EXTERNAL_STORAGE` and `WRITE_EXTERNAL_STORAGE` (granted) keeps path access to shared storage whatever `targetSdk` says. A device's platform cannot apply rules from API 30 and higher, because it does not contain them. Vendor builds of Android 10 may differ; AOSP is the reference.

### Consequences for D-32

- The manifest line stays as D-32 says: `requestLegacyExternalStorage="true"` together with the two storage permissions with `maxSdkVersion="29"`.
- Android 11 and later ignore the flag for an app that targets 30 or higher, and D-32 uses no file manager there. Nothing breaks.
- Update from an Android 10 device to Android 11: a `targetSdk` 37 app loses legacy access at the update. The built-in file manager is hidden from API 30 on by `FileSelectionCapabilities` (D-32), so the app does not rely on it.
- Test to add: an instrumented test on an API 29 emulator with the `modern` flavor built with `targetSdk` 37 that asserts `Environment.isExternalStorageLegacy()` is `true` and that a file can be listed by path in `Download`. This was not run here (no emulator on the research host).
- Lint may warn about the attribute for a high `targetSdk`; the exact lint id and message were not checked. If it warns, suppress it with the documented reason in `docs/`, since source comments are forbidden.

## 2. Photo picker behavior on API 19

### Sources

- Photo picker guide (developer.android.com): the picker "is available on devices ... [that] run Android 11 (API level 30) or higher" and "receive changes to Modular System Components through Google System Updates". "Older devices that run Android 4.4 (API level 19) through Android 10 (API level 29) and Android Go devices running Android 11 or 12 that support Google Play services can install a backported version of the photo picker", and the app must add a `ModuleDependencies` service entry (with `photopicker_activity:0:required`) to its manifest so that Google Play services installs the module [S3].
- The same page: "If the photo picker isn't available on a device, the library automatically invokes the `ACTION_OPEN_DOCUMENT` intent action instead. This intent is supported on devices that run Android 4.4 (API level 19) or higher." The maximum number of items is ignored in that case [S3].
- `androidx.activity` 1.9.3 (the legacy pin) source, `ActivityResultContracts.PickVisualMedia.createIntent` [S4]: it tries, in order, the system `MediaStore.ACTION_PICK_IMAGES` (API 33, or API 30 to 32 with SDK extension 2), an OEM `ACTION_SYSTEM_FALLBACK_PICK_IMAGES` activity (system apps only), the Google Play services activity `com.google.android.gms.provider.action.PICK_IMAGES` (system apps only), and last `ACTION_OPEN_DOCUMENT` with `image/*` and `video/*`. Its documentation says the fallback exists "on all Android API 19 or higher devices" and the returned `Uri` is not writable.

### What this means for WDT

| Device | Result for "pick photos and videos" |
|---|---|
| API 19 to 29 with Play services and the manifest entry | The backported photo picker, when the module installs. WDT cannot rely on this: D-29 excludes Play services from builds, and F-Droid users usually have none |
| API 19 to 29 without Play services | `ACTION_OPEN_DOCUMENT` (the system document picker). Multi-select works through `EXTRA_ALLOW_MULTIPLE`; the activity contract does not apply a maximum |
| API 30 to 32 without the module update | The same document picker fallback |
| API 33 and later, and API 30 to 32 with module updates | The system photo picker |

D-32 says API 19 to 29 use the built-in file manager and the document picker is for the share targets and for API 30 and later, so the legacy flavor never depends on the picker for photos. If the legacy UI also wants a "photos" shortcut, it uses `ACTION_OPEN_DOCUMENT` directly with `image/*`; no library is needed.

The manifest entry for the backported picker is only a service declaration, not an SDK. Whether D-29's "no proprietary SDKs" rule allows it is a question for the architect; the default recommendation is to leave it out (no behavior depends on it and the fallback works).

Lint and permissions: `ACTION_OPEN_DOCUMENT` needs no storage permission on any API level. `READ_EXTERNAL_STORAGE` is needed only for the built-in file manager on API 19 to 29, as D-32 already states.

## Conflicts with decisions

None.

## New dependencies for the baseline

None. `androidx.activity` is already in the baseline: 1.9.3 for the legacy flavor, 1.13.0 for the modern flavor.

## Sources

- [S1] Android 11 storage changes: https://developer.android.com/about/versions/11/privacy/storage (fetched 2026-12-13). The attribute reference page https://developer.android.com/reference/android/R.attr#requestLegacyExternalStorage is too long for the fetch tool and was not read.
- [S2] AOSP `android-10.0.0_r47`: `frameworks/base/core/java/android/content/pm/PackageParser.java`, `.../ApplicationInfo.java`, `services/core/java/com/android/server/pm/permission/PermissionManagerService.java`, `services/core/java/com/android/server/StorageManagerService.java`, and `packages/providers/MediaProvider/src/com/android/providers/media/LocalCallingIdentity.java`, all from https://android.googlesource.com/platform/ (fetched 2026-12-13)
- [S3] Photo picker guide: https://developer.android.com/training/data-storage/shared/photopicker (fetched 2026-12-13)
- [S4] `androidx.activity` 1.9.3 sources jar: https://dl.google.com/android/maven2/androidx/activity/activity/1.9.3/activity-1.9.3-sources.jar (read 2026-12-13)
