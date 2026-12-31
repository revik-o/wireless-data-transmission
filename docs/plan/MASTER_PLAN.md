# WDT v2.0.0 master plan

Audience: the orchestrator agent, every subagent, and the project owner. Status lives in `STATUS.md`, not here. This file changes only when scope changes, and then through the architect.

## 1. Goal

Ship WDT v2.0.0: a fast, private, device-to-device way to move files, folders, clipboard items and call events between Android (4.4 to 17), Linux and Windows 11. No accounts, no cloud, no messenger in the middle. Everything in `app-refs/` is in scope, plus calls on the computer and deep integration with each operating system.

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
8. Performance is measured from the first runnable build, not only at the end (D-58). Budgets live in `docs/architecture/PERFORMANCE.md`; nightly trend checks start with WP-1.13; checkpoints H1, H2 and H4 report the budgets on the owner's devices; Gate P closes the profiling and optimisation work before the soak and the release work.
9. Linux first (D-66). Linux is the primary desktop platform and Windows 11 the only Windows. Within a phase, Linux work comes first: a work package that covers both systems builds, tests and reviews its Linux half first, and a Windows-only package starts after the Linux work it mirrors; optional Windows-only work (WP-5.5) comes last. Windows 11 stays a release platform: its CI jobs are required on every push and it is checked by hand at H2 to H4.

Critical path: Phase 0, then Phase 1, then Phases 2 and 3 in parallel, then H1 and H2, then Phase 4, then Phases 5 and 6 in parallel, then H3, Phase 7, Phase 8 (profiling and optimisation up to Gate P, then hardening and release) and H4.

Tags on work packages decide the review gates: `security` adds the security reviewer, `ui` adds the design reviewer, `protocol` requires the architect to update the spec first.

---

## Phase 0: Foundations and spikes

Exit: both platforms build in CI, the style gate runs in CI, version baseline written, every spike answered, the reliability lab runs its smoke scenario in CI, and decisions updated by the architect.

WP-0.1 and WP-0.2 can run in parallel. Spike code lives in `spikes/<id>/`, is excluded from the style gate, and is deleted by the work package that replaces its last use (D-75, owner answer Q-59), or rewritten to the rules if it is promoted into a real module.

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

**WP-0.4e Desktop startup measurement.** Owner: test. Depends on: WP-0.4c.
- `tools/performance-lab/` with its first command, `desktop-startup`: starts the release build N times with `WDT_STARTUP_TRACE`, reads the startup marks of D-57, and reports the median and 90th percentile of DS1 to DS4 as JSON and Markdown, with the host's hardware and WebView version. A 60 frames per second recording with FFmpeg `x11grab` (an external tool, D-44), with the app under `GDK_BACKEND=x11`, checks DS2 and DS5 on Linux. DS2 places the first contentful paint on the monotonic clock as D-57 point 11 describes. A run whose trace has a `contentSecurityPolicyViolation` entry fails.
- The first baseline of the skeleton on the agent host goes to `docs/testing/performance/`; the architect confirms or revises the DS budgets in PERFORMANCE.md.
- Acceptance: 20 warm runs produce the report; a 300 ms delay injected before window creation fails DS1; a white window background injected in a test build fails DS5; a `style` attribute placed in a component template of a test build fails the run.

**WP-0.5 CI pipelines.** Owner: devops. Depends on: WP-0.3, WP-0.4.
- Workflows: Android (both flavors: build, unit tests, lint), emulator (API 19 and 37, nightly, on pull requests into `main`, and by `workflow_dispatch`), desktop on Linux and Windows (fmt, clippy, tests, frontend lint and tests, bundle: NSIS and MSI on Windows; deb and rpm on Linux (D-63, D-72), in the extended checks), interop (placeholder until WP-1.10), reliability lab (placeholder until WP-0.7), style gate on the pushed commits, supply chain (`cargo deny`, `npm audit`, Gradle license report). Triggers: push to `v2.0.0-AI-agents`, pull requests into `main`, nightly schedule, `workflow_dispatch`. Path filters skip builds for documentation-only pushes.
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
- Freeze `clipboardContentKind`, the `files` clipboard item, `clipboardFilesRequest` and section 7.11 (D-68, D-71). List every `transferCancel` reason, including `superseded`, `limitExceeded`, `clipboardItemUnavailable` and `clipboardSyncDisabled`. The security reviewer reads D-71 (a trusted device fetches copied files without a prompt on the source). D-71 point 5 limits are settled first.
- Freeze the phone alert messages and section 6.1 (D-73).
- Acceptance: no TODO-like gaps; the security reviewer has read it.

**WP-1.2 Conformance vectors.** Owner: test. Tags: `protocol`. Depends on: WP-1.1.
- Generate vectors from the specification with an independent generator in `tools/vector-generator` (no comments, full names).
- Vector item 16 (clipboard, D-68, D-71).
- Vector item 17 (D-73).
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
- Measures the Kotlin memory margins on API 19 (D-89 point 4, D-96): the decoded size of queued records, the garbage of a running decode, and 4 stranger sessions that flood 1-byte records. FU-105 comes first.

**WP-1.8 Clipboard, presence and call messages in both cores.** Owner: rust and android. Tags: `protocol`. Depends on: WP-1.6, WP-1.7.
- Acceptance: vectors pass; presence sessions survive 30 minutes idle with keepalive in tests.

**WP-1.9 wdt-cli reference peer.** Owner: rust. Depends on: WP-1.6, WP-1.8.
- Commands: `identity show|reset`, `discover`, `pair --qr|--sas`, `send <paths> --to <fingerprint or address>`, `receive --save-to <folder> --auto-accept`, `clipboard send|watch`, `call simulate --state ringing --number ...`, `vectors verify`. `--json` output for scripts and `--trace <file>` for the JSON-lines trace. Test builds only: `trust import <file>` and `--fault-plan <file>`.
- Acceptance: every command has an integration test; help text is complete; release builds contain neither test-only command.

**WP-1.10 Interop suite and jvm-peer.** Owner: test. Depends on: WP-1.7, WP-1.9.
- `android/core/jvm-peer`: the Kotlin twin of `wdt-cli` with the same commands, `--json`, `--trace` and test-only options.
- Interop in all four pairings (Kotlin to Rust, Rust to Kotlin, Rust to Rust, Kotlin to Kotlin) over `127.0.0.1` on Ubuntu and Windows runners: pairing with matching SAS, single file, 10,000 small files, 2 GiB and 5 GiB sparse files, resume after killing either side, cancel, clipboard, call events, a hostile peer (oversized and malformed records).
- The interop list includes a requested clipboard file copy (D-71).
- Phone alerts: two phone peers against one computer, subscription off, a missed call sent again after reconnect (D-73).
- Acceptance: green in CI in under 10 minutes.

**WP-1.11 Reliability simulation suites.** Owner: test. Tags: `protocol`. Depends on: WP-1.6, WP-1.7, WP-0.7.
- `desktop/crates/wdt-simulation` and `android/core/simulation`: seeded schedulers, simulated network, crash-consistent simulated file store (TRANSFER_RELIABILITY.md L1). Scenarios for every F-R item and every network, process and storage item that the simulation can express. Shared reliability scenario vectors run by both state machines.
- Acceptance: 1,000 seeds per push and 10,000 nightly pass in both languages; a deliberately broken durability order is caught within 1,000 seeds; failures print a replayable seed.

**WP-1.12 Fault-injection scenarios.** Owner: test. Depends on: WP-1.10, WP-0.7.
- Scenario files for every catalog item Linux can host (TRANSFER_RELIABILITY.md section 3), in all four pairings, with the `ci` and full suites wired into CI and the nightly run.
- Acceptance: the `ci` suite runs in under 15 minutes; the full suite meets the recovery service level in section 8; every skipped scenario names its reason.

**WP-1.13 Performance harness and trend checks.** Owner: test, with rust and android for the benchmark targets in their crates and modules. Depends on: WP-1.9, WP-1.10, WP-0.4e.
- `tools/performance-lab/` gains `throughput` (four pairings over loopback; on devices over Wi-Fi, each run after a raw TCP run on the same link), `micro`, `android-startup`, `android-frames` and `android-memory` (adb based, usable on API 19 and API 37), `compare` (median against the committed baseline with the tolerances of PERFORMANCE.md) and `device-report` (the one command the owner runs per device at a checkpoint).
- Micro-benchmarks for the hot paths in both languages: AEAD seal and open per chunk, BLAKE3 per chunk, record framing, manifest entry coding, path validation and name mapping per entry. Rust: `criterion`. The first 5 runs per runner class measure the spread; if the medians differ by more than 5%, the Linux trend uses `gungraun` instruction counts (PERFORMANCE.md section 8). Kotlin: JMH through `me.champeau.jmh` in `jmh` source sets of `core/*` only (D-44). CI uploads results, never benchmark JARs. `android-startup` reads AS2 from the startup marker. `android-frames` on API 19 computes AU1 from the `debug.hwui.profile` table.
- The nightly performance workflow runs `throughput` (T7, T8), `micro` and `desktop-startup` on Linux and Windows runners and fails on a regression beyond tolerance.
- Acceptance: the nightly workflow is green on both systems; a deliberate 20% slowdown in the chunk path fails it; the throughput baseline sets the T7 floor in PERFORMANCE.md.

**Gate G1.** The security reviewer reviews crypto, session and transfer code in both languages as a whole. The reliability criteria for G1 in TRANSFER_RELIABILITY.md section 9 are met. The architect freezes protocol v1 (decision entry).

---

## Phase 2: Android app (both flavors)

Exit: both APKs send and receive with `wdt-cli` and with each other on emulators; all Android reference screens except clipboard pass design review; checkpoint H1 prepared.

**WP-2.1 Android design system.** Owner: android. Tags: `ui`. Depends on: WP-0.6.
- Compose components and matching legacy View styles: device row (icon tile, status dot, title, subtitle, trailing action or progress ring), cards, filter and action chips, primary, secondary and destructive buttons, switches, segmented control, bottom navigation with pill indicator, navigation rail (tablet), bottom sheet, dialog, progress ring with percentage, linear progress, badges, six-digit code boxes, QR view, selectable list rows.
- Debug-only catalog in `debug` source sets, plus a release APK test (D-74 point 7); the Settings item lands with WP-2.5 and WP-2.7.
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

**WP-2.12 Android performance tracking.** Owner: android, then test. Depends on: WP-2.5, WP-2.7, WP-1.13.
- When Nearby shows its first state from the core, both flavors write the startup marker (log tag `WdtStartup`, message `fullyDrawn`). They call `reportFullyDrawn()` of `androidx.activity.ComponentActivity`, never the platform method, which throws on API 19 (PERFORMANCE.md section 6). Both use the canvas color as the launch window background (AS4) and enable StrictMode in debug builds (D-58).
- The nightly emulator job measures AS1 to AS3, AU1 to AU3 and AB1 on `WDT_API_19` and `Medium_Phone_API_37.0` as trends, with the adb commands of the harness (Macrobenchmark refuses emulators). It records how many rows the API 19 frame table keeps and the `START u0` log tag per API level.
- Acceptance: the nightly job is green. A 200 ms main-thread delay in `Application.onCreate` fails the AS1 trend on both emulators, and a 200 ms delay before the first Nearby state fails the AS2 trend. The legacy flavor reaches the marker on API 19 with no `SecurityException`. A wake lock left held fails AB1.

**Checkpoint H1** (owner, about 45 minutes, test-only, no promotion): Xperia M2 with the legacy APK and a modern phone with the modern APK, against `wdt-cli` or the desktop alpha. Discovery on home Wi-Fi, pairing, files and folders both ways, the H1 reliability steps guided by `device_campaign.py` (Wi-Fi off and on, walking out of range, screen off for 10 minutes), speed check. Performance: `device-report` on both phones (about 10 minutes, plus one unattended hour for AB3).

---

## Phase 3: Desktop app (Windows and Linux)

Runs in parallel with Phase 2 after Phase 1. Exit: all six desktop references pass design review; desktop and phones interoperate; checkpoint H2 prepared.

**WP-3.1 Angular design system.** Owner: angular. Tags: `ui`. Depends on: WP-0.6.
- Title bar with window controls, sidebar navigation with counters, search field, visibility pill with countdown, toasts, modal, segmented control, switches, cards, device tiles, drop zone, tables, speed sparkline, QR view, code boxes. Dark, light and system themes.
- Design system button (OR-10): in non-release builds the title bar shows a "Design system" button next to minimize, which opens the component catalog page with every component and state. Release builds contain neither the button nor the catalog route (Angular production configuration and the Rust `debug_assertions` gate together); a test checks the release bundle for both. Rule: D-74; acceptance includes the production bundle test of D-74 point 5.
- Acceptance: a component catalog page with Playwright screenshots; the button appears in a debug build and is absent from a release build; design review passed.

**WP-3.2 Tauri backend.** Owner: rust. Tags: `security`. Depends on: WP-1.9.
- `wdt-node` composition, commands, Channels and events, settings, single instance, tray (D-44: the `tray-icon` crate with `ksni`, optional on Linux), launch at sign-in, notifications, window state, `send <paths>` from the command line, least-privilege capabilities and strict CSP, sleep prevention during transfers (Windows `SetThreadExecutionState`, Linux logind inhibitor), network change notices to the engine, network self-test.
- D-69 point 5: the hand-over callback only records the request; check the adopted single-instance plugin on both systems for a failure signal, then either show a native message or record the loss as a known limit.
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

**WP-3.10 Desktop performance tracking.** Owner: test. Depends on: WP-3.5, WP-1.13.
- Nightly on Linux and Windows runners, as trends: DS1 to DS5 with the real shell, DU1 (the 400,000-entry table during a transfer from `wdt-cli`), DU2 to DU6. DS5 on Windows runs only once a runner proves that `gdigrab` can capture; until then it is checked on RD-W at H2.
- Acceptance: the nightly job is green on both systems; the H2 brief includes the device report step.

**Checkpoint H2** (owner, about 60 minutes): desktop app on the ThinkPad (Windows 11) and the workstation (Debian, KDE Plasma on Wayland; Q-47) with both phones. Full transfer matrix, UI walkthrough, H2 reliability steps (laptop lid closed during a transfer, router restart, Windows on a Public network), first impressions on code readability (owner skims three WP commits). Performance: `device-report` on the ThinkPad and the Linux workstation, including one cold start after a restart on each. Gate of D-90 (FU-129): before H2 is prepared, a measurement on real Windows 11 with a lossy peer and one that acknowledges only selectively shows whether the yes can come early. If it is missing or unclear, there is no public Windows build.

**Promotion P1** (owner): after H2 passes, `/wdt-promote` opens the pull request from `v2.0.0-AI-agents` into `main`; the owner merges it.

---

## Phase 4: Clipboard everywhere

**WP-4.1 Android clipboard.** Owner: android. Tags: `ui`, `security`. Depends on: Phase 2.
- Automatic sync on API 28 and lower; one-tap flows on API 29+ (button, notification action, Quick Settings tile on modern, text selection entry); receiving with link handling setting; sensitive items skipped; screens legacy 07, modern 03, tablet clipboard panel.
- Copied files (D-68, D-71): announce file clips (API 19 to 28 automatically, API 29 and later by one tap); Copy, Save and Share on an entry request the files into the clipboard cache with `FileProvider` URIs.
- Acceptance: emulator tests on API 28 and 37; screenshots match.

**WP-4.2 Desktop clipboard monitoring.** Owner: rust. Tags: `security`. Depends on: Phase 3, WP-0.S5.
- Windows listener with exclusion formats; Linux X11; Wayland data-control; GNOME fallback; images; link handling; never sync passwords.
- File lists (D-68): read and write `CF_HDROP`, `text/uri-list` and `x-special/gnome-copied-files`; an X11 selection owner window; announcements and serving requests (D-71); the clipboard file cache and its cleanup.
- Acceptance: unit tests per backend; CI tests on X11 (Xvfb) and on a Wayland compositor with data-control.

**WP-4.3 Desktop clipboard screen.** Owner: angular. Tags: `ui`, `security`. Depends on: WP-4.2.
- List with filters, detail pane, link preview (opt-in, fetched by Rust with size and time limits), "When a link arrives" options.
- File entries in every D-71 state, with progress and actions; the "Sync copied files" settings row (D-68, D-71).
- Acceptance: matches `desktop-windows/04`.

**WP-4.4 Clipboard interop tests.** Owner: test. Depends on: WP-4.1, WP-4.3.
- Requested copy in all four pairings; over the limit; file sync off on the source; files moved; unsolicited and late offers declined; a newer request wins (D-71).

---

## Phase 5: Operating system integration

**WP-5.1 Windows shell.** Owner: rust. Depends on: WP-0.S5, Phase 3.
- Classic context menu for files, folders and folder background ("Send with WDT"); Send To shortcut; installer registration and clean removal; global shortcut "Send clipboard"; firewall rule for the app in the installer.
- D-69 points 1 to 4 and 6 with its H2 list; save `$0` in the NSIS macro; decide per-user entries for an MSI install together with WP-8.4.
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
- Phone switches per trusted computer (D-73 point 2), `phoneAlertState`, subscriptions, the queue of unacknowledged alerts.
- Acceptance: emulator tests with `adb emu gsm call` on API 19, 26 and 37.

**WP-6.2 Desktop call UI.** Owner: angular. Tags: `ui`. Depends on: WP-6.1, design for calls (gap).
- Incoming call toast and call window: caller, answer, decline, reply, and audio route status.
- Several phones: labels, stacked toasts, two call windows, history per phone, the Phone alerts group, message toasts (D-73). Also depends on WP-6.5.

**WP-6.3 Linux hands-free audio.** Owner: rust. Depends on: WP-0.S4.
- PipeWire telephony on D-Bus: detect the paired phone as an audio gateway, answer and hang up through the hands-free link, show audio state. Setup guidance when Bluetooth is not paired. Fallback to remote control.
- Two audio gateways, the stored gateway link, one call on computer audio (D-73 point 7).

**WP-6.4 Windows remote control.** Owner: rust. Depends on: WP-6.1.
- Remote answer and decline through WDT. The UI explains that audio stays on the phone.

**WP-6.5 Android incoming messages.** Owner: android. Tags: `security`. Depends on: WP-6.1.
- SMS receiver registered by the receiver service, the `RECEIVE_SMS` flow, `phoneMessage` (D-73, MESSAGES.md).
- Acceptance: emulator tests with `adb emu sms send` on API 19, 26 and 37 (MESSAGES.md Tests).

**Checkpoint H3** (owner, about 45 minutes): calls with Linux hands-free and with Windows remote control, simultaneous calls and SMS to both owner phones (D-73), clipboard on all devices (including copying files on each device, picking Copy on the entry on another device, then pasting, D-71), context menus and share targets.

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

## Phase 8: Profiling, optimisation, hardening and release

Profiling and optimisation come first (WP-8.1a to WP-8.1g, then Gate P). Hardening and release (WP-8.2 to WP-8.6) start after Gate P, so the soak, the security review and the packaging cover the optimised code. Every optimisation keeps the reliability suites green and changes no wire behavior; a change that would needs a decision first (D-58).

**WP-8.1a Desktop startup and idle.** Owner: rust, then angular. Depends on: Phase 7.
- Profile with the D-57 marks, `perf` on Linux, Windows Performance Recorder, and the WebView2 and WebKitGTK inspectors. Shorten the path before the window, defer work behind readiness, cut the initial bundle, check the lazy route splits, measure release profile options (LTO, codegen units, panic strategy) and asset compression, and remove idle timers.
- Acceptance: DS1 to DS5, DU5 and DU6 met on the agent host and in the CI trend; every change has a before and after measurement in the WP report.

**WP-8.1b Desktop UI responsiveness and memory.** Owner: angular, then rust. Depends on: Phase 7.
- Signals and change detection, the 400,000-entry table, progress coalescing (D-58), IPC payload sizes, detached DOM and listener leaks across 100 navigation cycles.
- Acceptance: DU1 to DU4 and DU7 met.

**WP-8.1c Rust engine throughput and CPU.** Owner: rust. Depends on: Phase 7.
- Flame graphs of sender and receiver: AEAD and hashing, read and write sizes, buffer reuse, the stream scheduler, flush batching (E3), the small-files path and the manifest walk.
- Acceptance: T1, T2, T5, T6 and the desktop side of T3 and T4 met; T7 and T8 not worse; engine memory within TRANSFER_RELIABILITY.md section 8; L1 and L2 suites green.

**WP-8.1d Kotlin engine throughput, CPU and memory on Android.** Owner: android. Tags: `security` if the cipher provider changes. Depends on: Phase 7.
- Perfetto on API 37; on API 19, Traceview method tracing (instrumented only, so relative timings) and allocation counts (`atrace` captured no app sections on the API 19 emulator): allocations per chunk (Dalvik GC on API 19), buffer reuse, blocking sockets against coroutines (WP-0.S3 results), hashing on its own thread (E6), the platform ChaCha20-Poly1305 on API 28+ against BouncyCastle.
- Acceptance: the Android sides of T3, T4 and T6 met in the emulator trends and on the phones at H4; legacy engine memory within 24 MiB; no per-chunk buffer allocation.

**WP-8.1e Android startup and UI, modern flavor.** Owner: android. Tags: `ui`. Depends on: Phase 7.
- Macrobenchmark startup and frame timing, and Baseline Profile generation, on a physical phone with API 24 or later (the library refuses emulators), in a session with the owner's modern phone attached. Otherwise Perfetto and the harness on the API 37 emulator. Baseline Profiles only if the D-45 reproducible-build check still passes, with the committed profile treated as a reviewed source file. Lazy creation in the Metro graph; Compose stability and list keys; R8 configuration.
- Acceptance: the modern AS1 to AS4 and AU1 to AU3 budgets met in the API 37 trend and on the modern phone at H4.

**WP-8.1f Android startup and UI, legacy flavor on API 19.** Owner: android. Tags: `ui`. Depends on: Phase 7.
- `am start -W`, the startup marker, `dumpsys gfxinfo` with `debug.hwui.profile`, and Traceview method tracing (relative timings only) on the API 19 emulator: view hierarchy depth, overdraw, class loading, the single dex of D-55, image decoding, the file manager list with 10,000 entries.
- Acceptance: the legacy AS and AU budgets met in the API 19 trend and on the Xperia M2 at H4; B1 within budget.

**WP-8.1g Android battery and background behavior.** Owner: android, then test. Depends on: Phase 7.
- Audit wake locks, Wi-Fi locks, the multicast lock and the foreground service against D-23; beacon intervals; no polling; lock release after a terminal state.
- Acceptance: AB1 and AB2 tests green on API 19 and API 37; AB3 and AB4 measured at H4.

**Gate P (performance).** Owner: test, then architect. The harness runs every budget in CI, on the emulators and on the agent host, and the H4 device steps are prepared. Every budget in PERFORMANCE.md is met, or a decision accepts the miss with its reason and a follow-up. The architect records the final numbers in PERFORMANCE.md section 10.

**WP-8.2 Soak and real-device reliability campaign.** Owner: test. Depends on: Gate P. The 12-hour soak on the owner's workstation, `device_campaign.py` with every L4 step of TRANSFER_RELIABILITY.md, one million files in one transfer, and the final service level report. Most failure handling was built and tested since Phase 0 (D-25); this WP proves it at scale on real hardware.
**WP-8.3 Accessibility and localization.** TalkBack, keyboard-only use, screen readers on desktop (NVDA, Orca), contrast. All strings externalized; languages per Q-11.
**WP-8.4 Packaging and signing.** Release workflow, APK signing with the owner's key from CI secrets, Windows installers (signed once SignPath approves), Linux deb and rpm (D-63, D-72), all with the D-44 package check, F-Droid metadata, checksums, SBOM, release notes.
**WP-8.5 Documentation.** User guide, README, CONTRIBUTING (including the style gate), SECURITY.md.
**WP-8.6 Final security review** of the whole system. Tags: `security`.

**Checkpoint H4** (owner, about 2 hours): full manual campaign from MANUAL_TEST_CHECKLIST.md on every device, including the reliability campaign. Performance: the final `device-report` on every device confirms Gate P on real hardware. Release decision is the owner's.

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
- WP-8.4: add F-Droid reproducible builds and winget (D-29); Google Play is deferred (D-45 point 10).
- WP-8.5: add a privacy policy; user documentation does not mention the API 30 file manager difference.
- Feature scope: the file manager covers Android 10 and earlier; Settings drops theme and relay and adds language (desktop) and keep awake; Extras drops the relay.
- WP-0.3 (D-38 to D-42): try AGP 9.5.3 first, fall back to AGP 9.4.1 and Gradle 9.8.1; JDK 17 everywhere with bytecode target 17, proven by `core/*` code with lambdas, sealed classes and string templates running on the API 19 emulator; detekt 2.0.0-alpha.8 and ktlint 2.0 verified on both flavors; `strictly` constraints on legacy pins; Navigation 3 in the modern flavor with the back stack owned by `presentation`.
- WP-0.4 is split (size and host limits): WP-0.4a Rust workspace and `wdt-ipc-contract` with specta bindings, the regeneration and comment guard tests and the 64-bit newtype (D-43); WP-0.4b Angular skeleton with the bridge on the generated bindings; WP-0.4c Tauri app, IPC round trip, `wdt-window-chrome` skeleton (needs WebKitGTK on the host or CI).
- WP-0.S1: check on the API 19 emulator that `bcprov-jdk15to18` classes load from the app (D-42).
- WP-0.5: license allow lists per D-44.
- WP-0.6: Style Dictionary 5 without file header comments.
- WP-2.4, WP-2.5, WP-2.7: navigation split per D-41.
- WP-3.2: contract tests cover command and event names.
- D-45 to D-50 (2026-12-14): WP-0.3 implements the Kotlin `EventStream` per D-50 and checks the generated locale list (D-48); WP-0.4b follows the optional-field rule (D-49) and the translation startup order (D-48); WP-0.S6 tests the OS_INTEGRATION.md "Desktop window" table (D-46); WP-3.2 adds the `wdt-sleep-prevention` crate (D-47); WP-3.9 adds the GNOME and KDE inhibit flag check, the battery sleep test and the Fluent isolation check; WP-8.4 adds the F-Droid recipe draft, the reproducible-build CI job (D-45).
- New risk: pre-release tool APIs (detekt alpha, specta) change before their stable releases.
- New risks: Google Play refusing the SMS or call-log permissions (dormant while Play is deferred, D-45 point 10); the frameless window not reaching native behavior (WP-0.S6); translation drift (glossary in docs/design).

## 4. Risks

| ID | Risk | Mitigation |
|---|---|---|
| R1 | KitKat CPU too slow for encryption and hashing at Wi-Fi speed | Measure in WP-0.S1 and H1; accept device-limited speed; never block the UI. S3: about 5 MiB/s per stream on the API 19 emulator, limited by Bouncy Castle ChaCha20-Poly1305; D-64 |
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
| R20 | A future AGP drops legacy multidex before the legacy APK fits in one dex file | D-55: single dex as the goal, CI check against two dex files in the legacy release APK, R8 for legacy debug and test builds; if that is not enough the owner chooses between holding AGP and legacy minSdk 21 |
| R21 | Performance budgets set before measurement are wrong | Baselines from WP-0.4e on; a budget changes only by a status note on D-58 with data (PERFORMANCE.md) |
| R22 | WebView start dominates desktop cold start and is outside our control | The window and its canvas background appear before the WebView (D-57); the WebView share is measured separately; budgets confirmed on the owner's machines |

## Amendments from D-35, D-45, D-57 and D-58 (2026-12-14)

- WP-0.4c (D-57): create the main window in code with the saved geometry, `decorations: false`, the canvas background and the language in the start URL; before the window only the command line, the single instance check and one settings read; a stand-in node behind the readiness state (`starting`, `ready`, `failed`); the static splash in `index.html` as a sibling of the root (title bar strip as drag region, logo and name); Angular renders the title bar first and removes the splash when readiness is `ready` and the placeholder screen has rendered; failure view, the "Starting…" line after 3 seconds, the frontend failure report and the 20-second native dialog; startup marks with `WDT_STARTUP_TRACE`; tests that compare the canvas color in Rust and `index.html` with `design/tokens.json`; record the first frames per platform and report which visibility order each needs (Windows once a Windows runner exists, or at H2). Acceptance adds: no light frame in a 60 frames per second recording of 10 starts on the agent host; DS1 to DS4 read from the trace of 20 warm starts.
- WP-0.5: a nightly performance workflow, a placeholder until WP-1.13.
- WP-1.1: apply D-35 (option B) to PROTOCOL.md 7.3 steps 4 and 5, section 7 step 11, 7.5 step 1 and section 8.
- WP-1.6, WP-1.7: consumed retention time in the journal; outcome records for 7 days in the history; expiry cleanup at start (D-35).
- WP-1.9, WP-1.10: the test-only `bench-link` raw TCP command in `wdt-cli` and `jvm-peer` (D-58).
- WP-1.11: the D-35 expiry boundary scenarios on virtual time, just before and just after the period.
- WP-2.2: wake lock and Wi-Fi lock released within 5 seconds of a terminal state (AB1).
- WP-3.1: the title bar renders before backend readiness; search and the visibility pill hidden until ready (D-57).
- WP-3.2: the node starts behind the readiness state; commands wait for it; the failure dialog and the 20-second watchdog (D-57).
- WP-3.3: the Nearby first snapshot ends the splash (D-57).
- WP-3.7 and the Android settings: no retention setting (D-35).
- WP-8.3: the owner's own review of Russian and Ukrainian happens when the owner chooses (Q-27) and is not a gate.

## Amendments from FU-15, FU-16 and Q-37 (2026-12-14)

- WP-0.5: `cargo deny` bans `snow` below 0.10.2, `curve25519-dalek` below 5.1.0 and `serde_json` below 1.0.157 (D-06 rule 8). Linux bundles are deb and rpm; no AppImage, no Arch package (D-63, D-72). No netem scenarios in GitHub CI (Q-37).
- WP-0.7, WP-1.12 and the reliability lab: the netem (loss and reordering) scenarios run only locally on the owner's workstation, never in GitHub CI (Q-37); the lab reports them as "local only" in CI runs.
- WP-1.1: review the FU-16 text in PROTOCOL.md 4.2 to 4.7, 5, 8 and 10, and confirm the numbers marked "proposed": 5 s per handshake frame; 10 connections per 10 s per address; 4 and 16 pending handshakes; 1 and 4 unknown sessions.
- WP-1.2: generate the hostile static-key cases (`es` on the initiator in message 2, `se` on the responder in message 3) and the handshake-limit vectors (PROTOCOL.md section 11 item 15). Copy the official Noise vectors with their MIT notice.
- WP-1.3: the own `snow` resolver with both key checks at the step given in the vectors; `zeroize` key holders with no derived `Debug`; `fixed_ephemeral_key_for_testing_only` in clippy `disallowed-methods`; one deadline per frame; `deviceHello` after trust; listener per visibility (4.6); duplicate sessions (4.7); the section 8 limits; tamper tests through the real connection code; RFC 5869 HKDF vectors; a nonce vector produced by `snow`.
- WP-1.4: the same in Kotlin, plus the canonical check before `generateSecret` and an own all-zero check; a constant-time comparison in `core/crypto`; detekt `ForbiddenMethodCall` for `SHA1PRNG`, `setSeed`, `SecureRandom(byte[])` and provider insertion; `HKDFBytesGenerator` with the RFC 5869 vectors; the plaintext check before encrypting; the frame-clock silence watchdog; the injected-counter nonce test; one `split()` only with the handshake state wiped after it; copies of the handshake hash and remote static key; the ephemeral key injection internal to tests.
- WP-1.10: interop in all four pairings adds hostile public keys, a one-byte-at-a-time sender, and simultaneous connections in both directions.
- WP-2.2: on Android, the listener closes in Hidden mode except while the pairing screen is open (D-08).
- WP-3.2: the tray uses the `tray-icon` crate with `default-features = false` and `ksni` on both systems. No manifest section enables Tauri's `tray-icon` feature, and `tauri.conf.json` has no `trayIcon`. The tray is created inside `catch_unwind`; a failure means no tray. Without a tray, launch at sign-in starts minimized and every tray action stays in the window. First step: check the tray on KDE Plasma (X11 and Wayland), on GNOME with and without the AppIndicator extension, and on Windows on Tauri's main-thread event loop; if Windows fails, use the `--features` fallback of D-44. Acceptance adds: with the AppIndicator library blocked (the FU-19 `LD_PRELOAD` method) the app starts and runs without a tray, and the built deb and rpm name no AppIndicator or dbusmenu package.
- WP-0.5: the Unlicense joins the `cargo deny` allow list (D-44).
- WP-8.1a: keep `panic = "unwind"` in release builds while the tray relies on `catch_unwind`.
- WP-8.4: the third-party notices carry the D-06 rule 9 attributions and the Unlicense text of `ksni`. The D-44 Linux package check fails when deb `Depends` or `Recommends`, or rpm `Requires` names an AppIndicator or dbusmenu package. No AppImage (Q-38, D-63).
- WP-8.6: the final security review checks D-06 rules 1 to 10.

## Amendments from FU-21 (2026-12-14)

- WP-0.5: two license allow lists per D-44 (shipped, and build and test), which settles JUnit 4 (EPL-1.0) and `caniuse-lite` (CC-BY-4.0); FFmpeg comes from `apt` on the Ubuntu runner as an external tool. KVM on hosted Linux runners is unconfirmed (PROFILING_AND_CLOCKS.md section 7); the emulator jobs may need a larger runner or self-hosted hardware.
- WP-1.6, WP-1.7: retention time through the `UptimeClock` (D-35 point 2), with platform calls only; the researcher adds the system-interface crate rows when adopted.
- WP-8.2: the D-35 sleep tests with Modern Standby, `s2idle` and `deep`, and a physical Android phone.
- FU-17 (test lane): the same L4 sleep-test detail goes into TRANSFER_RELIABILITY.md.

## Amendments from D-59 to D-62 (2026-12-15)

- WP-0.4c: platform clock calls live in `desktop/crates/wdt-platform-clock`, the only crate allowed `unsafe` (D-59); settings and geometry per D-61; the D-62 IPC rules (free-text newtype, bounded trace, `compile_error!` for plain release builds, navigation limited to the app origin).
- WP-0.4f: try `freezePrototype: true` and keep it if every test passes.
- WP-0.5: a Windows-target clippy check and the Windows clock tests; the release job builds only through `cargo tauri build` (D-62). The Windows runner runs `cargo test -p wdt-desktop` and starts the `cargo tauri build` app once with `WDT_STARTUP_TRACE`, passing on the first contentful paint mark (D-62 point 4 note). The Linux clock tests follow D-59 point 7 as corrected.
- WP-3.2: the log file, "Open log folder" and "Restart" in the startup dialog, Fluent dialog strings (D-57 point 10 note); every quit path goes through the geometry saver (D-61); single-instance hand-over data is untrusted (D-62); the Windows notification identity uses `com.revik.wdt` (D-60). `wdt-window-chrome` and `wdt-sleep-prevention` need a D-59 status note before any `unsafe`. IPC-driven log records are written once per kind or rate limited, and the log file has a maximum size (D-62 point 2 note).
- WP-3.3: the failure view gets the same buttons.
- WP-3.7: language changes write through the single settings owner (D-61).
- WP-8.4: the desktop entry name and installer codes follow D-60. (confirmed by the owner, Q-39)
- The D-35 retention-time WP adds `SystemUptimeClock` to `wdt-platform-clock` with its "Unsafe code" row.

## Amendments from owner answers Q-56 to Q-62 (2026-12-22)

- Spikes: each `spikes/<id>/` folder is deleted by the WP that replaces its last use (D-75 accepted, Q-59). The reliability lab keeps driving the S3 peer until the production engine replaces it (WP-1.12); the Windows shell check keeps S5 until WP-5.x.
- Phone alerts (D-73): history in memory only (Q-56); the four per-computer switches on the phone, off by default (Q-58); the Android 17 one-time-code hold is accepted and the computer shows a short note (Q-61).
- After v2.0: replying to an incoming SMS from the computer (Q-57: "No for now, but in future yes"). PROTOCOL.md section 12 describes how a later version adds it; v2.0 ignores unknown capability strings.
- No CODEOWNERS file (Q-62).
