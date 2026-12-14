# WDT v2.0.0 master plan

Audience: the orchestrator agent, every subagent, and the project owner. Status lives in `STATUS.md`, not here. This file changes only when scope changes, and then through the architect.

## 1. Goal

Ship WDT v2.0.0: a fast, private, device-to-device way to move files, folders, clipboard items and call events between Android (4.4 to 17), Windows and Linux. No accounts, no cloud, no messenger in the middle. Everything in `app-refs/` is in scope, plus calls on the computer and deep integration with each operating system.

## 2. Feature scope

| Area | Features | Reference |
|---|---|---|
| Nearby | Live device list with platform, network, trust and status; refresh; offline trusted devices with last seen; active transfer on the list; pair a new device | `android-*/01-nearby.png`, `desktop-windows/01-nearby.png` |
| Send | Send sheet (files, folder, photos and videos, clipboard, built-in file manager); share sheet target; Direct Share and sharing shortcuts per trusted device; drag and drop on desktop; folder streaming | legacy 02, 03, 04; modern 02; tablet 02; desktop 01 |
| Transfer | Progress with ring or bar, speed, ETA, files sent, elapsed; pause, resume, cancel; per-file list; parallel streams; verified chunks; resume after drops and restarts; history | legacy 05; desktop 03 |
| Receive | Incoming request with sender, items, size, save location, free space; SAS for new devices; trust and always accept; auto-accept trusted | legacy 06; desktop 02 |
| Pairing | Show QR code, scan QR code, SAS confirmation, trusted device list with fingerprints, remove, export public keys | legacy 08; desktop 05 |
| Clipboard | Sync with trusted devices; history with filters (links, text, images, code); open, copy, share, save; Android 10+ one-tap flows; link handling options; never sync passwords | legacy 07; modern 03; desktop 04 |
| Settings | Device name; theme dark, light or system; launch at sign-in; visibility everyone, trusted only or hidden; save location; auto-accept; clipboard options; relay; port; Quick Share compatibility | legacy 09; desktop 06 |
| Calls (new) | Incoming call on the computer with caller name and number; answer, decline, silence, reply by SMS; call audio on Linux through Bluetooth hands-free | `docs/features/CALLS.md` |
| OS integration (new) | Context menus, Send To, share targets, text selection, Quick Settings tile, app shortcuts, tray, global shortcut, file manager actions | `docs/features/OS_INTEGRATION.md` |
| Extras | Quick Share compatibility, internet relay, export keys | desktop 06, 05; modern 01 |

## 3. How we deliver

1. Protocol and cores first, UI second. The two implementations must interoperate headless before any screen exists.
2. KitKat parity is tested continuously: every Android work package builds both flavors, and the emulator matrix includes API 19.
3. Work packages are small: one module or one screen group, ideally under 1,500 changed lines.
4. CI is the judge. A red run on `v2.0.0-AI-agents` stops the line for its lane until the fix is pushed.
5. Real hardware is the owner's job at four short checkpoints (H1 to H4). Automation cannot cover Wi-Fi multicast on real routers, real Bluetooth, or old phone performance.
6. One branch (D-24). Agents work only on `v2.0.0-AI-agents`; each reviewed work package becomes one commit. `main` receives code only through promotion pull requests P1 to P3, opened after the owner passes H2, H3 and H4, and merged by the owner. H1 is a test-only checkpoint without promotion.
7. Reliability is built in, not added at the end (D-25). The transfer lab grows with the engine, and its exit criteria (`docs/testing/TRANSFER_RELIABILITY.md` section 9) are part of every phase exit from Phase 0 on.

Critical path: Phase 0, then Phase 1, then Phases 2 and 3 in parallel, then H1 and H2, then Phase 4, then Phases 5 and 6 in parallel, then H3, Phase 7, Phase 8 and H4.

Tags on work packages decide the review gates: `security` adds the security reviewer, `ui` adds the design reviewer, `protocol` requires the architect to update the spec first.

---

## Phase 0: Foundations and spikes

Exit: both platforms build in CI, the style gate runs in CI, version baseline written, every spike answered, the reliability lab runs its smoke scenario in CI, and decisions updated by the architect.

WP-0.1 and WP-0.2 can run in parallel. Spike code lives in `spikes/<id>/`, is excluded from the style gate, and is deleted after the decision, or rewritten to the rules if it is promoted into a real module.

**WP-0.1 Repository restructure.** Owner: devops.
- Remove `Android/` and `Windows/` from this branch. They stay in history and under tag `WDT-v2.0.0-dev`.
- Create the top-level layout from ARCHITECTURE.md. Keep `app-refs/`, `docs/`, `tools/`, `.claude/`.
- Root README with the project pitch, platform list and links to docs. Add `LICENSE` and `NOTICE` only after the owner answers Q-01.
- Acceptance: the tree matches the layout; `python3 tools/style-gate/style_gate.py check --all` passes.

**WP-0.2 Version baseline.** Owner: researcher. Depends on: none.
- Fill `docs/research/VERSION_BASELINE.md` for every planned tool and library: latest stable version, date, license, minimum SDK. For Android libraries, give the newest version that supports API 19 (legacy pin) and the latest (modern).
- Confirm compatible versions of Kotlin, the Metro compiler plugin, AGP, Gradle and the JDK.
- Choose the generator for TypeScript bindings of Rust types (for example tauri-specta or ts-rs) and confirm that it can emit output without comments.
- Acceptance: every library named in ARCHITECTURE.md and the agent files has an entry with a source link.

**WP-0.3 Android build skeleton.** Owner: devops, then android. Depends on: WP-0.2.
- Gradle wrapper, AGP, Kotlin, `build-logic` convention plugins, catalogs `libs` and `legacyLibs`, every module from ARCHITECTURE.md with one smoke test, flavors `legacy` and `modern`, Metro graph wiring one sample service, legacy multidex, lint, detekt and ktlint configured without comments.
- The app starts on API 19 (legacy, View placeholder) and API 37 (modern, Compose placeholder).
- Acceptance: both flavors assemble; unit tests pass; an instrumented smoke test passes on API 19 and API 37 emulators; the report includes APK sizes and the legacy dex method count.

**WP-0.4 Desktop skeleton.** Owner: rust, then angular. Depends on: WP-0.2.
- Cargo workspace with the crates from ARCHITECTURE.md (empty, with smoke tests), Tauri 2 app, Angular app (standalone, zoneless), one IPC command and one Channel round trip, bridge services skeleton, Vitest and Playwright configured, TypeScript bindings generation wired.
- Acceptance: Rust, frontend unit and e2e tests pass; CI produces Linux and Windows bundles.

**WP-0.5 CI pipelines.** Owner: devops. Depends on: WP-0.3, WP-0.4.
- Workflows: Android (both flavors: build, unit tests, lint), emulator (API 19 and 37, nightly, on pull requests into `main`, and by `workflow_dispatch`), desktop on Linux and Windows (fmt, clippy, tests, frontend lint and tests, bundle), interop (placeholder until WP-1.10), reliability lab (placeholder until WP-0.7), style gate on the pushed commits, supply chain (`cargo deny`, `npm audit`, Gradle license report). Triggers: push to `v2.0.0-AI-agents`, pull requests into `main`, nightly schedule, `workflow_dispatch`. Path filters skip builds for documentation-only pushes.
- Acceptance: a push to `v2.0.0-AI-agents` shows every push check; `gh workflow run` on `v2.0.0-AI-agents` shows the extended checks; the push pipeline finishes in under 25 minutes with warm caches.

**WP-0.6 Design token pipeline.** Owner: devops. Tags: `ui`. Depends on: WP-0.3, WP-0.4.
- `design/tokens.json` already holds the owner's Figma tokens with dark and light themes (DESIGN_TOKENS.md). Style Dictionary generates the Compose token object, Android XML resources (colors per theme with `values-night`, dimensions, text appearances) and SCSS custom properties for both themes, all without comments.
- Icons: `design/icons/*.svg` become Android vector drawables (AppCompat vector support for API 19 and 20) and an Angular icon set, generated, with full-word names.
- Fonts: Inter and JetBrains Mono files bundled for Android (AppCompat font resources) and desktop; the researcher records versions and licenses in VERSION_BASELINE.md.
- CI fails when generated files are stale.
- Acceptance: generated tokens compile and are used by the placeholder screens on all three UIs.

**WP-0.7 Transfer reliability lab foundation.** Owner: test. Depends on: WP-0.5, WP-0.S3.
- `tools/transfer-lab/` as described in its README: network namespaces joined by veth, Toxiproxy, optional netem with an explicit "skipped" result, process control, tmpfs and loop-mounted FAT32 images, the scenario format, the invariant checker for I1 to I6, JSON and Markdown reports, `trace_diff.py`.
- The JSON-lines trace schema from TRANSFER_RELIABILITY.md section 6, written by the S3 prototype peers.
- Evaluate `turmoil` for the Rust simulation layer and `kotlinx-coroutines-test` virtual time for Kotlin; record the choice in `docs/research/`.
- A CI job that runs the smoke scenario (link down and up during a large file) with the S3 prototype.
- Acceptance: the smoke scenario passes in CI and fails, with a readable report, when the prototype's resume is disabled.

**WP-0.S1 Spike: Noise on the JVM and KitKat.** Owner: android and rust. Tags: `security`. Depends on: WP-0.3, WP-0.4.
- Evaluate existing JVM Noise libraries; otherwise build a minimal Kotlin Noise XX on BouncyCastle primitives. It must pass the official vectors for `Noise_XX_25519_ChaChaPoly_SHA256`.
- Handshake Kotlin (JVM and API 19 emulator) against Rust `snow` over TCP.
- Measure ChaCha20-Poly1305 and BLAKE3 throughput on the JVM, the API 19 emulator and the API 37 emulator.
- Acceptance: vectors pass; cross-language handshake works; numbers recorded in `docs/research/spike-S1-noise.md` with a recommendation.

**WP-0.S2 Spike: discovery and local network access.** Owner: android and rust. Depends on: WP-0.3, WP-0.4.
- Multicast and broadcast beacons on Linux and Windows hosts; Android socket code with `MulticastLock`; the Android 17 `ACCESS_LOCAL_NETWORK` flow on an API 37 emulator (blocked without the permission, working with it).
- Acceptance: `docs/research/spike-S2-discovery.md` lists what works in CI and what needs checkpoint H1 on real Wi-Fi.

**WP-0.S3 Spike: transfer throughput.** Owner: rust and android. Depends on: WP-0.S1.
- Prototype of parallel chunked encrypted transfer with the `FramedConnection` designs of CROSS_LANGUAGE_NETWORKING.md: Rust to Rust on localhost, Kotlin (JVM) to Rust, and API 37 emulator to host. Try chunk sizes of 1, 4 and 8 MiB with 1, 2 and 4 streams.
- Measure the cost of flushing per chunk against per acknowledgement batch, and blocking `java.net` with coroutines on the API 19 emulator (experiments E1, E2, E3 and E6 in TRANSFER_RELIABILITY.md).
- Acceptance: a table of throughput, CPU use and flush cost, and a recommendation that confirms or changes D-07 and D-26.

**WP-0.S4 Spike: calls feasibility.** Owner: android, rust, researcher. Depends on: WP-0.3, WP-0.4.
- Android: on API 37 and API 26 emulators, detect an incoming emulator call, read the number and contact name, answer and end it with `TelecomManager`. On API 19, detect call state.
- Linux: confirm the PipeWire telephony D-Bus service (versions, configuration needed, answer and hang-up methods). Prepare code against the interface with a mocked bus.
- Windows: confirm the status of third-party hands-free access.
- Acceptance: a feasibility table per platform and API level in `docs/research/spike-S4-calls.md`; the architect updates CALLS.md.

**WP-0.S5 Spike: OS integration feasibility.** Owner: rust, devops. Depends on: WP-0.4.
- Windows: classic context menu entry and Send To shortcut created by the installer, paths forwarded to a running instance through the single-instance plugin, and a sparse package experiment with a development certificate.
- Linux: action files for Nautilus, Dolphin, Nemo, Thunar and Caja; clipboard monitoring on X11 and on a Wayland compositor with data-control; GNOME Wayland limits.
- Acceptance: a feasibility matrix in `docs/research/spike-S5-os-integration.md`; the architect updates OS_INTEGRATION.md and CLIPBOARD.md.

**WP-0.S6 Spike: desktop window chrome.** Owner: rust, angular. Depends on: WP-0.4. Blocks: WP-3.1.
- Custom title bar on Windows and Linux (D-31) with native move, resize, tiling, window menu and the Windows 11 snap layouts flyout on hovering the maximize button.
- Acceptance: the "Desktop window" table in `docs/features/OS_INTEGRATION.md` filled per platform in `docs/research/spike-S6-window-chrome.md`; the architect confirms or adjusts D-31.

---

## Phase 1: Protocol and cores (no UI)

Exit: protocol v1 frozen; the Kotlin core on the JVM and `wdt-cli` interoperate in every scenario of the interop suite, in all four pairings; the Gate G1 reliability criteria of TRANSFER_RELIABILITY.md are met; security review passed.

**WP-1.1 Protocol v1 final.** Owner: architect. Tags: `protocol`. Depends on: Phase 0.
- Resolve every open point in PROTOCOL.md using the spike results. Add the exact JSON schema per message and the vector list.
- Confirm or adjust the reliability rules (sections 7.1 to 7.9 and 8) with the S3 numbers. Define the ports and the input and output events of the transfer state machine (D-25) as a contract both languages implement, and the trace schema.
- Acceptance: no TODO-like gaps; the security reviewer has read it.

**WP-1.2 Conformance vectors.** Owner: test. Tags: `protocol`. Depends on: WP-1.1.
- Generate vectors from the specification with an independent generator in `tools/vector-generator` (no comments, full names).
- Acceptance: vector files for every category in PROTOCOL.md section 11, including name mapping, entry digests, large offsets, fixed-key handshakes and the first reliability scenario vectors, with a README.

**WP-1.3 Rust protocol, crypto and session.** Owner: rust. Tags: `protocol`, `security`. Depends on: WP-1.2.
- Crates `wdt-protocol`, `wdt-crypto`, `wdt-session`, `wdt-eventstream`. Limits, error codes, trust checks, SAS, keepalive. Fuzz targets for the record and control decoders.
- Acceptance: all vectors pass; fuzz targets run for 10 minutes without findings.

**WP-1.4 Kotlin protocol, crypto and session.** Owner: android. Tags: `protocol`, `security`. Depends on: WP-1.2.
- Modules `core/protocol`, `core/crypto`, `core/session`, `core/eventstream`.
- Acceptance: all vectors pass on the JVM; crypto tests also pass on the API 19 emulator.

**WP-1.5 Discovery cores.** Owner: rust and android. Tags: `protocol`. Depends on: WP-1.3, WP-1.4.
- Beacon codec and peer list state machine in both cores. Rust sockets for multicast and broadcast. Kotlin core over an abstract datagram channel; the Android socket adapter follows in WP-2.2.
- Acceptance: vectors pass; Rust discovers Kotlin and back on localhost.

**WP-1.6 Rust transfer engine and storage.** Owner: rust. Tags: `protocol`, `security`. Depends on: WP-1.3.
- `wdt-transfer` and `wdt-storage`: the transfer state machine without I/O and its drivers (D-25), folder walker with streaming manifest, scheduler across streams, chunking with BLAKE3, entry digests, receiver writer with `.wdtpart` files, durability order, path validation and name mapping, journal, resume and reconnect rules, storage and source problem handling, history, trust store, key storage, trace output.
- Acceptance: Rust-to-Rust tests for every interop scenario; path, name mapping, entry digest and reliability scenario vectors pass; the L1 smoke suite with 100 seeds passes.

**WP-1.7 Kotlin transfer engine.** Owner: android. Tags: `protocol`, `security`. Depends on: WP-1.4.
- `core/transfer` as the same state machine with ports (D-25), plus a JVM file-system adapter for tests and the lab; the Android storage adapter follows in WP-2.3.
- Acceptance: the same scenarios and vectors as WP-1.6 against an in-process Kotlin peer; the L1 smoke suite with 100 seeds passes in `core/simulation`'s tests (D-56: shipped modules' tests may not depend on `core/simulation`).

**WP-1.8 Clipboard, presence and call messages in both cores.** Owner: rust and android. Tags: `protocol`. Depends on: WP-1.6, WP-1.7.
- Acceptance: vectors pass; presence sessions survive 30 minutes idle with keepalive in tests.

**WP-1.9 wdt-cli reference peer.** Owner: rust. Depends on: WP-1.6, WP-1.8.
- Commands: `identity show|reset`, `discover`, `pair --qr|--sas`, `send <paths> --to <fingerprint or address>`, `receive --save-to <folder> --auto-accept`, `clipboard send|watch`, `call simulate --state ringing --number ...`, `vectors verify`. `--json` output for scripts and `--trace <file>` for the JSON-lines trace. Test builds only: `trust import <file>` and `--fault-plan <file>`.
- Acceptance: every command has an integration test; help text is complete; release builds contain neither test-only command.

**WP-1.10 Interop suite and jvm-peer.** Owner: test. Depends on: WP-1.7, WP-1.9.
- `android/core/jvm-peer`: the Kotlin twin of `wdt-cli` with the same commands, `--json`, `--trace` and test-only options.
- Interop in all four pairings (Kotlin to Rust, Rust to Kotlin, Rust to Rust, Kotlin to Kotlin) over `127.0.0.1` on Ubuntu and Windows runners: pairing with matching SAS, single file, 10,000 small files, 2 GiB and 5 GiB sparse files, resume after killing either side, cancel, clipboard, call events, a hostile peer (oversized and malformed records).
- Acceptance: green in CI in under 10 minutes.

**WP-1.11 Reliability simulation suites.** Owner: test. Tags: `protocol`. Depends on: WP-1.6, WP-1.7, WP-0.7.
- `desktop/crates/wdt-simulation` and `android/core/simulation`: seeded schedulers, simulated network, crash-consistent simulated file store (TRANSFER_RELIABILITY.md L1). Scenarios for every F-R item and every network, process and storage item that the simulation can express. Shared reliability scenario vectors run by both state machines.
- Acceptance: 1,000 seeds per push and 10,000 nightly pass in both languages; a deliberately broken durability order is caught within 1,000 seeds; failures print a replayable seed.

**WP-1.12 Fault-injection scenarios.** Owner: test. Depends on: WP-1.10, WP-0.7.
- Scenario files for every catalog item Linux can host (TRANSFER_RELIABILITY.md section 3), in all four pairings, with the `ci` and full suites wired into CI and the nightly run.
- Acceptance: the `ci` suite runs in under 15 minutes; the full suite meets the recovery service level in section 8; every skipped scenario names its reason.

**Gate G1.** The security reviewer reviews crypto, session and transfer code in both languages as a whole. The reliability criteria for G1 in TRANSFER_RELIABILITY.md section 9 are met. The architect freezes protocol v1 (decision entry).

---

## Phase 2: Android app (both flavors)

Exit: both APKs send and receive with `wdt-cli` and with each other on emulators; all Android reference screens except clipboard pass design review; checkpoint H1 prepared.

**WP-2.1 Android design system.** Owner: android. Tags: `ui`. Depends on: WP-0.6.
- Compose components and matching legacy View styles: device row (icon tile, status dot, title, subtitle, trailing action or progress ring), cards, filter and action chips, primary, secondary and destructive buttons, switches, segmented control, bottom navigation with pill indicator, navigation rail (tablet), bottom sheet, dialog, progress ring with percentage, linear progress, badges, six-digit code boxes, QR view, selectable list rows.
- Acceptance: a component catalog screen per UI with screenshots; design review passed.

**WP-2.2 Platform networking and receiver service.** Owner: android. Tags: `security`. Depends on: WP-1.5, WP-1.8.
- Socket and datagram adapters following CROSS_LANGUAGE_NETWORKING.md, sockets bound to the Wi-Fi `Network` on API 21+, `MulticastLock`, network monitor that feeds network change notices to the engine, wake lock and Wi-Fi lock during active transfers, local network permission flow, foreground service of type `connectedDevice`, notification channels, identity key storage per API level.
- Acceptance: instrumented tests on API 19 and API 37; permission flows covered by tests.

**WP-2.3 Platform storage and sharing.** Owner: android. Tags: `security`. Depends on: WP-1.7.
- Storage strategy per D-22, saving to `Download/WDT`, durable writes and publishing per PROTOCOL.md 7.1 and 7.2 (`IS_PENDING` on MediaStore, rename on SAF), pre-allocation, free-space checks, removable storage events, the `windowsCompatible` name mapping, `FileProvider`, share target for `SEND` and `SEND_MULTIPLE` with persistable grants where possible, Direct Share on API 23-28, sharing shortcuts on API 29+, `ACTION_PROCESS_TEXT` on API 23+.
- Acceptance: instrumented tests for each API band; content URIs from other apps are streamed, never copied to memory whole.

**WP-2.4 Presentation state holders.** Owner: android. Depends on: WP-2.2, WP-2.3.
- State holders for Nearby, SendSheet, ShareTo, Sending, IncomingRequest, Pairing, Devices, Settings, Transfers and FileBrowser, using fakes of the core services.
- Acceptance: unit tests for every state transition named in DESIGN_INVENTORY.md.

**WP-2.5 Modern UI for phones.** Owner: android. Tags: `ui`. Depends on: WP-2.1, WP-2.4.
- Nearby, Send sheet, Share to, Sending, Incoming request, Pair (show and scan), Settings, Transfers list.
- Acceptance: screenshots at 412x915 match the references; Compose UI tests for main flows.

**WP-2.6 Modern UI for tablets.** Owner: android. Tags: `ui`. Depends on: WP-2.5.
- Navigation rail, Nearby two-pane with Activity panel, drop zone with pickers.
- Acceptance: screenshot at 1280x800 matches `android-tablet/01`; layout adapts between compact, medium and expanded widths.

**WP-2.7 Legacy UI for phones.** Owner: android. Tags: `ui`. Depends on: WP-2.1, WP-2.4.
- Screens 01, 02, 04, 05, 06, 08, 09 and the Transfers list.
- Acceptance: screenshots at 360x640 match the references; runs on the API 19 emulator.

**WP-2.8 Built-in file manager.** Owner: android. Tags: `ui`. Depends on: WP-2.5, WP-2.6, WP-2.7.
- Legacy screen 03, tablet three-pane screen 02, and a Files tab on modern phones: storage chips with free space, breadcrumbs, select all, multi-select with folder sizes, list and grid view, search, selection summary bar.
- Acceptance: screenshots match; folders with 10,000 entries scroll smoothly on the API 19 emulator.

**WP-2.9 QR codes.** Owner: android. Depends on: WP-2.5, WP-2.7.
- Generate with ZXing core. Scan with Camera API 1 on legacy and CameraX on modern, both decoding with ZXing core.
- Acceptance: unit tests for payload parsing; scanning works on emulators with the virtual scene camera.

**WP-2.10 Android end-to-end tests.** Owner: test. Depends on: WP-2.5, WP-2.7.
- On API 19 and API 37 emulators against `wdt-cli` on the host: receive, send, pair with SAS, resume after killing the app, local network permission denied and granted.
- Acceptance: green in the nightly emulator job.

**WP-2.11 Android reliability suites.** Owner: test. Depends on: WP-2.10, WP-1.12.
- The L3 Android scenarios of TRANSFER_RELIABILITY.md on API 19 and API 37 emulators: force-stop, background kill, Wi-Fi off and on, airplane mode, forced Doze, permission revoked, storage filled, FAT32 SD card image with a 5 GiB file on API 19, app update during a transfer, emulator network delay and speed.
- Acceptance: every scenario green on both API levels in the nightly job, or listed with its reason in the report.

**Checkpoint H1** (owner, about 45 minutes, test-only, no promotion): Xperia M2 with the legacy APK and a modern phone with the modern APK, against `wdt-cli` or the desktop alpha. Discovery on home Wi-Fi, pairing, files and folders both ways, the H1 reliability steps guided by `device_campaign.py` (Wi-Fi off and on, walking out of range, screen off for 10 minutes), speed check.

---

## Phase 3: Desktop app (Windows and Linux)

Runs in parallel with Phase 2 after Phase 1. Exit: all six desktop references pass design review; desktop and phones interoperate; checkpoint H2 prepared.

**WP-3.1 Angular design system.** Owner: angular. Tags: `ui`. Depends on: WP-0.6.
- Title bar with window controls, sidebar navigation with counters, search field, visibility pill with countdown, toasts, modal, segmented control, switches, cards, device tiles, drop zone, tables, speed sparkline, QR view, code boxes. Dark, light and system themes.
- Acceptance: a component catalog page with Playwright screenshots; design review passed.

**WP-3.2 Tauri backend.** Owner: rust. Tags: `security`. Depends on: WP-1.9.
- `wdt-node` composition, commands, Channels and events, settings, single instance, tray, launch at sign-in, notifications, window state, `send <paths>` from the command line, least-privilege capabilities and strict CSP, sleep prevention during transfers (Windows `SetThreadExecutionState`, Linux logind inhibitor), network change notices to the engine, network self-test.
- Acceptance: Rust tests; IPC contract tests from the frontend with real bindings.

**WP-3.3 Shell layout and Nearby.** Owner: angular. Tags: `ui`. Depends on: WP-3.1, WP-3.2.
- Sidebar, own-device card, device tiles with states (trusted, new, drop target, progress, offline), drop zone with pickers, Transfers side panel, clipboard preview card.
- Acceptance: matches `desktop-windows/01`; drag and drop of files and folders works through Tauri drag-drop events.

**WP-3.4 Incoming request.** Owner: angular. Tags: `ui`. Depends on: WP-3.3.
- Modal with sender, item list, sizes, save location with Change, always accept, Decline and Accept; SAS for new devices; in-app toast; OS notification.
- Acceptance: matches `desktop-windows/02`.

**WP-3.5 Transfers and transfer details.** Owner: angular. Tags: `ui`. Depends on: WP-3.3.
- Transfers list and history; details with total progress, speed with sparkline and peak, time left with ETA, files counted while indexing, integrity, feature cards, per-file table with status; pause, resume, cancel.
- Acceptance: matches `desktop-windows/03`; a 400,000-entry file table stays responsive (virtual scrolling).

**WP-3.6 Devices and pairing.** Owner: angular. Tags: `ui`, `security`. Depends on: WP-3.3.
- Trusted device list with fingerprints and menus (rename, auto-accept, remove), export public keys, pairing panel with QR and SAS, "How pairing works" text updated per Q-10.
- Acceptance: matches `desktop-windows/05`.

**WP-3.7 Settings.** Owner: angular. Tags: `ui`. Depends on: WP-3.3.
- General, Receiving, Clipboard and Network groups as designed; theme switching; launch at sign-in.
- Acceptance: matches `desktop-windows/06`; every setting persists and takes effect without restart.

**WP-3.8 Desktop end-to-end tests.** Owner: test. Depends on: WP-3.4, WP-3.5.
- Playwright flows with mocked IPC; tauri-driver smoke tests on Linux and Windows; the real app against `wdt-cli`.
- Acceptance: green in CI on both operating systems.

**WP-3.9 Desktop reliability suites.** Owner: test. Depends on: WP-3.8, WP-1.12.
- The L3 desktop scenarios of TRANSFER_RELIABILITY.md: on Windows, a helper holding handles during the final move, reserved names, invalid characters, case collisions, long paths, sleep prevention; on both systems, UI reload during a transfer, network change notices, the network self-test.
- Acceptance: green on the Windows and Linux runners; the user-facing states of section 7 covered by Playwright tests with mocked IPC.

**Checkpoint H2** (owner, about 60 minutes): desktop app on the ThinkPad (Windows 11) and the workstation (Arch Linux) with both phones. Full transfer matrix, UI walkthrough, H2 reliability steps (laptop lid closed during a transfer, router restart, Windows on a Public network), first impressions on code readability (owner skims three WP commits).

**Promotion P1** (owner): after H2 passes, `/wdt-promote` opens the pull request from `v2.0.0-AI-agents` into `main`; the owner merges it.

---

## Phase 4: Clipboard everywhere

**WP-4.1 Android clipboard.** Owner: android. Tags: `ui`, `security`. Depends on: Phase 2.
- Automatic sync on API 28 and lower; one-tap flows on API 29+ (button, notification action, Quick Settings tile on modern, text selection entry); receiving with link handling setting; sensitive items skipped; screens legacy 07, modern 03, tablet clipboard panel.
- Acceptance: emulator tests on API 28 and 37; screenshots match.

**WP-4.2 Desktop clipboard monitoring.** Owner: rust. Tags: `security`. Depends on: Phase 3, WP-0.S5.
- Windows listener with exclusion formats; Linux X11; Wayland data-control; GNOME fallback; images; link handling; never sync passwords.
- Acceptance: unit tests per backend; CI tests on X11 (Xvfb) and on a Wayland compositor with data-control.

**WP-4.3 Desktop clipboard screen.** Owner: angular. Tags: `ui`, `security`. Depends on: WP-4.2.
- List with filters, detail pane, link preview (opt-in, fetched by Rust with size and time limits), "When a link arrives" options.
- Acceptance: matches `desktop-windows/04`.

**WP-4.4 Clipboard interop tests.** Owner: test. Depends on: WP-4.1, WP-4.3.

---

## Phase 5: Operating system integration

**WP-5.1 Windows shell.** Owner: rust. Depends on: WP-0.S5, Phase 3.
- Classic context menu for files, folders and folder background ("Send with WDT"); Send To shortcut; installer registration and clean removal; global shortcut "Send clipboard"; firewall rule for the app in the installer.
- Acceptance: tested on the Windows CI runner (registry and shortcut present, arguments reach the running app); manual check at H3.

**WP-5.2 Linux desktop integration.** Owner: rust. Depends on: WP-0.S5, Phase 3.
- Nautilus, Dolphin, Nemo, Thunar and Caja actions; desktop entry with MIME types for "Open with"; autostart entry; global shortcut through the XDG GlobalShortcuts portal where available.
- Acceptance: files generated and installed per user; tests check their content; manual check at H3.

**WP-5.3 "Send to device" picker window.** Owner: angular. Tags: `ui`. Depends on: WP-5.1, WP-5.2.
- Small window opened by context menus and Send To: shows the selection and the nearby devices, one click sends. Needs a design (see DESIGN_INVENTORY gaps).

**WP-5.4 Android entry points.** Owner: android. Depends on: Phase 2.
- App shortcuts (API 25+), Quick Settings tile if not done, notification actions for clipboard and recent device.

**WP-5.5 Windows package identity (optional).** Owner: devops and rust. Tags: `security`. Depends on: code signing available (Q-04).
- Sparse package with Share Target and the Windows 11 context menu (`IExplorerCommand` in a small FFI crate).

---

## Phase 6: Calls

**WP-6.1 Android call observer and actions.** Owner: android. Tags: `security`. Depends on: WP-0.S4, WP-1.8.
- Permission flow, call state observer per API level, caller lookup, answer, decline, silence and SMS reply where supported, capability reporting.
- Acceptance: emulator tests with `adb emu gsm call` on API 19, 26 and 37.

**WP-6.2 Desktop call UI.** Owner: angular. Tags: `ui`. Depends on: WP-6.1, design for calls (gap).
- Incoming call toast and call window: caller, answer, decline, reply, and audio route status.

**WP-6.3 Linux hands-free audio.** Owner: rust. Depends on: WP-0.S4.
- PipeWire telephony on D-Bus: detect the paired phone as an audio gateway, answer and hang up through the hands-free link, show audio state. Setup guidance when Bluetooth is not paired. Fallback to remote control.

**WP-6.4 Windows remote control.** Owner: rust. Depends on: WP-6.1.
- Remote answer and decline through WDT. The UI explains that audio stays on the phone.

**Checkpoint H3** (owner, about 45 minutes): calls with Linux hands-free and with Windows remote control, clipboard on all devices, context menus and share targets.

**Promotion P2** (owner): after H3 passes, `/wdt-promote`; the owner merges.

---

## Phase 7: Extras from the designs

**WP-7.1 Android Quick Share chip.** Owner: android. Depends on: Phase 2.
- Detect Quick Share through `<queries>` and hand items to it through its documented intents. Hide the chip where unavailable.

**WP-7.2 Desktop Quick Share compatibility (receive).** Owner: rust. Tags: `security`, `protocol`. Depends on: Phase 3.
- Clean-room per D-18, behind an experimental setting.

**WP-7.3 Internet relay.** Owner: architect, then rust and android. Tags: `security`, `protocol`. Depends on: Q-07 answered.
- Spec addition, `wdt-relay` binary and container image, clients on both platforms, settings toggle, end-to-end test through a relay in CI.

**WP-7.4 Export keys.** Owner: rust and android. Tags: `security`.
- Export own public identity and trusted public keys as JSON. Private keys are never exported.

---

## Phase 8: Hardening and release

**WP-8.1 Performance.** Throughput harness and tuning. Targets to confirm at H4: desktop to desktop at least 100 MB/s on gigabit or Wi-Fi 6, modern phones limited by Wi-Fi rather than CPU, KitKat limited by the device.
**WP-8.2 Soak and real-device reliability campaign.** Owner: test. The 12-hour soak on the owner's workstation, `device_campaign.py` with every L4 step of TRANSFER_RELIABILITY.md, one million files in one transfer, and the final service level report. Most failure handling was built and tested since Phase 0 (D-25); this WP proves it at scale on real hardware.
**WP-8.3 Accessibility and localization.** TalkBack, keyboard-only use, screen readers on desktop (NVDA, Orca), contrast. All strings externalized; languages per Q-11.
**WP-8.4 Packaging and signing.** Release workflow, APK signing with the owner's key from CI secrets, Windows installers (signed once SignPath approves), Linux packages, F-Droid metadata, checksums, SBOM, release notes.
**WP-8.5 Documentation.** User guide, README, CONTRIBUTING (including the style gate), SECURITY.md.
**WP-8.6 Final security review** of the whole system. Tags: `security`.

**Checkpoint H4** (owner, about 2 hours): full manual campaign from MANUAL_TEST_CHECKLIST.md on every device, including the reliability campaign. Release decision is the owner's.

**Promotion P3** (owner): after H4 passes, `/wdt-promote`; the owner merges and tags the release on `main`.

---

## Amendments from decisions D-27 to D-37 (2026-12-13)

Applied on top of the work package text above; the brief of each listed WP must include them.

- WP-0.3: create `android/localization` with a string parity test across English, Russian and Ukrainian; lint `HardcodedText` is an error.
- WP-0.4: create the `wdt-window-chrome` crate and the frontend i18n skeleton; no `wdt-relay` crate.
- WP-0.6: generate the dark theme only (D-34), correct the dark `text.tertiary` contrast, and check Cyrillic coverage in the bundled fonts.
- WP-1.1: define the pairing confirmation timeout and apply the D-35 outcome.
- WP-2.3: follow D-32 (system pickers on API 30+, no All-files access, no storage or media permissions) with a manifest test.
- WP-2.4: FileBrowser state holder only on API 19 to 29; user-visible text through `UserText`.
- WP-2.5 to WP-2.7: strings in all three languages.
- WP-2.8: built-in file manager only on API 19 to 29 (D-32).
- WP-3.1: dark theme only, title bar per D-31 (needs WP-0.S6).
- WP-3.2: sleep prevention (D-36) and the native window part of D-31.
- WP-3.6: copy from `docs/features/PAIRING.md` (D-28).
- WP-3.7: no theme and no relay settings; add Language and Keep awake.
- WP-7.3: removed (D-30, no relay in v2.0).
- WP-7.4: export format from PAIRING.md section 5, with vectors (D-37).
- WP-8.3: becomes a review of the Russian and Ukrainian translations.
- WP-8.4: add Google Play, F-Droid reproducible builds and winget (D-29).
- WP-8.5: add a privacy policy; user documentation does not mention the API 30 file manager difference.
- Feature scope: the file manager covers Android 10 and earlier; Settings drops theme and relay and adds language (desktop) and keep awake; Extras drops the relay.
- WP-0.3 (D-38 to D-42): try AGP 9.5.3 first, fall back to AGP 9.4.1 and Gradle 9.8.1; JDK 17 everywhere with bytecode target 17, proven by `core/*` code with lambdas, sealed classes and string templates running on the API 19 emulator; detekt 2.0.0-alpha.8 and ktlint 2.0 verified on both flavors; `strictly` constraints on legacy pins; Navigation 3 in the modern flavor with the back stack owned by `presentation`.
- WP-0.4 is split (size and host limits): WP-0.4a Rust workspace and `wdt-ipc-contract` with specta bindings, the regeneration and comment guard tests and the 64-bit newtype (D-43); WP-0.4b Angular skeleton with the bridge on the generated bindings; WP-0.4c Tauri app, IPC round trip, `wdt-window-chrome` skeleton (needs WebKitGTK on the host or CI).
- WP-0.S1: check on the API 19 emulator that `bcprov-jdk15to18` classes load from the app (D-42).
- WP-0.5: license allow lists per D-44.
- WP-0.6: Style Dictionary 5 without file header comments.
- WP-2.4, WP-2.5, WP-2.7: navigation split per D-41.
- WP-3.2: contract tests cover command and event names.
- D-45 to D-50 (2026-12-14): WP-0.3 implements the Kotlin `EventStream` per D-50 and checks the generated locale list (D-48); WP-0.4b follows the optional-field rule (D-49) and the translation startup order (D-48); WP-0.S6 tests the OS_INTEGRATION.md "Desktop window" table (D-46); WP-3.2 adds the `wdt-sleep-prevention` crate (D-47); WP-3.9 adds the GNOME and KDE inhibit flag check, the battery sleep test and the Fluent isolation check; WP-8.4 adds the F-Droid recipe draft, the reproducible-build CI job and the Play declarations (D-45).
- New risk: pre-release tool APIs (detekt alpha, specta) change before their stable releases.
- New risks: Google Play refusing the SMS or call-log permissions (only the Play build loses SMS reply and caller number on API 28+); the frameless window not reaching native behavior (WP-0.S6); translation drift (glossary in docs/design).

## 4. Risks

| ID | Risk | Mitigation |
|---|---|---|
| R1 | KitKat CPU too slow for encryption and hashing at Wi-Fi speed | Measure in WP-0.S1 and H1; accept device-limited speed; never block the UI |
| R2 | Android 17 local network permission denied or confusing | Rationale screen, clear error state, manual IP entry; tested in WP-0.S2 and WP-2.10 |
| R3 | Routers drop multicast or isolate clients | Broadcast fallback, unicast queries, QR and manual address, "Add device by address" |
| R4 | OEM battery killers stop the receiver | Foreground service, a help screen, test on the owner's devices |
| R5 | Windows does not allow third-party hands-free calls | Remote control only on Windows (decided in D-14) |
| R6 | GNOME on Wayland blocks clipboard monitoring | One-tap flows; optional GNOME Shell extension later |
| R7 | The two Android UIs drift apart | Shared state holders; both reviewed against the same references; screenshot baselines |
| R8 | Kotlin and Rust implementations drift | Shared vectors and the interop suite on every push |
| R9 | Google changes the Quick Share protocol | Experimental flag, isolated crate, never on the critical path |
| R10 | Agents write hard-to-read code or ignore rules | Style gate hooks, two-model review, small work packages, owner spot checks at H2 |
| R11 | Kotlin, Metro and AGP versions out of step | Researcher checks; Renovate's dashboard lists updates; the dependency refresh WP at each phase exit upgrades them together, only when all three agree |
| R12 | Token cost and time | Sonnet for implementation; small briefs; orchestrator keeps its context small |
| R13 | Code signing not approved | Ship unsigned with clear SmartScreen instructions until approved |
| R14 | Emulators cannot show real Wi-Fi or Bluetooth behavior | Checkpoints H1 to H4 on real hardware |
| R15 | Legacy AndroidX pins contain old bugs | Few legacy dependencies; simple legacy UI; framework APIs where possible |
| R16 | One branch limits parallel work, and agents pause during checkpoint freezes | Two parallel lanes (Android, desktop); small WPs; checkpoints kept short; documentation and planning continue during freezes |
| R17 | GitHub runners lack `sch_netem` for loss and reordering scenarios | Toxiproxy and namespaces need no extra kernel modules; netem scenarios report "skipped" in CI and run on the owner's workstation before each promotion |
| R18 | Android share grants end when the process dies, so a restarted sender cannot read the files | Persistable grants where possible; clear "share again" state; covered by F-P2 tests |
| R19 | Recovery logic differs between Kotlin and Rust | One state machine contract (D-25), shared reliability scenario vectors, identical traces with `trace_diff.py` |
