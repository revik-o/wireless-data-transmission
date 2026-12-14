# Performance budgets and measurement

Owner: `wdt-architect`. Decisions: D-58 (budgets, checks and process) and D-57 (desktop cold start). This document does not repeat the reliability service levels. Engine working memory, recovery time and leak limits stay in `docs/testing/TRANSFER_RELIABILITY.md` section 8.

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
| DS1 | Time to window | `windowCreated` | 200 ms | 600 ms |
| DS2 | Time to first splash frame | First contentful paint, cross-checked with the screen recording | 400 ms | 1,200 ms |
| DS3 | Time to window controls | `titleBarRendered` | 700 ms | 1,800 ms |
| DS4 | Time to interactive main UI | `mainInterfaceInteractive` | 1,000 ms | 2,500 ms |
| DS5 | Light frames during startup | Recording from the window's first frame until DS4 plus the fade | 0 frames | 0 frames |

A light frame is one in which more than 2% of the window's pixels have a relative luminance above 50%. The splash logo, the product name and the title bar lockup together stay well below that share, and a white WebView frame fills nearly all of it. The recording runs at 60 frames per second: on Linux with `ffmpeg` on X11 or Xvfb, and on Windows with `ffmpeg` desktop capture (verify the license terms of the build used and its availability on the CI runners). The measured window has the default first-run size.

## 4. Desktop UI, memory and idle

| Id | Metric | Budget | How |
|---|---|---|---|
| DU1 | Frame interval while scrolling the 400,000-entry transfer table during a transfer at full speed | 95th percentile at most 16.7 ms; no frame over 50 ms | `requestAnimationFrame` intervals in a test build on both WebViews; on WebView2, also long animation frame entries (verify) |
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
| T4 | Legacy phone and desktop, both directions | At least 90% of the lower of raw TCP and the phone's combined encryption and hashing rate (experiment E6) |
| T5 | 10,000 files of 4 KiB, desktop to desktop over loopback, one SSD | At least 1,000 files per second |
| T6 | Accept until the first data chunk is on the wire, folder of 400,000 entries | At most 1 s on desktop and the modern phone; at most 2 s on the legacy phone |
| T7 | Loopback, 2 GiB sparse file, the four pairings of Rust and Kotlin | Trend; the WP-1.13 baseline sets a floor |
| T8 | CPU time per GiB on sender and receiver | Trend, reported with every throughput run |

## 6. Android

Cold start: the process is not running (`am force-stop` before each run). Warm start: the process is alive and the activity is created again. Time to initial display is the `TotalTime` of `am start -W`. Time to full display is the logcat line of `Activity.reportFullyDrawn`, which the app calls when Nearby shows its first state from the core. Both tools exist on API 19 and API 37.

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

AU1 uses `dumpsys gfxinfo` frame data on both levels: on API 19 with `debug.hwui.profile` set, and on API 23 and later with `framestats` (verify the API 19 output). On the modern flavor, Macrobenchmark's frame timing metric adds detail. AB1 and AB2 are instrumented tests on both emulators. AB3 and AB4 need the owner's phones, because emulators have no real battery. They use `dumpsys batterystats`, which exists on API 19 with less detail than on API 21 and later.

## 7. Build sizes

| Id | Metric | Budget |
|---|---|---|
| B1 | Method references in the legacy release APK | Warning above 60,000; more than one dex file fails the build (D-55) |
| B2 | APK sizes, desktop installers, the release binary | Trend, 5% |

## 8. Profiling tools

| Area | Tools | Research needed |
|---|---|---|
| Desktop startup | Startup marks (D-57), `performance-lab desktop-startup`, screen recording | `ffmpeg` capture on the CI runners |
| Rust CPU | `perf` with flame graphs on Linux, Windows Performance Recorder and Analyzer, `tracing` spans | Flame graph tools: version and license |
| Rust micro-benchmarks | A benchmark crate | Which crate, version, license |
| Desktop frontend | WebView2 DevTools (performance and memory), the WebKitGTK Web Inspector in debug builds, the Angular DevTools profiler | Whether Angular DevTools works inside WebView2 |
| Kotlin micro-benchmarks on the JVM | JMH through a Gradle plugin | Plugin, version, license, Gradle 9 support |
| Android modern | Macrobenchmark, Perfetto, Android Studio profilers, Baseline Profiles | Minimum API levels; whether Baseline Profiles keep the reproducible build of D-45 point 7 |
| Android legacy (API 19) | `am start -W`, `reportFullyDrawn`, `dumpsys gfxinfo`, `dumpsys meminfo`, `dumpsys batterystats`, Traceview method tracing, systrace with `androidx.tracing` sections | Each tool's behavior on API 19 |

A work package adds a tool only after the researcher has recorded it in `docs/research/VERSION_BASELINE.md`.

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
