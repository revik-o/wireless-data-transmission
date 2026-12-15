# Desktop startup: warm start, pass

Started at 2026-12-15T16:21:05+00:00. Times run from a CLOCK_MONOTONIC reading just before the process is spawned.

## Build and settings

| Item | Value |
|---|---|
| Build | release, cd desktop && cargo tauri build --no-bundle |
| Binary | `desktop/target/release/wdt-desktop` |
| Binary size | 18442056 bytes |
| Binary SHA-256 | `cb2ae2f450eb643e3340316bae8e5750c8451bd4dd92febc742f209482d48a37` |
| Runs | 20 |
| Recording | no |
| Extra environment | `GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 WEBKIT_DISABLE_DMABUF_RENDERER=1` |

## Host

| Item | Value |
|---|---|
| CPU | AMD Ryzen 7 7735U with Radeon Graphics, 16 logical cores |
| Memory | 31338 MiB |
| Operating system | Debian GNU/Linux 13 (trixie), kernel 6.12.121+deb13-amd64 |
| Display server | measuredDisplay :9, xServerVendor The X.Org Foundation, xServerRelease 12101016, screenWidthPixels 1600, screenHeightPixels 1000, windowManager KWin, sessionType wayland, graphicalBackendOverride x11 |
| WebView | WebKitGTK 2.54.3 (webkit2gtk-4.1) |

## Results in milliseconds

| Id | Metric | Budget | Median | 90th percentile | Minimum | Maximum | Budget check |
|---|---|---|---|---|---|---|---|
| DS1 | Time to window | 200 | 114 | 118 | 111 | 120 | within |
| DS2 | Time to first splash frame | 400 | 211 | 217 | 200 | 237 | within |
| DS3 | Time to window controls | 700 | 242 | 250 | 230 | 263 | within |
| DS4 | Time to interactive main UI | 1000 | 433 | 444 | 422 | 456 | within |

## Runs

| Run | DS1 | DS2 | DS3 | DS4 | Failures |
|---|---|---|---|---|---|
| 1 | 113 | 237 | 263 | 456 | none |
| 2 | 114 | 216 | 242 | 437 | none |
| 3 | 112 | 207 | 238 | 427 | none |
| 4 | 111 | 216 | 250 | 444 | none |
| 5 | 113 | 225 | 256 | 451 | none |
| 6 | 111 | 207 | 237 | 426 | none |
| 7 | 116 | 217 | 242 | 438 | none |
| 8 | 120 | 216 | 246 | 439 | none |
| 9 | 116 | 208 | 247 | 441 | none |
| 10 | 117 | 210 | 241 | 428 | none |
| 11 | 115 | 213 | 244 | 431 | none |
| 12 | 111 | 204 | 242 | 430 | none |
| 13 | 118 | 209 | 236 | 429 | none |
| 14 | 112 | 209 | 235 | 428 | none |
| 15 | 118 | 216 | 250 | 444 | none |
| 16 | 113 | 213 | 242 | 436 | none |
| 17 | 112 | 203 | 235 | 422 | none |
| 18 | 115 | 207 | 238 | 425 | none |
| 19 | 113 | 200 | 230 | 423 | none |
| 20 | 119 | 213 | 246 | 434 | none |

## Failures

None.
