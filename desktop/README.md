# desktop

Cargo workspace of the WDT desktop app for Windows 10 and 11 and for Linux (X11 and Wayland).

## Layout

- `crates/*`: the Rust crates `wdt-eventstream`, `wdt-protocol`, `wdt-crypto`, `wdt-session`, `wdt-discovery`, `wdt-transfer`, `wdt-simulation`, `wdt-storage`, `wdt-clipboard`, `wdt-telephony`, `wdt-shell-integration`, `wdt-window-chrome`, `wdt-platform-clock`, `wdt-node`, `wdt-cli` and `wdt-ipc-contract`. The responsibility of each one is in `docs/architecture/ARCHITECTURE.md`, section 3.
- `src-tauri/`: the Tauri 2 app, crate `wdt-desktop` (work package WP-0.4c). The release binary comes only from `cargo tauri build`: a plain `cargo build --release` stops with a compile error (D-62).
- `frontend/`: the Angular app (work package WP-0.4b). `frontend/src/app/bridge/generated/ipc-contract.ts` is generated and is the only file there that Rust writes.

## Commands

| Purpose | Command |
|---|---|
| Tests, lint and format check | `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check` |
| Regenerate the TypeScript bindings | `cd desktop && cargo run -p wdt-ipc-contract --bin export-ipc-contract` |
| Reference peer version | `cd desktop && cargo run -p wdt-cli -- --version` |
| Install the Tauri command line tool once | `cargo install tauri-cli --version 2.13.1 --locked` |
| Run the app in development mode (starts `ng serve` on port 4200 and uses the development policy) | `cd desktop && cargo tauri dev` |
| Build the app in debug mode (runs `npm run build` in `frontend/` first, no installer) | `cd desktop && cargo tauri build --debug` |

`wdt-ipc-contract` has two tests: one fails when the committed bindings differ from a fresh export, the other fails when the file contains `//` or `/*`. Run the regenerate command after changing any type in that crate. Never edit the generated file by hand.

## Prerequisites

Rust comes from `rustup` and `desktop/rust-toolchain.toml` pins it. Node.js is needed for the Angular app (see `docs/research/VERSION_BASELINE.md` for the versions). Run `npm ci --ignore-scripts` once in `frontend/`. The sources of every line below are in `docs/research/DEVELOPER_PREREQUISITES.md`.

Debian 13:

```
sudo apt update
sudo apt install pkg-config build-essential curl wget file libwebkit2gtk-4.1-dev libgtk-3-dev librsvg2-dev libdbus-1-dev libssl-dev libxdo-dev
```

Arch Linux:

```
sudo pacman -Syu
sudo pacman -S --needed webkit2gtk-4.1 base-devel curl wget file openssl appmenu-gtk-module dbus librsvg xdotool
```

Fedora:

```
sudo dnf check-update
sudo dnf install webkit2gtk4.1-devel openssl-devel curl wget2-wget file librsvg2-devel libxdo-devel gtk3-devel dbus-devel pkgconf-pkg-config gcc gcc-c++ make
```

Windows 10 and 11:

- Visual Studio Build Tools with the workload "Desktop development with C++" (`Microsoft.VisualStudio.Workload.VCTools`) and a Windows SDK.
- The MSVC Rust toolchain (`rustup default stable-msvc`).
- The WebView2 runtime, which Windows 11 and almost every Windows 10 machine already has.

Platforms on which the app was actually built and run so far: Debian 13 only (X11, through a nested X server). Arch Linux, Fedora and Windows are listed from the package indexes and the Tauri documentation and have not been built.

## Startup trace

Set `WDT_STARTUP_TRACE` to a file path and the app writes one JSON line per startup mark to that file, replacing the content of an earlier regular file; a symbolic link or another kind of file is refused. At most 256 entries are kept. Each line has `mark` and `monotonicNanoseconds`, the reading of the system monotonic clock (`CLOCK_MONOTONIC` on Linux, `QueryPerformanceCounter` on Windows, read by `wdt-platform-clock`, the only crate in the workspace that may contain `unsafe` code, D-59). A content security policy violation also carries `violatedDirective` and `blockedResource`. The marks are `processEntered`, `settingsRead`, `windowCreated`, `pageLoadStarted`, `nodeReady`, `translationsLoaded`, `applicationBootstrapped`, `titleBarRendered`, `mainInterfaceInteractive`, `firstContentfulPaint` and `contentSecurityPolicyViolation`. The meaning of each mark is in `docs/architecture/DECISIONS.md` D-57 point 11. Without the variable the marks stay in memory only.

## Debug hooks

Debug builds read two more variables. Release builds ignore them.

- `WDT_DEBUG_NODE_START`: `delay:<milliseconds>` keeps the backend readiness at `starting` for that time, `fail:<errorCode>` makes it `failed` with that code.
- `WDT_DEBUG_WATCHDOG_MILLISECONDS`: replaces the 20 second startup watchdog, which shows the native dialog when the backend is still starting or the frontend has not reported that it bootstrapped.

## Settings file

The app reads one JSON file, `settings.json`, in its configuration folder (`~/.config/com.revik.wdt/` on Linux, `%APPDATA%\com.revik.wdt\` on Windows) before it creates the window. It holds `language` (`system`, `english`, `russian` or `ukrainian`) and `window` (size and position in logical pixels, and whether the window was maximized). A missing or unreadable file gives the defaults. The window geometry is written when the window is closed.
