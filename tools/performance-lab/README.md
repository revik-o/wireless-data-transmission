# Performance lab

The harness of D-58. Python 3 standard library only. The style gate applies: no comments, full names. Budgets: `docs/architecture/PERFORMANCE.md`. Baselines and reports: `docs/testing/performance/`.

WP-0.4e adds the first command, `desktop-startup`. Later work packages add throughput (WP-1.13), Android startup (WP-2.12) and desktop UI (WP-3.10) as further commands.

## Layout

```
tools/performance-lab/
  performance_lab.py       command line
  startup_trace.py         reads the JSON lines written under WDT_STARTUP_TRACE, from text or from a file
  startup_metrics.py       DS1 to DS4: end mark per platform, warm and cold budget
  startup_sample.py        marks to milliseconds after the spawn reading, failure reasons
  sample_statistics.py     median and nearest-rank percentile
  startup_runner.py        starts the app once, waits for mainInterfaceInteractive, stops it by process id; an unsupported platform fails before the app starts
  frame_recorder.py        starts and stops the FFmpeg x11grab process, pairs frames with timestamps
  frame_analysis.py        window first frame, first non-canvas frame, light-frame count (pure functions)
  startup_evaluation.py    budget checks (median and 90th percentile), DS5 and the DS2 cross-check
  startup_report.py        JSON and Markdown
  host_description.py      CPU, memory, operating system, display server, WebView version
  x11_display.py           screen size and server of an X display (xdpyinfo)
  tests/                   unit tests with fixture traces and synthetic frames
```

Waiting for a condition, stopping a process and naming the platform come from `tools/python-support` (its README says how a tool finds it).

## Commands

```
python3 tools/performance-lab/performance_lab.py desktop-startup \
  --binary desktop/target/release/wdt-desktop --runs 20 \
  --display :9 --output-directory docs/testing/performance --report-name desktop-startup-baseline \
  --build-description "cargo tauri build --no-bundle (release)"
```

Unit tests:

```
cd tools/performance-lab && python3 -B -m unittest discover -s tests -t .
```

| Option | Meaning |
|---|---|
| `--binary` | The desktop build. Default `desktop/target/release/wdt-desktop` |
| `--runs` | Samples. Default 20 (PERFORMANCE.md section 1) |
| `--start-kind` | `warm` or `cold`. It selects the budget column. The harness does not drop the page cache: a cold run is one the caller starts after an OS restart or a cache drop |
| `--display` | Required. The X display the window opens on. It must differ from the session's own `DISPLAY`: use a spare Xephyr, so the window never opens on a desktop in use and the recorded change rectangle stays clean |
| `--environment NAME=VALUE` | Extra variables for the app, repeatable, recorded in the report. Under Xephyr add `WEBKIT_DISABLE_DMABUF_RENDERER=1` and `LIBGL_ALWAYS_SOFTWARE=1` |
| `--record` | FFmpeg `x11grab` at 60 frames per second, app under `GDK_BACKEND=x11`. Checks DS5 and cross-checks DS2 |
| `--recording-scale-divisor` | The recording is scaled down by area averaging before it is analysed. Default 2 |
| `--splash-tolerance-milliseconds` | Allowed gap between DS2 and the first non-canvas frame. Default 100 |
| `--trace-directory` | Keeps every run's startup trace as `run-NN.jsonl` |
| `--output-directory`, `--report-name` | Where `<name>.json` and `<name>.md` go |

Exit code 0: every check passed. 1: a budget, a run or a frame check failed. 2: usage error.

## What one run does

1. With `--record`, FFmpeg starts first, and the run waits for its first frame. That frame shows the desktop without the window and is the reference for the analysis.
2. The harness reads `CLOCK_MONOTONIC`, then spawns the app with `WDT_STARTUP_TRACE` set to a new file, a new empty `XDG_CONFIG_HOME` (so the window has the default first-run size) and the caller's variables. WebKit caches stay in place: that is what makes the start warm.
3. It waits for the `mainInterfaceInteractive` mark, with a timeout, by reading the trace. It never sleeps for a fixed time.
4. With `--record` it waits until a frame later than that mark plus the 150 ms fade is recorded, then stops FFmpeg with SIGINT.
5. It stops the app with SIGTERM and waits for the process, which also frees the single instance lock.
6. DS1 to DS4 are the trace marks minus the spawn reading. DS1 ends at `windowShown` on Linux, where the window is created hidden and Rust records the mark with its `revealedBy` field when the window becomes visible. On Windows DS1 ends at `windowCreated`, because the window is visible at creation and `windowShown` there comes from a `show()` that changes nothing (D-57 point 11, status note of 2026-12-22). The platform is the platform of the run (`sys.platform`), resolved once before any run starts; the report names it. DS2 is the `firstContentfulPaint` mark as the application placed it on the monotonic clock (D-57 point 11).

A budget is met when both the median and the 90th percentile are within it (PERFORMANCE.md section 1). A run fails when the trace lacks a mark of DS1 to DS4 (on Linux a trace without `windowShown` fails, and DS1 never falls back to `windowCreated`), has a `windowShown` mark on Linux without `revealedBy`, has any `contentSecurityPolicyViolation` entry, or never reaches `mainInterfaceInteractive`. A failed run still counts in the statistics when its marks exist, and fails the command.

## Recording analysis

FFmpeg is an external program, run as a separate process and never linked or bundled (D-44). The recording is a gray plane of the whole screen. Frame times come from FFmpeg's `showinfo` timestamps (wall clock), converted to the monotonic clock with one pair of clock readings taken when FFmpeg starts.

- Frames are paired with timestamps in order, so FFmpeg runs with `-fps_mode passthrough` (no duplicated frames). A recording whose frame and timestamp counts differ (one trailing partial frame allowed) fails the run.
- Window first frame: the first frame in which at least 5% of the screen differs from the reference frame. The window rectangle is the bounding box of the differing pixels three frames later.
- First non-canvas frame: the first later frame in which at least 0.1% of the rectangle differs from the window's first frame. It is compared with DS2.
- Light frame: more than 2% of the rectangle has a gray value of 188 or more. 188 is the 8-bit gray whose linear relative luminance is 50% (0.5 linear is 0.7354 encoded, 187.5 of 255). FFmpeg's gray plane is the encoded luma, so the threshold is exact for gray and a close approximation for saturated colors. The area averaging of the downscale can only lower the share of thin light lines, never raise it.
- DS5 counts light frames from the window's first frame until DS4 plus 150 ms. The budget is zero.

Precision: frames are 16.7 ms apart, and a light frame that lasts less than one frame interval can fall between two captured frames. A white native window background is visible for several frames and is always caught (checked in WP-0.4e).

## Fault checks

The checks of WP-0.4e use a debug build, because the debug hooks do not exist in release builds (`cargo tauri build --debug --no-bundle`):

| Fault | How | Expected |
|---|---|---|
| Slow window creation | `--environment WDT_DEBUG_WINDOW_DELAY_MILLISECONDS=300` | DS1 over budget, exit code 1 |
| White window background | a test build with `CanvasColor` set to white, run with `--record` | DS5 fails |
| `style` attribute | a test build with `style="color: red"` in a component template | every run fails on `contentSecurityPolicyViolation` |

## Known limits

- Linux and X11 only. Windows measurement (`gdigrab`) is checked at H2 on RD-W.
- Reports of the agent host are for trends and for the budgets of the agent host (PERFORMANCE.md section 2). They do not replace a reference device.
