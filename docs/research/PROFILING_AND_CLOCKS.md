# Retention clocks, benchmark and profiling tools, API 19 tools, ffmpeg capture (FU-18)

Checked 2026-12-14. Answers the "verify" and "research needed" marks of D-35 (`docs/architecture/DECISIONS.md`) and sections 4, 6 and 8 of `docs/architecture/PERFORMANCE.md`. Nothing here is added to `VERSION_BASELINE.md`; the work package that adopts a tool adds its row (PERFORMANCE.md section 8). Versions below are the latest stable on the check date.

Test hosts: this Debian 13 machine (Linux 6.12, Rust 1.100.1, Gradle 9.8.1 with AGP 9.5.3 and Kotlin 2.5.0) and the Android Virtual Device `WDT_API_19` (Android 4.4.2, API 19, x86, emulator 37.3.10). Probe projects live in the scratchpad (`/tmp/claude-1001/s/486527174779/scratchpad`), not in the repository. Not tested anywhere: Windows, a physical Android phone, any machine that has been suspended.

## 1. D-35 retention clock: one clock per platform

| Platform | Clock | Counts suspend? | Source | Rust or Kotlin API |
|---|---|---|---|---|
| Linux | `CLOCK_MONOTONIC` | No. "This clock does not count time that the system is suspended." `CLOCK_BOOTTIME` (since Linux 2.6.39) does count it | `clock_gettime(2)`, man7.org | Rust: `rustix::time::clock_gettime(ClockId::Monotonic)` (rustix 1.1.6, 2026-10-27, Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT, Rust 1.65), or `nix::time::clock_gettime(ClockId::CLOCK_MONOTONIC)` (nix 0.31.4, 2026-11-17, MIT, Rust 1.69), or `libc::clock_gettime` (libc 0.2.191, MIT OR Apache-2.0). The first two compiled and returned values on this host |
| Windows | `QueryUnbiasedInterruptTime` | No. "The unbiased interrupt-time count does not include time the system spends in sleep or hibernation." Unit: 100 ns. Not changed by the user or the Windows time service. Kernel32, Windows 7 and later | Microsoft Learn | Rust: `windows_sys::Win32::System::WindowsProgramming::QueryUnbiasedInterruptTime(*mut u64) -> BOOL` (windows-sys 0.101.0, 2026-11-30, MIT OR Apache-2.0, Rust 1.85; feature `Win32_System_WindowsProgramming`; the symbol exists in 0.101.0 source, line 154 of that module). Ticks times 100 ns give the duration |
| Android | `SystemClock.uptimeMillis()` | No. "Returns milliseconds since boot, not counting time spent in deep sleep." "This clock stops when the system enters deep sleep (CPU off, display dark, device waiting for external input)", it is the basis of `Thread.sleep` and `System.nanoTime()`, and "is guaranteed to be monotonic" | Android reference, `SystemClock` | Kotlin: `SystemClock.uptimeMillis()`. `System.nanoTime()` has the same semantics on Android by the same page, and so does `kotlin.time.TimeSource.Monotonic` (it reads `System.nanoTime()` on the JVM; not re-checked in this session) |

Findings that matter for the protocol and for the code:

1. Rust `std::time::Instant` is not a safe choice. Its documentation says: "it is also not specified whether system suspends count as elapsed time or not. The behavior varies across platforms and Rust versions." It uses `clock_gettime(CLOCK_MONOTONIC)` on Unix and `QueryPerformanceCounter` on Windows (std docs, "Underlying System calls"). The Linux case happens to match D-35, the Windows case is not what D-35 names, so the code must call the platform functions above directly (one small clock module with one function per platform behind one trait).
2. The reverse risk also exists on Android: `elapsedRealtime()` counts deep sleep and would consume retention time during sleep; do not use it for D-35. The Android documentation calls it "the recommend basis for general purpose interval timing", which is the opposite of what D-35 wants.
3. All three clocks restart from zero at boot, so the journal must store consumed retention time (a duration), never a timestamp. D-35 already specifies this ("adds the consumed retention time to the transfer's journal").
4. Measured on this host: `CLOCK_BOOTTIME` minus `CLOCK_MONOTONIC` was 0.0000001 s at an uptime of 75,631 s, so the host has not been suspended since boot and the "suspend does not count" behavior could not be observed. The statements above come from the documentation.
5. Not covered by any source read: behavior in Windows Modern Standby (connected standby) and in Linux suspend-to-idle. The Microsoft page speaks of "sleep or hibernation" and "the system is in the working state". The L4 test (D-35, one sleep test per platform) is the place to settle this.
6. Android `uptimeMillis` has existed since API 1. The reference page fetched does not print the API level, and the API 19 emulator was not used to call it; the Animal Sniffer check of D-56 will catch a missing symbol.

## 2. Rust: benchmarks, profiling, flame graphs

| Tool | Version | Date | License | Minimum Rust | Notes |
|---|---|---|---|---|---|
| `criterion` | 0.8.2 | 2026-02-04 | Apache-2.0 OR MIT | 1.86 | Already in the baseline. Transitive tree checked with `cargo metadata` for `criterion` 0.8.2 (features `cargo_bench_support`, `plotters`, `html_reports`), `divan` 0.1.21 and `gungraun` 0.20.1 together: no GPL, LGPL, MPL or CDDL crate, only MIT, Apache-2.0, Unlicense and dual combinations |
| `divan` | 0.1.21 | 2025-04-10 | MIT OR Apache-2.0 | 1.80.0 | No release for 20 months; keep as an option, not the default |
| `gungraun` (formerly `iai-callgrind`, `iai-callgrind` 0.16.2 is dated 2026-12-04) | 0.20.1 | 2026-11-28 | Apache-2.0 OR MIT | 1.88.0 | Instruction counts through Valgrind, stable on shared CI runners. The renaming relationship was not confirmed from a source; both crates exist with the same author line. Valgrind is a separate GPL-2.0 tool that this crate runs as a process |
| `flamegraph` (installs `cargo flamegraph`) | 0.6.15 | 2026-11-02 | MIT OR Apache-2.0 | 1.88 | Linux: runs `perf` (Debian package `linux-perf`, candidate 6.12.121-1). Windows: uses the `blondie` library by default (blondie 0.7.0, 2026-12-07, "MIT OR Apache-2.0 OR BSL-1.0 OR MPL-2.0 OR Zlib OR Unlicense", a choice that includes permissive terms). Needs `[profile.release] debug = true` or `CARGO_PROFILE_RELEASE_DEBUG=true`. With lld or mold it needs `--no-rosegment` (README, fetched 2026-12-14) |
| `inferno` (inside `flamegraph`) | 0.12.8 | 2026-07-18 | CDDL-1.0 | 1.71.0 | Flag: CDDL-1.0 is a file-level copyleft license. It is only installed as part of a developer tool (`cargo install flamegraph`) and is never a dependency of the shipped crates, so it is acceptable, but it must stay out of `Cargo.lock` of the workspace. `cargo deny` must not see it |
| `samply` | 0.13.1 | 2025-02-01 | MIT OR Apache-2.0 | 1.77 | Sampling profiler with the Firefox Profiler UI. Not exercised |
| `tracing-chrome` | 0.7.2 | 2024-03-15 | MIT | none stated | Writes Chrome trace JSON from `tracing` spans, loads in Perfetto UI |
| `tracing-flame` | 0.2.0 | 2021-12-17 | MIT | 1.42.0 | No release for five years |
| `hyperfine` | 2.0.0 | 2026-10-07 | MIT OR Apache-2.0 | 1.97.0 | Command-line timing; its minimum Rust (1.97.0) is below the pinned 1.100.1 |
| `perf` (Linux kernel tool) | Debian `linux-perf` 6.12.121-1 | | GPL-2.0 (part of the Linux kernel tree; reasoning, not read from a Debian copyright file in this session) | | External process, never linked or shipped. Flag as GPL; allowed as a developer tool |
| Windows Performance Recorder and Analyzer | WPR needs Windows 8 or later; WPA needs Windows 8 or later with .NET 4.5 | page updated 2022-04-21 | Proprietary, free, part of the Windows Assessment and Deployment Kit | | External tools. `QueryUnbiasedInterruptTime` has nothing to do with them. Not run |

Date check: crates.io API, 2026-12-14, newest non-yanked, non-pre-release version by creation date.

## 3. Kotlin and JVM micro-benchmarks

| Item | Result |
|---|---|
| Gradle plugin `me.champeau.jmh` | 0.7.4, published to the Gradle plugin portal 2026-10-29. License Apache-2.0 (LICENSE file of the repository). Tested here: a Kotlin JVM project with Kotlin 2.5.0, Gradle 9.8.1 (daemon JDK 21, toolchain JDK 17), configuration cache on. `./gradlew jmh` built and ran a benchmark with JMH 1.37 and printed the result table; a second run reused the configuration cache and succeeded. Benchmark classes must be in a named package ("Benchmark class should have package other than default" otherwise) |
| JMH core `org.openjdk.jmh:jmh-core` | 1.37, 2023-08-03. License: GNU General Public License version 2 only, with the Classpath exception (header of the Maven POM, fetched 2026-12-14). Flag: GPL-2.0. The Classpath exception covers programs that link the library; JMH is used only in a separate `jmh` source set that is never part of the app or of a release artifact. WP-1.13 must keep the `jmh` output out of every published artifact and out of `docs/` notices that claim all dependencies are Apache-2.0 or MIT. Owner decision needed if the policy forbids even test-only GPL-with-exception tools |
| `org.jetbrains.kotlinx.benchmark` | 0.5.0 is the last stable; 0.6.0-rc2 is a pre-release (2026-11-25). README (2026-12-14): Kotlin 2.2.0 or newer, Gradle 8 or newer, Apache-2.0. It runs JMH underneath, so the same GPL flag applies. Not tested here |
| Note | JMH runs on the JVM, not on Android. The shared Kotlin modules are measured on the JVM; API 19 behavior is checked by the Animal Sniffer task (D-56) and by the emulator runs in section 5 |

## 4. Android modern flavor: Macrobenchmark, Perfetto, Baseline Profiles, tracing

Minimum SDK values were read from the AAR manifests of the exact stable versions (Google Maven, 2026-12-14).

| Artifact | Latest stable | Released | minSdk of that version | Newest with minSdk 19 or lower |
|---|---|---|---|---|
| `androidx.benchmark:benchmark-macro-junit4` | 1.5.0 (1.6.0-alpha03 exists) | 2026-09-09 | 24 | none; 1.2.4 has minSdk 14 for `benchmark-junit4` |
| `androidx.benchmark:benchmark-macro` | 1.5.0 | 2026-09-09 | 24 | |
| `androidx.benchmark:benchmark-junit4` (microbenchmark) | 1.5.0 | 2026-09-09 | 24 | 1.2.4 (minSdk 14) |
| `androidx.baselineprofile` Gradle plugin | 1.5.0 | 2026-09-09 | a Gradle plugin, no minSdk | |
| `androidx.profileinstaller:profileinstaller` | 1.4.1 | 2024-10-02 | 21 | 1.3.1 (minSdk 14). Matters only if a legacy build adds it |
| `androidx.tracing:tracing-perfetto` | 1.0.1 | 2025-11-19 | 23 | 1.0.0 (minSdk 14) |
| `androidx.test.uiautomator:uiautomator` | 2.4.1 | 2026-11-04 | 23 | 2.3.0 (minSdk 19) |
| `androidx.tracing:tracing` | 2.0.5 stable (minSdk 23); the repository keeps 1.2.0 as a pin (minSdk 14) | | | 1.2.0 (read from the AAR: 14) |

Rules from the Android documentation (fetched 2026-12-14):

- Macrobenchmark needs a separate `com.android.test` module and a target app that is `profileable` or non-debuggable, with `ProfileInstaller` 1.3 or later in the target. The library errors out on an emulator and on a low-battery device unless `androidx.benchmark.suppressErrors` is set. Persisting state between runs needs Android 14; earlier versions reinstall the APK. With the library at minSdk 24, the modern flavor is the only one it can measure: the legacy flavor (minSdk 19) cannot host the Macrobenchmark runner, and the target must be a device with API 24 or later.
- Baseline Profiles by API level (Android developer table): API 21 to 23, full AOT at install, no profile use; API 24 to 27, partial AOT, the profile is installed by `androidx.profileinstaller` on first run; API 28 and later, installed by Play at install together with cloud profiles. Cloud Profiles need API 28 and Play. Result: Baseline Profiles help only the modern flavor (API 24 and up); the legacy flavor on API 19 and 20 runs Dalvik, and API 21 to 23 compile everything, so a profile changes nothing there.
- Recommended minimum toolchain for profile generation: AGP 8.0.0 (Baseline Profile Gradle plugin), `benchmark-macro-junit4` 1.5.0 and `profileinstaller` 1.4.1. AGP 9.5.3 is above all of them. Source: "Baseline Profiles overview".
- Perfetto: "the platform-wide tracing tool introduced in Android 10", the command-line tool is documented for Android 10 and higher, and the Perfetto Android version notes say Perfetto was included in the system image of Android 9 (P) with a caveat that text configs are unsupported. System tracing on a device needs Android 9 (API 28) or later. Systrace "works on all Android platform versions" and is legacy. The Perfetto UI opens both formats. `systrace` is not in the Platform-Tools 37.0.3 installed on this host (`adb`, `fastboot`, `etc1tool`, `hprof-conv`, `make_f2fs` and others only); a legacy system trace on API 19 therefore needs `adb shell atrace` directly.

Does a Baseline Profile break the reproducible build of D-45 point 7? Tested, not just read:

- Probe project: AGP 9.5.3, Gradle 9.8.1 wrapper, minSdk 19, R8 on, `profileinstaller` 1.3.1, a committed `src/main/baseline-prof.txt` with one rule, Java only. `assembleRelease` was run in two different directories (one nested three levels deeper), daemon off, no build cache, same inputs.
- Result: the two unsigned release APKs have the same SHA-256 (`9e8cc289...bc13`), and `assets/dexopt/baseline.prof` (83 bytes), `assets/dexopt/baseline.profm` (51 bytes) and `classes.dex` have identical hashes. AGP wrote the profile files into a minSdk 19 APK too (harmless, ignored by Dalvik).
- Scope of the claim: the build from a committed text profile is reproducible for this probe. The generation of `baseline-prof.txt` by Macrobenchmark is a measurement on a device and is not deterministic, so the committed file must be treated as a source file that changes only in reviewed commits. Not tested: signing, the Baseline Profile Gradle plugin run, the real app. The check in D-45 point 7 stays the final authority.

## 5. Android legacy API 19: what the tools do (measured on the API 19 emulator)

App under test: a probe app with minSdk 19, one activity with a `ListView` of 400 rows, `androidx.tracing:tracing:1.2.0`, `multidex` 2.0.1. Image: `android-19` default x86, Android 4.4.2, kernel 3.10, `adb shell` runs as root, build type `eng`.

| Tool | Works on API 19? | What was observed |
|---|---|---|
| `am start -W` | Yes | Prints `Status: ok`, `ThisTime`, `TotalTime` and `Complete` (no `WaitTime` line on API 19). Cold start of the probe: `TotalTime` 713 ms and 857 ms (software GPU emulator, not representative of a phone). `logcat` also has `ActivityManager: Displayed <activity>: +857ms` |
| `Activity.reportFullyDrawn()` | No, it crashes the app | `SecurityException: uid 10052 does not have android.permission.UPDATE_DEVICE_STATS.` from `ActivityManagerProxy.reportActivityFullyDrawn`. The permission is not available to an app. `androidx.activity` 1.9.3 `ComponentActivity.reportFullyDrawn` guards this: it calls the platform method only when `SDK_INT > 19`, or when `SDK_INT == 19` and the permission is granted (source, line 1054 to 1065 of `ComponentActivity.kt`, sources jar from Google Maven). Consequence for PERFORMANCE.md section 6: AS2 "cold start to full display" has no `reportFullyDrawn` line on API 19. The legacy flavor must log its own marker (for example a `Log.i` with a fixed tag, which worked in the probe) or use `am start -W` plus a marker. Never call the platform `reportFullyDrawn()` directly on API 19 |
| `dumpsys gfxinfo <package>` | Yes, with a different format | Needs `setprop debug.hwui.profile true`, then restart the app. The output has a section `Profile data in ms:` with columns `Draw`, `Process`, `Execute` per frame (10 rows after three swipes), then `View hierarchy` and a view count. There is no `framestats` and no "janky frames" counter (those start in API 23). A janky frame is a row whose three values sum to more than 16.7 ms; the sum must be computed by the harness. Without the property the dump shows only display-list operations and no profile table |
| `dumpsys meminfo <package>` | Yes | A row `TOTAL` with `Pss`, private and heap columns: 9,457 kB for the probe. AU2 and AU3 can read it |
| `dumpsys batterystats` | Yes, less detail | Prints a battery history and, per its help, options `--checkin`, `-c`, `--unplugged`, `--reset`, `--write`, `-h` and a package filter. There is no `--charged` or `--enable full-wake-history`. AB3 stays a physical-phone measurement |
| Traceview method tracing | Yes | `am profile start <process> <file>` and `am profile stop <process>` produced a 1.55 MB Dalvik trace (header `*version`, `clock=dual`, `num-method-calls=103925`, `elapsed-time-usec=2395632`) that Android Studio's profiler or `dmtracedump` reads. The `--sampling` option is rejected on API 19 ("Unknown option: --sampling"): only instrumented tracing exists, with a large overhead, so its timings are only good for relative comparison |
| `atrace` | Partly | `atrace --list_categories` lists `gfx`, `input`, `view`, `webview`, `wm`, `am`, `audio`, `video`, `camera`, `hal`, `res`, `dalvik`, `rs`, `sched`, `freq`, `idle`, `disk`, `sync`, `workq`; there is no `app` category. `atrace -t 2 -b 2048 sched` returned kernel scheduler events. A capture with `-a <package> gfx view am` during the launch of the probe produced no `tracing_mark_write` line at all, so the `Trace.beginSection` section from `androidx.tracing` 1.2.0 did not appear. The probe app ran without errors, so the section calls are harmless on API 19. Whether sections show up on a real API 19 phone is unverified; the emulator result may come from the emulator image |
| `androidx.tracing:tracing:1.2.0` on API 19 | Loads and runs | `Trace.beginSection` and `Trace.endSection` ran in `onCreate` without error. minSdk of the AAR is 14 |

The `systrace` tool is not available in the current SDK (see section 4). The AU1 text in PERFORMANCE.md ("on API 19 with `debug.hwui.profile` set") is confirmed; add that the output has three columns and no janky-frame count.

## 6. Desktop frontend profiling

| Tool | Result |
|---|---|
| Angular DevTools | A Chrome and Firefox extension only (Angular documentation, `angular.dev/tools/devtools`: "Install Angular DevTools from the Chrome Web Store" or from Firefox Add-ons; "Angular DevTools only supports development builds"). The page does not mention Edge or embedded WebViews. In WebView2, extensions are off by default; `AreBrowserExtensionsEnabled` must be set before the browser starts and an extension is added as an unpacked folder; Microsoft said it does not plan to support installing from the Edge store (search results from Microsoft Learn and GitHub issue discussions, 2026-12-14; the dedicated "browser extensions" page returned 404). Tauri 2.13.1 exposes this as `WebviewWindowBuilder::browser_extensions_enabled(bool)` and `extensions_path(path)` (source, `webview/webview_window.rs` lines 1177 and 1203, Windows only). Result: Angular DevTools can be loaded into WebView2 only by unpacking the extension and pointing `extensions_path` at it. Not tried, not a supported path. The simpler route is to run the development build (`ng serve`) in Chrome or Firefox for Angular-specific profiling and use the WebView2 and WebKitGTK inspectors for the real WebView |
| Inspector in the app | `WebviewWindow::open_devtools()` exists when `debug_assertions` or the Tauri `devtools` feature is on (Tauri source, line 2666). It opens the WebView2 DevTools on Windows and the WebKit Web Inspector on Linux |
| Performance entries | See `docs/research/DESKTOP_STARTUP.md` section 7: WebKitGTK has `paint` and `largest-contentful-paint` but no `longtask` or `long-animation-frame`; WebView2 has long animation frames from Chromium 123 by documentation |

## 7. `ffmpeg` capture for DS2: license and runners

| Question | Answer |
|---|---|
| License of FFmpeg | The project: "licensed under the GNU Lesser General Public License (LGPL) version 2.1 or later", and "if GPL-covered optional parts are used, the GPL applies to all of FFmpeg" (ffmpeg.org/legal.html, fetched 2026-12-14). Options `--enable-gpl` and `--enable-nonfree` change that |
| This host's build | Debian 13 `ffmpeg` 7.1.6-0+deb13u1 is configured with `--enable-gpl` (plus `--enable-libx264`, `--enable-libx265`), so it is a GPL build; the devices `x11grab` and `kmsgrab` are present (`ffmpeg -devices`); there is no PipeWire or Wayland capture device in this build |
| Copyleft consequence | `ffmpeg` is run as a separate command-line program by the performance lab, writing a video file. It is not linked, not copied into the repository and not shipped in any release artifact, so the Apache-2.0 or MIT status of the project is not affected. The legal page does not address "execute only"; this conclusion is a reasoning on the program boundary, not a legal opinion. Flag it for the owner: GPL tool, test infrastructure only. Rule for WP-8.x: never bundle `ffmpeg` in an installer, APK or release archive. An LGPL-only build avoids the question; capture does not need the GPL codecs (the loop in this research used PNG frames and no `libx264`) |
| Linux capture | `x11grab` (needs libxcb, `framerate`, `video_size`, `draw_mouse`; captures a window only by `window_id`). Used successfully here at 60 fps against an X server (Xephyr), reading single pixels from PNG frames. A native Wayland window cannot be captured with `x11grab`; run the app with `GDK_BACKEND=x11` inside Xvfb on CI, as PERFORMANCE.md already says. The first-frame method (a 60 fps capture, crop to a small rectangle, compare pixel colors) worked and resolved frame steps of 16.7 ms (see DESKTOP_STARTUP.md section 1) |
| Windows capture | `gdigrab` (`title=<window title>` or `hwnd=` captures one window regardless of position; `framerate`, `video_size`, `draw_mouse`). FFmpeg's device page does not list `ddagrab`. Not run |
| GitHub-hosted runner availability (images read 2026-12-14) | Ubuntu 24.04 image: `xvfb` 2:21.1.12-1ubuntu1.9 is installed, `ffmpeg` is not listed (install through `apt`, not run here), no Android system images are listed, KVM is not mentioned in the image list. Windows Server 2025 image 20261207.357.1: `ffmpeg` not listed, Chocolatey 2.7.5 present (an `ffmpeg` Chocolatey package is plausible, not checked), Platform-Tools 37.0.3. Both images list Java 17.0.21 (default) and 21.0.13 |
| KVM on hosted Linux runners | Not confirmed from a GitHub primary source. Marketplace and vendor pages say a udev rule for `/dev/kvm` is needed and disagree on which runner sizes have it. Treat the L4 emulator jobs as needing a larger runner or self-hosted hardware until checked |
| Windows interactive desktop | Whether `gdigrab` sees a real desktop session on a hosted Windows runner is unverified |

## 8. Corrections and additions for PERFORMANCE.md

1. Section 6 (AS2 and the `reportFullyDrawn` sentence): "Both tools exist on API 19 and API 37" is wrong for `reportFullyDrawn`. On API 19 it throws without `UPDATE_DEVICE_STATS`; use the app's own log marker for the legacy flavor (section 5).
2. Section 6 (AU1): the API 19 `gfxinfo` output is a three-column table (Draw, Process, Execute) with no frame-stats and no janky-frame counter.
3. Section 8 (Macrobenchmark): the library is minSdk 24 and refuses emulators; modern flavor only. Baseline Profiles act from API 24 and are reproducible in the probe.
4. Section 8 (JMH): GPL-2.0 with Classpath exception; keep it out of shipped artifacts.
5. D-35: use direct platform calls (section 1); `std::time::Instant` and `SystemClock.elapsedRealtime()` are wrong choices.

## Unverified

- Windows: `QueryUnbiasedInterruptTime` behavior in practice and in Modern Standby; WPR, WPA, `blondie` and `gdigrab` were not run.
- Linux and Android suspend behavior (no suspended host, emulator not suspended).
- `atrace` sections from `androidx.tracing` on API 19 (empty capture on the emulator).
- Physical devices: all Android numbers above come from a software-rendered emulator.
- Macrobenchmark, Perfetto, `samply`, `gungraun`, `divan`, `kotlinx-benchmark` were not executed.
- Angular DevTools inside WebView2 (documentation only).
- KVM and ffmpeg availability on GitHub-hosted runners beyond the image lists; `choco` ffmpeg license and build variant.
- The Debian `perf` license text and the `gungraun` rename.

## Sources (all checked 2026-12-14)

- `clock_gettime(2)`: https://man7.org/linux/man-pages/man2/clock_gettime.2.html
- `QueryUnbiasedInterruptTime`: https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-queryunbiasedinterrupttime
- `SystemClock`: https://developer.android.com/reference/android/os/SystemClock
- Rust `Instant`: https://doc.rust-lang.org/std/time/struct.Instant.html
- crates.io API for `rustix`, `nix`, `libc`, `windows-sys`, `criterion`, `divan`, `gungraun`, `iai-callgrind`, `flamegraph`, `inferno`, `samply`, `tracing-chrome`, `tracing-flame`, `hyperfine`, `blondie`: https://crates.io/api/v1/crates/<name>
- `windows-sys` 0.101.0 source (cargo registry), `tauri` 2.13.1 source (cargo registry)
- flamegraph README: https://github.com/flamegraph-rs/flamegraph
- Windows Performance Toolkit: https://learn.microsoft.com/en-us/windows-hardware/test/wpt/
- Gradle plugin portal metadata: https://plugins.gradle.org/m2/me/champeau/jmh/me.champeau.jmh.gradle.plugin/maven-metadata.xml; plugin license: https://github.com/melix/jmh-gradle-plugin/blob/master/LICENSE
- JMH core POM header: https://repo1.maven.org/maven2/org/openjdk/jmh/jmh-core/1.37/jmh-core-1.37.pom
- kotlinx-benchmark: https://github.com/Kotlin/kotlinx-benchmark
- Google Maven: https://dl.google.com/android/maven2/ (`androidx/benchmark`, `androidx/profileinstaller`, `androidx/tracing`, `androidx/test/uiautomator`, `androidx/activity/activity/1.9.3/activity-1.9.3-sources.jar`)
- Baseline Profiles: https://developer.android.com/topic/performance/baselineprofiles/overview
- Macrobenchmark: https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
- System tracing: https://developer.android.com/topic/performance/tracing
- Perfetto Android version notes: https://perfetto.dev/docs/reference/android-version-notes
- Angular DevTools: https://angular.dev/tools/devtools
- WebView2 browser extension search results: https://learn.microsoft.com/en-us/dotnet/api/microsoft.web.webview2.core.corewebview2environmentoptions.arebrowserextensionsenabled and https://github.com/MicrosoftEdge/WebView2Feedback/issues/3694
- FFmpeg legal and devices: https://ffmpeg.org/legal.html, https://ffmpeg.org/ffmpeg-devices.html
- GitHub runner images: https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md and https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md
- Probe results on this host: API 19 emulator `WDT_API_19`, the probe projects in the scratchpad named above
