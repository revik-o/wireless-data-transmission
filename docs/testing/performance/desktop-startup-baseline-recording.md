# Desktop startup: warm start, pass

Started at 2026-12-15T16:27:00+00:00. Times run from a CLOCK_MONOTONIC reading just before the process is spawned.

## Build and settings

| Item | Value |
|---|---|
| Build | release, cd desktop && cargo tauri build --no-bundle |
| Binary | `desktop/target/release/wdt-desktop` |
| Binary size | 18442056 bytes |
| Binary SHA-256 | `cb2ae2f450eb643e3340316bae8e5750c8451bd4dd92febc742f209482d48a37` |
| Runs | 5 |
| Recording | yes |
| Extra environment | `GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 WEBKIT_DISABLE_DMABUF_RENDERER=1` |

## Host

| Item | Value |
|---|---|
| CPU | AMD Ryzen 7 7735U with Radeon Graphics, 16 logical cores |
| Memory | 31338 MiB |
| Operating system | Debian GNU/Linux 13 (trixie), kernel 6.12.121+deb13-amd64 |
| Display server | measuredDisplay :9, xServerVendor The X.Org Foundation, xServerRelease 12101016, screenWidthPixels 1600, screenHeightPixels 1000, windowManager KWin, sessionType wayland, graphicalBackendOverride x11 |
| WebView | WebKitGTK development package 2.54.3 (pkg-config webkit2gtk-4.1) |

## Results in milliseconds

| Id | Metric | Budget | Median | 90th percentile | Minimum | Maximum | Budget check |
|---|---|---|---|---|---|---|---|
| DS1 | Time to window | 200 | 118 | 125 | 114 | 125 | within |
| DS2 | Time to first splash frame | 400 | 227 | 234 | 216 | 234 | within |
| DS3 | Time to window controls | 700 | 266 | 274 | 243 | 274 | within |
| DS4 | Time to interactive main UI | 1000 | 456 | 473 | 438 | 473 | within |

## Runs

| Run | DS1 | DS2 | DS3 | DS4 | Failures |
|---|---|---|---|---|---|
| 1 | 118 | 234 | 274 | 473 | none |
| 2 | 115 | 216 | 243 | 438 | none |
| 3 | 122 | 227 | 266 | 456 | none |
| 4 | 125 | 230 | 269 | 458 | none |
| 5 | 114 | 221 | 260 | 448 | none |

## Recording (DS5 and the DS2 cross-check)

| Run | First window frame | First non-canvas frame | Frame minus DS2 | Frames examined | Light frames | Largest light share % |
|---|---|---|---|---|---|---|
| 1 | 164 | 247 | 12 | 28 | 0 | 0.46 |
| 2 | 147 | 231 | 15 | 27 | 0 | 0.46 |
| 3 | 147 | 231 | 4 | 28 | 0 | 0.46 |
| 4 | 147 | 247 | 17 | 28 | 0 | 0.46 |
| 5 | 147 | 230 | 9 | 28 | 0 | 0.46 |

## Failures

None.
