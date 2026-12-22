# Protocol decoding and Android shared storage (WP-1.3, WP-1.4, WP-1.6)

Checked 2026-12-22. Part (a) was measured by running the libraries (probe projects in the scratchpad, not in the repository). Part (b) comes from AOSP source and Android reference pages. Items marked UNVERIFIED were not measured or read from a primary source.

## (a) JSON decoders

Tested: kotlinx-serialization-json 1.13.0 (jar from Maven Central, JVM 17, Kotlin compiler 2.4.10 with the serialization plugin 2.4.10, default `Json`), and serde_json 1.0.157 with serde 1.0.230 (typed structs with `derive(Deserialize)`, no `deny_unknown_fields`, plus `serde_json::Value`).

| Input | kotlinx.serialization (default `Json`) | serde_json | Setting that changes it |
|---|---|---|---|
| Repeated member name, known field | Accepted, last value wins (`{"a":1,"a":2}` gives 2) | Typed struct: error "duplicate field". `Value`: accepted, last wins | none in either; no switch to reject in Kotlin |
| Repeated member name, unknown field or inside an ignored value | Accepted | Accepted (the ignored value is skipped, not checked) | none |
| Repeated name in a nested object (`JsonElement`) | Accepted, last wins | `Value`: accepted, last wins | none |
| `null` for non-nullable field | Error. With `coerceInputValues = true`: a field with a default silently takes the default; a field without default still errors | Error "invalid type: null" | `coerceInputValues` (do not set); in Rust `Option<T>` or `#[serde(default)]` would accept |
| `null` inside an unknown member | Accepted | Accepted | none |
| `1.0`, `1.5` for Long | Error | Error | none |
| `1e3`, `1E3` for Long | ACCEPTED (gives 1000) | Error (parsed as float) | none in Kotlin |
| `1e-1`, `1e30` for Long | Error | Error | none |
| `-1` for Long / u64 | Accepted (-1) | Error for u64 | use unsigned types in Rust; Kotlin needs a range check |
| `-0` | Accepted (0) | `Value`: `-0.0` float | none |
| `01` (leading zero) | ACCEPTED | Error | none in Kotlin |
| `"1"` string where Long is expected | ACCEPTED, also `"true"` for Boolean | Error | `isLenient` is not needed for this; it is default behavior |
| `1` where String expected, `1` where Boolean expected | Error | Error | none |
| Number above 2^53-1 (9007199254740993) | Long field: accepted exactly; `JsonPrimitive.doubleOrNull` loses precision; above 2^63-1 overflow error; Int field error | u64 field: accepted exactly up to 2^64-1; above that parsed as float and rejected for integer fields; `Value` turns it into float | `arbitrary_precision` feature in serde_json (do not enable) |
| Lone surrogate escape `"\ud800"`, `"\udc00"`, `"\ud800\u0041"` | ACCEPTED silently; the string holds an unpaired char (a replacement char only appears when printing/encoding) | Error for lone high and lone low | none in Kotlin |
| Invalid raw UTF-8 bytes | not applicable to `String` input (the decoder gets a `String`); decode bytes first with a strict decoder | Error from `from_slice` ("invalid unicode code point") | Kotlin: use `CharsetDecoder` with `REPORT` |
| Lone surrogate inside an unknown member | Accepted | Accepted | none |
| Unknown field | Error "unknown key" by default; ignored with `ignoreUnknownKeys = true` | Ignored by default; error only with `deny_unknown_fields` | protocol needs them ignored (1.3), so Kotlin must set `ignoreUnknownKeys = true` |
| Malformed content inside an unknown member (`[1,,2]`) | ACCEPTED when ignored (skipping is lax); `"\q"` is rejected | Not exercised; skipping in serde_json validates syntax | none |
| Nesting depth | `parseToJsonElement` fails above 400 levels (`JsonDecodingException`, a fixed constant, not configurable). Skipping an unknown member is iterative and had no limit (tested 100,000 levels) | `Value` and typed structs: error "recursion limit exceeded" at 128. Ignored values: NO limit (tested 100,000). | serde_json feature `unbounded_depth` removes the 128 limit (do not enable). No Kotlin setting |
| Trailing bytes after the object | Error | Error | none |
| UTF-8 BOM | Error | Error | none |
| `NaN`, raw control character inside a string, comments, single quotes, unquoted keys, trailing comma | `NaN` and raw control characters ACCEPTED in `parseToJsonElement`; the rest error | Not tested; serde_json is strict JSON | Kotlin `allowSpecialFloatingPointValues`, `allowComments`, `allowTrailingComma`, `isLenient` all default to false and must stay false |

Consequences for the mandatory lexical pass (PROTOCOL.md 1.3):

1. The pass must be a real tokenizer over the whole body, including members the decoder would skip, because both libraries skip unknown members without checking duplicates, nulls or surrogates, and Kotlin skips them without full syntax validation.
2. Kotlin needs the pass for: repeated names (no option exists), lone surrogates (no option), `1e3`, `01`, `-1`, `"1"` for numbers and `"true"` for booleans, `NaN`, raw control characters (RFC 8259 forbids U+0000 to U+001F unescaped), and depth. Depth: the spec says 8 levels, so the pass rejects at 9; the library limit of 400 never matters.
3. Rust needs the pass for: repeated names in unknown members and in `Value` (typed known fields are caught by serde), `null` anywhere (including unknown members and `Option` fields), exponent and fraction forms (the library rejects them for integer fields but not inside unknown members), numbers above 2^53-1 (u64 accepts up to 2^64-1), lone surrogates inside unknown members, depth 9 (serde_json allows 128 for known data and unlimited for ignored data, so an attacker nesting 1 MB of brackets in an unknown member is not stopped by the library).
4. Since the pass must handle these, decode with the library only after the pass accepts; then library behavior on the remaining differences is irrelevant. The pass must compare member names after unescaping (`"a"` and `"\u0061"` are the same name) and compare strings as UTF-16 code units or scalar values consistently in both languages. Vectors should cover: `{"a":1,"\u0061":2}`, duplicates in an unknown member, `1E3`, `-0`, `01`, `"\ud800"` inside an unknown member, 9 levels of nesting inside an unknown member, raw TAB inside a string.
5. Settings to pin in the Kotlin decoder: `ignoreUnknownKeys = true`, `coerceInputValues = false`, `isLenient = false`, `explicitNulls` left default, `allowSpecialFloatingPointValues = false`, `decodeEnumsCaseInsensitive = false` (not tested). In Rust do not enable `arbitrary_precision`, `unbounded_depth` or `raw_value`.

Android API 19 and kotlinx.serialization-json 1.13.0 (baseline: no pin, latest on both flavors):
- The artifact is a plain JAR (no AAR manifest, so no `minSdk` field). Class files are major version 52 (Java 8). Search of all classes for `java.time`, `java.nio.file`, `java.util.stream`, `java.util.Optional`: no references.
- References that do exist: `java.util.function.BiFunction`, `Function`, `UnaryOperator` in `JsonObject` and `JsonArray` (the `Map` and `List` default-method overrides), and `java.lang.invoke.MethodType` in 8 classes (a JDK-only code path, UNVERIFIED whether it is reached on Android). None of these types exist on API 19 without desugaring. D8 with minSdk 19 desugars interface default methods, and unresolved types in methods that are never called do not fail class loading on ART, but this was NOT run on an API 19 emulator. The baseline already lists the emulator run as needed (VERSION_BASELINE.md row for kotlinx.serialization). Result: bytecode check passes, runtime on API 19 UNVERIFIED. Recommended check in WP-1.3: an instrumented test on `WDT_API_19` that decodes one message through `Json` and builds a `JsonObject`, built in the release flavor with R8.
- Measured on JVM only: all behavior above. It is the same Kotlin code on Android.

## (b) Android shared storage, links and safe writes

Can a link exist on shared storage?

| Storage | API range | Link possible? | Evidence |
|---|---|---|---|
| Primary emulated (`/sdcard`), FUSE daemon `sdcard` | 4.4 (API 19) | No. The daemon's `FUSE_SYMLINK`, `FUSE_READLINK` cases are commented out; unknown requests return `-ENOSYS`. `FUSE_LINK` is commented out too | AOSP `system/core/sdcard/sdcard.c`, tag `android-4.4.4_r2`, lines 1442-1443, 1473, 1533-1536 (read 2026-12-22). `FUSE_MKNOD` exists, but that makes regular files and nodes, not links |
| Primary emulated, kernel `sdcardfs` | 5.0 to 10 devices that use it (kernel 3.18 to 4.14) | No. `sdcardfs_symlink`, `sdcardfs_link`, `sdcardfs_mknod` are implemented but excluded from `sdcardfs_dir_iops` ("FUSE(sdcard) or FAT does not support them"); `sdcardfs_symlink` sits in `#if 0` | AOSP `kernel/common`, `experimental/android-4.9`, `fs/sdcardfs/inode.c` lines 210, 920-926; and `kernel/msm` `android-7.1.1_r0.50` (search result, read 2026-12-22) |
| Primary emulated, MediaProvider FUSE | 11 to 17 (API 30 to 37) | No for the MediaProvider daemon: `.symlink` and `.link` are commented out of the `fuse_lowlevel_ops` table | AOSP `packages/providers/MediaProvider/jni/FuseDaemon.cpp`, `main` branch, lines 1344-1351, 2349, 2351 (read 2026-12-22). This is the `main` branch, not each release tag |
| Removable SD card or USB (vfat, exFAT) | all | No, these file systems have no symbolic links | general file system fact; no AOSP page fetched (UNVERIFIED as a citation). A forum post (Syncthing) says the same |
| Adoptable storage (ext4 or f2fs underneath) | 6 to 17 | Exposed through the same emulation layer (sdcardfs or FUSE), so no | inference from the rows above, UNVERIFIED on a device |
| App-private `getExternalFilesDir` and `filesDir` | all | Yes: the app itself can create links with `Os.symlink` (API 21), and nobody else can write there without root | not a risk for received files, which WDT writes itself |

Can an app create or follow one? Creating: `android.system.Os.symlink` exists from API 21 (Os class added in API 21, reference page read 2026-12-22); on API 19 an app has no public symlink call and no link can exist anyway. On shared storage the call fails per the table. Following: an app that never sees a link never follows one. A rooted or OEM-modified device might differ (UNVERIFIED, out of the threat model).

`android.system.Os` for TOCTOU-free writes:
- Present from API 21. Public methods include `open(path, flags, mode)`, `lstat`, `fstat`, `mkdir`, `symlink`, `readlink`, `rename`, `link`. There is NO `openat`, `mkdirat` or `fstatat` in the public API (full method list read 2026-12-22). `OsConstants.O_NOFOLLOW`, `O_EXCL`, `O_CREAT`, `ELOOP` exist (API 21). `O_DIRECTORY` is NOT public; its numeric value differs by architecture, so do not hard-code it.
- API 19 has no `Os` at all. Only `java.io.File`, `RandomAccessFile` and `FileOutputStream`.
- `O_NOFOLLOW` refuses a link only as the last path component (kernel semantics, general knowledge), so `Os.open(path, O_CREAT|O_EXCL|O_WRONLY|O_NOFOLLOW)` protects the final name but not a parent. The `openat` chain of PROTOCOL.md 7.8 is therefore not reproducible with the public API. A workaround is `Os.open` on `/proc/self/fd/<parent fd>/<name>`; UNVERIFIED under SELinux on each release, do not rely on it without an emulator test.
- Because no link can exist on shared storage (table), the missing `openat` does not open a hole there. A directory swapped by another app can only point to another real directory inside shared storage, never outside it.

Recommended safe write path (consistent with 7.8, as an addition):

| API | Where the receiver writes | Method |
|---|---|---|
| 19 (legacy flavor only) | `java.io.File` on shared storage under the save folder (SAF folder picking `ACTION_OPEN_DOCUMENT_TREE` and `DocumentsContract.createDocument` are API 21, so no tree access on API 19). On removable cards, 4.4 allows writes only under the app's own `Android/data/<package>` folder (general knowledge, UNVERIFIED here) | Create each directory with `File.mkdir()`, check `getCanonicalPath()` equals the expected path before each write (the 7.8 text), create the file with `FileOutputStream` after `File.createNewFile()` (atomic create, fails if it exists). `File.getCanonicalFile` is the only link test available |
| 21 to 28 (both flavors) | same as above, or SAF tree | If `java.io.File`: the 7.8 check, plus `Os.lstat` on each existing component and reject `S_ISLNK`, plus `Os.open` with `O_CREAT|O_EXCL|O_NOFOLLOW` for the final file. If SAF tree: `DocumentsContract.createDocument` (API 21) then `ContentResolver.openFileDescriptor(uri, "w")` and write through the returned `ParcelFileDescriptor` |
| 29 to 37 (modern, and legacy on these devices) | MediaStore for media types, SAF tree for other folders, `MediaStore.Downloads` for general files | MediaStore: `insert` with `RELATIVE_PATH`, `DISPLAY_NAME` and `IS_PENDING=1` (API 29), write through `openFileDescriptor`, then set `IS_PENDING=0`. Pending items are visible only to the owner (reference page). `RELATIVE_PATH` must sit under a top-level folder fitting the media type, otherwise the insert is rejected. SAF: `createDocument` returns a new document URI; nothing is addressed by a path |

Notes:
- Writing through a `ParcelFileDescriptor` from SAF or MediaStore addresses the file by the descriptor after creation, so there is no check-then-use gap in WDT's own code. The provider resolves the name; WDT must still apply 7.8 and 7.9 to every component before calling the provider, because providers differ (UNVERIFIED: how `ExternalStorageProvider` on API 21 to 28 and third-party providers treat `..` or `/` in `displayName`; the 7.8 component rules already forbid these).
- SAF `createDocument` on a name that exists returns a renamed document, for example `name (1)`, in `ExternalStorageProvider` (UNVERIFIED for every provider). Check the returned display name against the expected one when 7.9 needs exact names.
- `MediaStore.MediaColumns.DATA` (API 1) is read-only from Android 11 for apps targeting 30 or higher (reference page). Do not use it for writing.

## Contradictions with PROTOCOL.md and decisions

1. PROTOCOL.md 7.8, Android bullet: "MediaStore and the Storage Access Framework address documents by identifier". SAF folder trees and `createDocument` start at API 21, so the legacy flavor on API 19 has only `java.io.File` (plus the single-file `ACTION_CREATE_DOCUMENT`). The text already covers `java.io.File` on both flavors, so no change of rule, but the bullet implies SAF is available everywhere. DECISIONS.md point 22 and CROSS_LANGUAGE_NETWORKING.md should say it.
2. The research item in 7.8 ("confirm that shared storage refuses symbolic links on API 19 to 37") is answered yes for the primary emulated storage and for vfat or exFAT cards from source (API 19 `sdcard.c`, sdcardfs 4.9, MediaProvider FUSE `main`), so the D-76 status note can replace the canonical path check by "no link can exist; keep the canonical check as defense in depth". Not verified on a device or on vendor kernels.
3. The `openat` approach of 7.8 cannot be done on Android with `android.system.Os` (no `openat`, no `O_DIRECTORY`, class missing on API 19). 7.8 does not demand it for Android, so no contradiction, but the first sentence of the "No check-then-use" bullet says every component is opened relative to the parent handle; the Android exception should be stated explicitly.
4. Part (a): CROSS_LANGUAGE_NETWORKING.md and DECISIONS.md point 22 assume the pass precedes the library. That is confirmed necessary: Kotlin accepts repeated names, lone surrogates, `1e3`, `01`, quoted numbers and `NaN` by default; serde_json accepts duplicates, `null` and lone surrogates inside unknown members and applies no depth limit to ignored data. Also note Kotlin accepts quoted numbers (`"1"`) and `"true"` where a number or boolean is expected, which 1.1 forbids ("never strings or numbers"); the schema check after decoding cannot catch this because the type is already coerced, so the lexical pass or a custom decode of those fields must.
5. PROTOCOL.md 1.3 step 1 says the depth limit is 8 and a failure is `protocolViolation`, while a lexical failure of a known type is step 3 (`malformed`). Both libraries have their own limits (Kotlin 400, Rust 128) which are above 8, so the pass owns the 8 limit; no conflict, but vectors for depth 9 inside an unknown member are needed.

## Sources (all read 2026-12-22)

- kotlinx-serialization-json 1.13.0 and core 1.13.0 jars: https://repo1.maven.org/maven2/org/jetbrains/kotlinx/kotlinx-serialization-json-jvm/1.13.0/
- serde_json 1.0.157 source and manifest (features `arbitrary_precision`, `unbounded_depth`, `raw_value`; `ignore_value` in `src/de.rs`): crates.io, local registry copy
- Android 4.4.4 sdcard daemon: https://android.googlesource.com/platform/system/core/+/refs/tags/android-4.4.4_r2/sdcard/sdcard.c
- sdcardfs inode operations: https://android.googlesource.com/kernel/common.git/+/experimental/android-4.9/fs/sdcardfs/inode.c
- MediaProvider FUSE daemon: https://android.googlesource.com/platform/packages/providers/MediaProvider/+/refs/heads/main/jni/FuseDaemon.cpp
- SDCardFS deprecation: https://source.android.com/docs/core/storage/sdcardfs-deprecate
- android.system.Os: https://developer.android.com/reference/android/system/Os
- android.system.OsConstants: https://developer.android.com/reference/android/system/OsConstants
- DocumentsContract: https://developer.android.com/reference/android/provider/DocumentsContract
- MediaStore.MediaColumns: https://developer.android.com/reference/android/provider/MediaStore.MediaColumns
- Project files read: docs/protocol/PROTOCOL.md (1.1, 1.3, 7.8), docs/architecture/DECISIONS.md (point 22 text), docs/research/VERSION_BASELINE.md
