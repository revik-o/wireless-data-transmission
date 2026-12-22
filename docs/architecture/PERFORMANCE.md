# Performance budgets and measurement

Owner: `wdt-architect`. Decisions: D-58 (budgets, checks and process) and D-57 (desktop cold start). This document does not repeat the reliability service levels. Engine working memory, recovery time and leak limits stay in `docs/testing/TRANSFER_RELIABILITY.md` section 8.

The tool facts in sections 3, 4, 6 and 8 were checked on 2026-12-14 in `docs/research/DESKTOP_STARTUP.md` and `docs/research/PROFILING_AND_CLOCKS.md` (FU-21). Unless a row says otherwise, the Linux desktop facts were measured under X11, the Android facts on the API 19 emulator, and the Windows facts come from documentation only.

## 1. Rules

- Every number below is an initial budget (D-58). The first baseline confirms or revises it once, by a status note on D-58 that cites the measurements. After that, a budget may be tightened at any time, and is loosened only by a status note on D-58, with data.
- A budget is met when both the median and the 90th percentile of the samples are within it.
- Samples per run:
  - startup: 20 warm runs, and 5 cold runs where cold runs are possible;
  - throughput: 3 runs per case;
  - frames: a scripted interaction of 10 seconds, 3 times;
  - memory: 3 readings, 10 seconds apart.
- Trend checks compare medians with the committed baseline of the same runner class. Tolerance: 10% for micro-benchmarks and memory, 15% for startup and throughput, 5% for sizes. A run takes its samples once and is never rerun until it passes (D-58 point 4).
- Each measurement names its start event, its end event and its tool. "Time zero" for a desktop start is the harness's reading of the system monotonic clock just before it starts the process (D-57 point 11).

## 2. Reference devices

| Id | Device | Used for |
|---|---|---|
| RD-L | The owner's Linux workstation, used at H2 | Desktop budgets on Linux, at checkpoints |
| RD-W | ThinkPad, Windows 11 | Desktop budgets on Windows, at checkpoints |
| RD-A19 | Xperia M2, Android 4.4.4, legacy APK | Legacy budgets, at checkpoints |
| RD-AM | The owner's modern phone, modern APK | Modern budgets, at checkpoints |
| Agent host | The machine where agents work | Desktop budgets between checkpoints, and trends |
| CI runners, emulators `WDT_API_19` and `Medium_Phone_API_37.0` | Shared or virtual hardware | Trends only |

Every report records the hardware and software of its run: CPU, memory, storage, OS build, the WebView2 or WebKitGTK version, the Android build and the Wi-Fi standard. The owner does not have to write down any specifications.

## 3. Desktop startup (D-57)

Warm start: the app has run since the last OS start and is not running now. Cold start: the first start after an OS restart, or on Linux after the page cache is dropped. Dropping the page cache needs root, so on Linux cold runs happen in CI and once after a restart at H2 and H4 (Q-22). On Windows, cold runs happen after a restart at H2 and H4.

| Id | Metric | End event | Warm | Cold |
|---|---|---|---|---|
| DS1 | Time to window | `windowShown` on Linux, where the window is created hidden; `windowCreated` on Windows, where it is visible at creation (D-57 point 11, status note of 2026-12-22) | 200 ms | 600 ms |
| DS2 | Time to first splash frame | First contentful paint, placed on the monotonic clock as D-57 point 11 describes, cross-checked with the screen recording | 400 ms | 1,200 ms |
| DS3 | Time to window controls | `titleBarRendered` | 700 ms | 1,800 ms |
| DS4 | Time to interactive main UI | `mainInterfaceInteractive` | 1,000 ms | 2,500 ms |
| DS5 | Light frames during startup | Recording from the window's first frame until DS4 plus the fade | 0 frames | 0 frames |

A light frame is one in which more than 2% of the window's pixels have a relative luminance above 50%. The splash logo, the product name and the title bar lockup together stay well below that share, and a white WebView frame fills nearly all of it. The recording runs at 60 frames per second with FFmpeg, an external program that no artifact contains (D-44):

- Linux: `x11grab` on X11 or Xvfb. It cannot capture a native Wayland window, so the app runs with `GDK_BACKEND=x11` while it is recorded. The Ubuntu runner image has Xvfb, and FFmpeg is installed with `apt`.
- Windows: `gdigrab` with the window title. FFmpeg is not on the Windows runner image, and whether a hosted Windows runner has a desktop session that `gdigrab` can capture is unverified. Until a runner proves it, DS5 on Windows is checked on RD-W at H2.

The harness crops a small rectangle of the window area and compares its pixel colors frame by frame, which resolves steps of 16.7 ms. The measured window has the default first-run size. A startup run whose trace contains a `contentSecurityPolicyViolation` entry fails, whatever its times (D-57 point 11).

First baseline (WP-0.4e, 2026-12-15; status note on D-58): the warm budgets and DS5 are confirmed unchanged, and the cold budgets stay initial values.

- Conditions: release build of the skeleton (`cargo tauri build --no-bundle`), agent host (Ryzen 7 7735U, Debian 13), Xephyr with KWin, `GDK_BACKEND=x11`, software rendering (`LIBGL_ALWAYS_SOFTWARE=1`, `WEBKIT_DISABLE_DMABUF_RENDERER=1`), WebKitGTK 2.54.3. 20 warm runs, and 5 warm runs with the recording for DS5.

| Id | Warm budget | Median | 90th percentile | Share of budget at the median |
|---|---|---|---|---|
| DS1 | 200 ms | 114 ms | 118 ms | 57% |
| DS2 | 400 ms | 211 ms | 217 ms | 53% |
| DS3 | 700 ms | 242 ms | 250 ms | 35% |
| DS4 | 1,000 ms | 433 ms | 444 ms | 43% |
| DS5 | 0 frames | 0 frames in 5 runs | | largest light share 0.46% against the 2% limit |

- Why unchanged: the skeleton has a stand-in node, a placeholder screen and no Nearby snapshot. WP-3.1, WP-3.2 and WP-3.3 add the real work to DS3 and DS4, and WP-3.2 puts the node start behind readiness. A tighter number now would be fitted to code that does not ship. The margin is the room those packages spend.
- Cold: not measured. Dropping the page cache needs root, which agents do not have on the agent host (Q-22). The cold budgets are confirmed or revised by the first cold run, in CI or after a restart at H2, whichever comes first.
- Re-measure: after WP-3.3, with the real shell and Nearby screen, on the agent host under the same conditions. That run decides again: it may tighten any budget, and loosens one only through a status note on D-58 with the data.
- Limits: software rendering under Xephyr is not a GPU session, so DS2 and DS4 can differ on X11 or Wayland with a GPU. RD-L and RD-W are first measured at H2.
- Observed, no budget: in the recordings the first frame that shows the window comes about 147 ms after the process start, about 30 ms after `windowCreated`. DS1 bounds its cause. The recorded first non-canvas frame comes 1 to 18 ms after the DS2 paint mark; the cross-check tolerance between them is a harness option, not a budget.
- Status note (2026-12-22, FU-57): since WP-0.4h the Linux window is created hidden and shown at `PageLoadEvent::Started` or after 1,000 ms (D-57 point 5 status note), and Rust records `windowShown` with `revealedBy`. The baseline above ended DS1 at `windowCreated`, before the Linux window was visible. WP-0.4h measured `windowCreated` to `windowShown` at 49 to 77 ms (nested KWin and Xephyr, software rendering) on top of a DS1 median of 98 ms at `windowCreated`, so DS1 at `windowShown` is expected near 150 to 175 ms against the 200 ms warm budget. The DS1 metric of `tools/performance-lab/startup_metrics.py` moves to `windowShown` on Linux, and the WP-3.3 re-measure records it. Between `windowShown` and the splash paint, 2 to 4 canvas-only frames remain (30 to 60 ms); DS5 counts none of them, and they stay (D-57 point 5 status note).

## 4. Desktop UI, memory and idle

| Id | Metric | Budget | How |
|---|---|---|---|
| DU1 | Frame interval while scrolling the 400,000-entry transfer table during a transfer at full speed | 95th percentile at most 16.7 ms; no frame over 50 ms | `requestAnimationFrame` intervals in a test build on both WebViews. On WebView2 also long animation frame entries (Chromium 123 and later). WebKitGTK 2.54 has neither long animation frame nor long task entries, so the code checks `PerformanceObserver.supportedEntryTypes` first |
| DU2 | Click on a sidebar item until the next frame shows that route | At most 100 ms | Event to frame, in a test build |
| DU3 | Memory 60 seconds after DS4, no transfer | At most 300 MiB for the whole process tree (Rust and WebView processes); at most 50 MiB for the Rust process | Linux: PSS from `smaps_rollup`; Windows: private working set |
| DU4 | Frontend memory after 100 navigation cycles through every screen | JS heap within 5% of its size after the first cycle | WebView2 DevTools heap snapshot; WebKitGTK inspector |
| DU5 | CPU with the window open, idle, no transfer, 5 minutes | At most 1% of one core on average, whole tree | Process CPU time before and after |
| DU6 | CPU with the window hidden or minimized, 5 minutes | At most 0.3% of one core | Process CPU time before and after |
| DU7 | Initial JavaScript, raw size | Warning above 400 kB, error above 500 kB | Angular build budgets in `angular.json` |

## 5. Transfers

"Raw TCP" is the test-only `bench-link` command of `wdt-cli` and `jvm-peer`, and its twin in the Android benchmark build. It sends unencrypted bytes over the same number of TCP streams for a fixed time and gives the link's ceiling at the moment of the test. Every throughput run measures raw TCP on the same link directly before it.

| Id | Case | Budget |
|---|---|---|
| T1 | Desktop to desktop, gigabit Ethernet, one 5 GiB file, SSD to SSD | At least 100 MB/s, and at least 90% of raw TCP |
| T2 | Desktop to desktop, Wi-Fi 6 | At least 80% of raw TCP |
| T3 | Modern phone and desktop, both directions, Wi-Fi 5 or 6 | At least 80% of raw TCP |
| T4 | Legacy phone and desktop, both directions | At least 90% of the lower of raw TCP and the phone's combined encryption and hashing rate (experiment E6), measured with the threading of D-64 point 4: per stream, a cipher thread plus a stream worker that hashes, with the same stream count as the run |
| T5 | 10,000 files of 4 KiB, desktop to desktop over loopback, one SSD | At least 1,000 files per second |
| T6 | Accept until the first data chunk is on the wire, folder of 400,000 entries | At most 1 s on desktop and the modern phone; at most 2 s on the legacy phone |
| T7 | Loopback, 2 GiB sparse file, the four pairings of Rust and Kotlin | Trend; the WP-1.13 baseline sets a floor |
| T8 | CPU time per GiB on sender and receiver | Trend, reported with every throughput run |

## 6. Android

Cold start: the process is not running (`am force-stop` before each run). Warm start: the process is alive and the activity is created again.

- Time to initial display is the `TotalTime` of `am start -W` on both API levels. API 19 prints no `WaitTime` line, which is not used.
- Time to full display ends at the startup marker. When Nearby shows its first state from the core, the host activity of each flavor writes one info line to the log with the tag `WdtStartup` and the message `fullyDrawn`. It then calls `reportFullyDrawn()` of `androidx.activity.ComponentActivity`. AS2 is the log time of the marker minus the log time of the system's `START u0` line for the launch intent, read with `logcat -v threadtime`, on both flavors and both API levels. The tag of the `START u0` line differs between API levels; WP-2.12 records both.
- The platform method `Activity.reportFullyDrawn()` throws `SecurityException` on API 19, because it needs `UPDATE_DEVICE_STATS`, which no app holds. The app crashes. The `androidx.activity` method calls the platform method only above API 19, or on API 19 when that permission is granted. So the app never calls the platform method directly. On the modern flavor, Macrobenchmark's time to full display comes from the same call.

| Id | Metric | Modern (RD-AM) | Legacy (RD-A19) |
|---|---|---|---|
| AS1 | Cold start to initial display | 700 ms | 1,500 ms |
| AS2 | Cold start to full display | 1,200 ms | 2,500 ms |
| AS3 | Warm start to initial display | 300 ms | 600 ms |
| AS4 | Launch window | Canvas color, never white | Canvas color, never white |
| AU1 | Janky frames (over 16.7 ms): Nearby scroll, the file manager with 10,000 entries on API 19 to 29, the transfer screen during a transfer | At most 5% | At most 10% |
| AU2 | Total PSS on Nearby, idle | At most 100 MiB | At most 60 MiB |
| AU3 | Total PSS during a 5 GiB transfer | At most AU2 plus 30 MiB | At most AU2 plus 30 MiB |
| AB1 | Wake lock and Wi-Fi lock | Released within 5 seconds of a terminal state; none held while no transfer runs | Same |
| AB2 | Idle, not visible, no transfer, screen off, 1 hour | No wake lock, alarm or job of the app | Same |
| AB3 | Visible receiver (foreground service, D-23), screen off, 1 hour | At most 2% of battery capacity | Reported, no budget until H1 |
| AB4 | Energy per GiB received over Wi-Fi | Trend from H1 to H4 | Trend from H1 to H4 |

AS4 works in both flavors from API 19 on: the launch theme's window background is the canvas color. On API 31 and later the system splash screen takes the same color. An instrumented test checks the theme attribute on both API levels.

AU1 counts frames longer than 16.7 ms. The harness computes the share from `dumpsys gfxinfo` on both levels:

- API 23 and later: the `framestats` rows, from the intended vsync to the completed frame.
- API 19: `setprop debug.hwui.profile true`, then an app restart. The output has a table `Profile data in ms` with three columns per frame, Draw, Process and Execute. It has no frame stats and no janky-frame counter. A frame counts as janky when its three values add up to more than 16.7 ms. These columns cover drawing and rendering only, so an API 19 figure is not comparable with an API 23 one; baselines and budgets are kept per API level. WP-2.12 finds how many rows the table keeps, so that the harness reads it often enough during an interaction. The H1 device report checks that `setprop` works without root on RD-A19, because the emulator shell runs as root. Without the table the report says "AU1 not measurable" instead of a number.

On the modern flavor, Macrobenchmark's frame timing adds detail on a physical phone (section 8). AB1 and AB2 are instrumented tests on both emulators. AB3 and AB4 need the owner's phones, because emulators have no real battery. They use `dumpsys batterystats`, which exists on API 19 with less detail than on API 21 and later: it has no `--charged` option and no full wake history.

## 7. Build sizes

| Id | Metric | Budget |
|---|---|---|
| B1 | Method references in the legacy release APK | Warning above 60,000; more than one dex file fails the build (D-55) |
| B2 | APK sizes, desktop installers, the release binary | Trend, 5% |

## 8. Profiling tools

| Area | Tools | Facts and limits |
|---|---|---|
| Desktop startup | Startup marks (D-57), `performance-lab desktop-startup`, FFmpeg screen recording (section 3) | FFmpeg is an external program (D-44). The Debian build is a GPL build. Recording on Windows runners is unverified |
| Rust CPU | `cargo flamegraph` 0.6.15: `perf` on Linux, `blondie` on Windows. Windows Performance Recorder and Analyzer. `tracing` spans written as Chrome trace JSON by `tracing-chrome` in a profiling build, opened in the Perfetto UI. `samply` as a second sampling profiler | `cargo flamegraph` contains `inferno` (CDDL-1.0) and `perf` is GPL-2.0. Both are external tools installed outside the workspace lock file (D-44). The profiled release build needs debug info (`CARGO_PROFILE_RELEASE_DEBUG=true`), and `--no-rosegment` when it links with lld or mold. `tracing-flame` has had no release since 2021 and is not used. `samply`, `blondie` and the Windows tools were not run |
| Rust micro-benchmarks | `criterion` 0.8.2, already in the baseline | Its dependency tree has only permissive licenses. WP-1.13 first runs the suite 5 times on each runner class. If the medians of those runs differ by more than 5%, half the tolerance, the Linux trend uses `gungraun` 0.20.1 instruction counts instead, which start Valgrind (GPL-2.0) as an external program (D-44). Valgrind does not run on Windows; if the Windows spread is too wide as well, WP-1.13 reports it to the architect before that trend check is turned on. `divan` has had no release for 20 months and is not used |
| Kotlin micro-benchmarks on the JVM | JMH 1.37 through the Gradle plugin `me.champeau.jmh` 0.7.4 (Apache-2.0), in `jmh` source sets of the `core/*` modules | Probe: Gradle 9.8.1, Kotlin 2.5.0, the JDK 17 toolchain and the configuration cache all work. Benchmark classes need a named package. JMH is GPL-2.0 with the Classpath exception and stays in `jmh` configurations (D-44). It runs on the JVM, not on Android; API 19 behavior comes from the emulator runs. `kotlinx-benchmark` runs JMH underneath and is not used |
| Android modern | Macrobenchmark 1.5.0 (startup, frame timing, time to full display), Perfetto, Android Studio profilers, Baseline Profiles with `profileinstaller` 1.4.1 | Macrobenchmark needs minSdk 24, a separate `com.android.test` module and a profileable or non-debuggable target. It refuses emulators, so it runs on physical phones only; the emulator trends use the adb commands of the harness. Perfetto system tracing needs API 28. Baseline Profiles act from API 24; on API 24 to 27 `profileinstaller` installs them. A committed text profile kept the release APK byte for byte identical in the probe, so the profile is a reviewed source file. The D-45 point 7 check stays the final authority. Generating a profile is a measurement on a device and is not deterministic |
| Android legacy (API 19) | `am start -W`, the startup marker (section 6), `dumpsys gfxinfo` with `debug.hwui.profile`, `dumpsys meminfo`, `dumpsys batterystats`, Traceview method tracing with `am profile start` and `am profile stop` | The platform `reportFullyDrawn` crashes the app (section 6). `gfxinfo` gives Draw, Process and Execute per frame only. Method tracing has no sampling mode on API 19 and a large overhead, so its timings are only good for comparisons. `atrace` has no `app` category, and on the emulator it captured no `androidx.tracing` section. The section calls are harmless; whether a real phone shows them is unverified. `systrace` is no longer in Platform-Tools. Baseline Profiles change nothing on API 19 to 23 |
| Desktop frontend | WebView2 DevTools and the WebKitGTK Web Inspector, opened with `open_devtools()` in debug builds or with Tauri's `devtools` feature. The Angular DevTools profiler on the development build (`ng serve`) in Chrome or Firefox | Angular DevTools is a Chrome and Firefox extension and supports development builds only. Loading it into WebView2 needs an unpacked extension and is not a supported path, so it is not used inside the app. For long tasks and long animation frames see DU1 |

A work package adds a tool only after the researcher has recorded its version row in `docs/research/VERSION_BASELINE.md`. The work package brief asks for that row.

## 9. Where results live

| What | Where |
|---|---|
| Harness and scenarios | `tools/performance-lab/` |
| Committed baselines per runner class | `tools/performance-lab/baselines/` |
| Nightly results | CI artifacts, JSON and Markdown |
| Checkpoint, gate and first-baseline reports | `docs/testing/performance/<date>-<scope>.md` |
| Confirmed and revised budgets | Section 10 of this document, and status notes on D-58 |

## 10. Baselines and revisions

| Date | Budgets | Change | Report |
|---|---|---|---|
| 2026-12-15 | DS1 to DS5, warm | Confirmed unchanged on the agent host (section 3). Re-measured after WP-3.3 | `docs/testing/performance/desktop-startup-baseline.md`, `desktop-startup-baseline-recording.md`, `desktop-startup-budget-proposal.md` |
| 2026-12-15 | DS1 to DS5, cold | Not measured (Q-22); initial values stay until the first cold run in CI or at H2 | none |
