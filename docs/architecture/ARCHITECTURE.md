# Architecture overview

Owner: `wdt-architect`. Decisions referenced as D-xx are in `DECISIONS.md`. Module lists are the starting point. The architect may adjust them in WP-0.3 and WP-0.4, and records the change here.

## 1. System view

```
 ┌──────────────────────┐      UDP beacons 239.255.47.1:47001       ┌───────────────────────┐
 │ Android (Kotlin)     │ <───────────────────────────────────────> │ Desktop (Rust+Tauri)  │
 │ legacy | modern APK  │      TCP 47001, Noise XX, records         │ Windows | Linux       │
 │                      │ <───────────────────────────────────────> │                       │
 └──────────┬───────────┘                                           └───────────┬───────────┘
            │ Bluetooth HFP (calls audio, Linux only)                           │
            └────────────────────────────────────────────────────────────────────┘
 Optional: Quick Share compatibility (desktop receives from phones without WDT).
 No internet relay in v2.0 (D-30): devices meet only on the local network.
```

Every device runs the same logical node:

1. Identity: static X25519 key pair, device name, device kind, platform.
2. Discovery: announces itself according to visibility and keeps a live peer list.
3. Session layer: TCP plus Noise XX, trust checks, SAS confirmation, typed records.
4. Services on top of sessions: transfer, clipboard, presence, calls.
5. Persistence: trust store, transfer journal, history, clipboard history, settings.
6. Presentation and UI: state holders that expose immutable view state, and renderers.

## 2. Android modules (`android/`)

| Module | Kind | Responsibility |
|---|---|---|
| `build-logic` | Gradle | Convention plugins: `wdt.kotlin-jvm-base` (shared Kotlin JVM setup), `wdt.kotlin-jvm-module` (shipped, with the API 19 signature check), `wdt.kotlin-jvm-unshipped-module` (`jvm-peer`, `interop-tests`, `simulation`), the root plugin `wdt.module-boundaries` (no shipped module depends on an unshipped one, in any configuration) (D-56), Android library, flavors, Metro, lint, detekt, ktlint, legacy pins. Compiled and run on the build JDK 21; every module it configures compiles with the JDK 17 toolchain at target 17 (D-51), against compileSdk 37.1 (D-52) |
| `core/eventstream` | Kotlin JVM | `EventStream` with one bounded buffer per event type (64 by default), a non-suspending `publish`, and `subscribe` yielding `EventStreamOutcome` (`ReceivedEvent` or `EventStreamLagged(skippedEventCount)`); state stream helpers (D-11, D-50) |
| `core/protocol` | Kotlin JVM | Wire types, JSON control codec, binary record codec, limits, error codes |
| `core/crypto` | Kotlin JVM | Noise XX with the hostile key checks of D-06 rule 1, SAS derivation, fingerprints, identity key generation, constant-time comparison (BouncyCastle `bcprov-jdk15to18` lightweight API, D-42) |
| `core/session` | Kotlin JVM | Connection lifecycle, handshake, trust decisions, record routing |
| `core/discovery` | Kotlin JVM | Beacon codec, peer list state machine, over an abstract datagram channel |
| `core/transfer` | Kotlin JVM | Transfer state machine without I/O (D-25): sender scheduler, receiver writer decisions, chunking, BLAKE3, entry digests, journal interface, resume, reliability rules of PROTOCOL.md section 7, retention time over the `UptimeClock` interface (D-35) |
| `core/simulation` | Kotlin JVM, unshipped | Seeded scheduler, simulated transport and crash-consistent file store, and the L1 reliability suites that use them in its own tests (D-56: shipped modules' tests may not depend on it) |
| `core/jvm-peer` | Kotlin JVM application, unshipped | Command-line peer on the pure Kotlin core with the same commands, `--json` output and `--trace` option as `wdt-cli`; used by the interop suite and the reliability lab |
| `core/clipboard` | Kotlin JVM | Clipboard item model, classification (link, text, code, image, files), sensitivity rules, the sync rules for copied files: announcements, pending requests, the answers to requests and their limits (D-68, D-71) |
| `core/telephony` | Kotlin JVM | Phone alerts (D-14, D-73): call and message event models, command handling, capability negotiation. Consumes the call state and incoming message streams of `platform`, applies the switches per trusted computer and each computer's `phoneAlertSubscription`, produces `phoneAlertState` per computer, keeps the in-memory queue of unacknowledged messages and missed calls (PROTOCOL.md 6.1) |
| `core/interop-tests` | Kotlin JVM, unshipped | Interop suite against `wdt-cli` (test-only module) |
| `data/persistence` | Android library, minSdk 19 | Framework SQLite repositories, SharedPreferences settings, migrations |
| `platform` | Android library, minSdk 19 | Sockets, multicast lock, network monitor, local network permission, storage (MediaStore, SAF, files) and `FileSelectionCapabilities` (built-in file manager on API 19 to 29 only, D-32), notifications, receiver foreground service, share target, sharing shortcuts, process-text, clipboard access per API level (reading and writing `ClipData` with URIs, the `FileProvider` and the clipboard file cache, D-68), telephony observer and actions, the incoming SMS receiver registered by the receiver service while "Messages on this computer" is on for a computer (D-73), QR decoding (ZXing core) and camera frame sources (Camera API 1 for legacy, CameraX for modern), and the `UptimeClock` on `SystemClock.uptimeMillis()` (D-35) |
| `presentation` | Kotlin, no Android UI | One state holder per screen: Nearby, SendSheet, FileBrowser (API 19 to 29, D-32), ShareTo, Sending, IncomingRequest, Clipboard, Pairing, Devices, Settings, Transfers, Calls. Text leaves this layer as typed `UserText` values, never as strings (D-33). Owns navigation: `NavigationBackStack`, a state stream of an immutable list of typed destinations that both UIs render (D-41) |
| `localization` | Android library, minSdk 19 | String and plural resources in English, Russian and Ukrainian, one copy for both UI flavors and for notifications, and `UserTextResolver`, which turns `UserText` values into localized text (D-33) |
| `design-resources` | Android library, minSdk 19, resources only | The bundled fonts as `res/font` files (Inter 4.1 regular, medium, semibold and bold; JetBrains Mono 2.304 regular and medium; complete and unmodified, D-44) and one generated vector drawable per icon of `design/icons/` (`icon_<name>`, inflated by AppCompat on every API level through `vectorDrawables.useSupportLibrary`). Both flavors share it through `api` dependencies of `ui-modern` and `ui-legacy`. Its files come from `tools/design-tokens/` and are committed (D-13). Added by WP-0.6a as `design-fonts`, renamed and given the icons by WP-0.6b |
| `ui-modern` | Android library, minSdk 24 | Compose screens, phone and tablet adaptive layouts, Material 3 dark theme from tokens (D-34), Navigation 3 rendering the presentation back stack (D-41) |
| `ui-legacy` | Android library, minSdk 19 | View-based screens for phones, dark theme and styles from tokens (D-34); one activity renders the presentation back stack without a navigation library (D-41) |
| `app` | Android application | Flavors `legacy` and `modern`, Metro application graph, manifest merging per flavor, and the launcher icons from the owner's logo in its `res` (WP-0.6c, `android/app/README.md`): an adaptive icon with a monochrome layer from API 26, square and round PNG icons for API 19 to 25 |

Kotlin packages are `com.revik.wdt.<module>`, and each Android module's namespace uses the same package; the application ID stays `com.revik_o.wdt` (D-53). A module name with a hyphen drops it: `design-resources` has the namespace `com.revik.wdt.designresources`.

Dependency direction: `ui-*` → `localization` → `presentation` → `core/*` ← `platform`, `data/persistence`. `ui-*` also depend on `design-resources`, which depends on no project module. `platform` does not depend on `localization` or `presentation`: it receives the texts of its notifications through constructor-injected interfaces that `app` implements with `UserTextResolver`. `app` wires everything. `core/*` never depends on Android.

## 3. Desktop modules (`desktop/`)

| Crate or folder | Responsibility |
|---|---|
| `crates/wdt-eventstream` | `EventStream` with one tokio `broadcast` channel per event type, capacity 64 per type, whose `subscribe` yields `Result<Arc<E>, EventStreamLagged { skipped_event_count }>`; `ObservableState` on tokio `watch` (D-11, D-50) |
| `crates/wdt-protocol` | Wire types, codecs, limits, error codes (serde camelCase) |
| `crates/wdt-crypto` | Noise XX through `snow` with an own resolver that rejects non-canonical and low-order public keys (D-06 rule 1), SAS, fingerprints, identity keys held in wiping holders |
| `crates/wdt-session` | Connection lifecycle, handshake, trust decisions, record routing |
| `crates/wdt-discovery` | Beacons, peer list, multicast and broadcast sockets |
| `crates/wdt-transfer` | Transfer state machine without I/O (D-25) plus its drivers: folder walker, scheduler, chunking, BLAKE3, entry digests, receiver writer, journal, resume, reliability rules of PROTOCOL.md section 7, retention time over its own `UptimeClock` trait, implemented for `wdt-platform-clock`'s `SystemUptimeClock` (D-35, D-59) |
| `crates/wdt-platform-clock` | Reads the operating system clocks through the platform calls and does nothing else: `SystemMonotonicClock` (`CLOCK_MONOTONIC` on Linux, `QueryPerformanceCounter` on Windows) for the startup marks (D-57), and `SystemUptimeClock` (`CLOCK_MONOTONIC` on Linux, `QueryUnbiasedInterruptTime` on Windows) for retention time (D-35), each returning nanoseconds or `ClockReadingError`. `rustix` on Linux, `windows-sys` on Windows. Exports no trait and no test double; consumers own their ports. One of the two crates allowed `unsafe`, with `wdt-window-chrome`: its own lint tables, the guard tests for both crates, and the review rule of D-59 |
| `crates/wdt-simulation` | Test-only: seeded scheduler, simulated network and crash-consistent file store for the L1 reliability suites |
| `crates/wdt-storage` | SQLite trust store, journal, history, clipboard history, the clipboard file cache (`ClipboardFileCache`, D-68), settings, key storage (OS keychain, file fallback) |
| `crates/wdt-clipboard` | Clipboard read, write and monitoring per platform, sensitivity detection. On Linux: XFixes on X11, `ext_data_control_manager_v1` or else `zwlr_data_control_manager_v1` on Wayland, focused-window reads without either (GNOME). Produces the event stream `ClipboardChange` (copied, a copy of files as its list of locations, or cleared) and the state `ClipboardMonitoringMode`, both consumed by the clipboard sync service in `wdt-node`, which writes received text, images and file lists through `ClipboardWriter` (D-15, D-67, D-68) |
| `crates/wdt-telephony` | Phone alerts from every trusted phone (D-14, D-73): consumes the call and message messages that `wdt-node` routes from presence sessions and the HFP events, keys calls and messages by phone, acknowledges recorded alerts, sends `phoneAlertSubscription` from the "Phone alerts" setting, keeps the alert history in memory only, and produces the phone alert state stream (per phone: ringing and active calls, history, what the phone shares and allows), consumed by `src-tauri` for notifications and by the frontend over IPC. Linux HFP control through PipeWire telephony on D-Bus, one audio gateway per phone, the stored link from a gateway's Bluetooth address to a device, one call on the computer's audio at a time |
| `crates/wdt-shell-integration` | Install and remove Windows and Linux file manager entries, Send To, desktop entries, autostart helpers |
| `crates/wdt-node` | Composition of the services above into one running node, exposed as async API plus event streams. Its clipboard sync service announces copied files, keeps the pending requests, answers requests by starting transfers through the transfer service, and publishes the clipboard history state (D-71) |
| `crates/wdt-cli` | Reference peer for tests and debugging: discover, pair, send, receive, clipboard, simulate calls, generate vectors, `--trace`, and in test builds `trust import` and `--fault-plan` |
| `crates/wdt-ipc-contract` | Every type that crosses the Tauri IPC boundary (command arguments and results, event payloads, Channel messages) with serde and specta derives, the 64-bit number newtype, and its guard tests: the regenerated TypeScript file must match the committed one and contain no comments and no required `null` type; the Rust sources must give every `Option` field the omit-when-absent serde options, keep `Option` out of tuple positions, nested types and aliases, and use no `rename` attribute. Depends on `wdt-protocol` only for `SafeJsonInteger`, so IPC and the wire share one limit, `ProtocolLimits::MAXIMUM_JSON_INTEGER` (2^53 − 1). No Tauri dependency (D-43, D-49) |
| `crates/wdt-window-chrome` | Native side of the custom title bar (D-31, D-46, D-65): on Windows 11 the overlay child window over the maximize button that answers `HTMAXBUTTON` for the snap layouts flyout, and the system menu on right click; on Linux the window menu through `gdk`, the button layout from the settings portal, `kwinrc` or GNOME's `button-layout` key with its completion to three buttons, and GNOME's double-click action. Every Win32 and GTK call runs on the main thread, reached through a oneshot channel that `async` commands await. Resize borders on Windows and the shadow come from Tauri; the frontend draws the Linux resize handles. `unsafe` only in its Windows module, under the D-59 status note of 2026-12-21 |
| `crates/wdt-sleep-prevention` | Keeps the computer from idle sleep while transfers move data (D-36, D-47): a pure policy over active transfers, the setting and the release delay, a Windows power request and a Linux portal inhibitor with a logind fallback. No Tauri dependency |
| `crates/wdt-quickshare` | Phase 7: Quick Share receive compatibility |
| `src-tauri` | Tauri app: commands, channels, events (all typed by `wdt-ipc-contract`), the tray through the `tray-icon` crate with the `ksni` backend on Linux, optional there (D-44), windows, single instance, deep links and CLI arguments, notifications, wiring of `wdt-sleep-prevention` to transfer state and the setting (D-47), Rust-side strings in three languages through Fluent (D-33, D-48), the startup order with the window before the node, the backend readiness state and the startup marks on `wdt-platform-clock` (D-57, D-59), application identifier `com.revik.wdt` (D-60), the startup settings file with its single owner and the window geometry saver (D-61), and the WebView boundary rules: cleaned and bounded IPC text, navigation limited to the app origin, no development mode in release builds, an untrusted single instance hand-over (D-62) |
| `frontend` | Angular app: design system (dark theme only, D-34) on the generated token properties and icon paths and the bundled Inter and JetBrains Mono `woff2` files (D-13, from `tools/design-tokens/`), custom title bar with its own move start and Linux resize handles (D-31, D-65), shell layout, feature screens, bridge services that call `invoke` and `listen` by hand with the generated TypeScript types (D-43), translations loaded before bootstrap with `@angular/localize` (D-33, D-48), the static splash in `index.html`, a title bar that renders before backend readiness, and lazy routes for every screen except Nearby (D-57) |

`desktop/Cargo.lock` is generated by Cargo and begins with Cargo's fixed two-line `#` header, which Cargo writes on every run and offers no option to disable; it is not project source, and the style gate does not scan it (VERSION_BASELINE.md).

### Unsafe code

The workspace forbids `unsafe`. Only the crates named in D-59 may contain it: `wdt-platform-clock`, and since the status note of 2026-12-21 the Windows module of `wdt-window-chrome`. Every `unsafe` block has one row here, because the code carries no comments. The security reviewer checks each row against the code; a work package that adds, changes or removes a block is tagged `security`.

| Crate | File and function | Call | Documented preconditions | Why they hold |
|---|---|---|---|---|
| `wdt-platform-clock` | `windows_clock_reading.rs`, `query_counter` | `QueryPerformanceCounter(*mut i64) -> BOOL` | The pointer refers to a writable `i64` | It points to a local `i64` of the same function, which outlives the call. A zero result becomes `ClockReadingError`; Microsoft documents that the call always succeeds on Windows XP and later |
| `wdt-platform-clock` | `windows_clock_reading.rs`, `query_frequency` | `QueryPerformanceFrequency(*mut i64) -> BOOL` | The pointer refers to a writable `i64` | As above. The frequency is read once and cached; zero or a negative value becomes `ClockReadingError` |

Planned by D-35 and D-59: `QueryUnbiasedInterruptTime(*mut u64) -> BOOL` for `SystemUptimeClock`, added with its row by the work package that implements retention time.

Planned by D-59 point 6 and D-65: the `src/windows/` module of `wdt-window-chrome`, added with its rows by WP-3.2. It holds the thin Win32 wrappers, the `SUBCLASSPROC` callback, the two functions over the subclass reference data with their invariant, and the overlay constructor (26 items in the spike, a guide and not a limit). A row may name several wrappers, function by function, when their arguments are only handles and plain values and so share their preconditions.

## 4. Main flows

### Send (any device to any device)

1. The user selects items (system pickers, the built-in file manager on Android 10 and earlier (D-32), share sheet, drag and drop, context menu, Send To).
2. The presentation layer calls `TransferService.send(peer, items)`.
3. The session layer connects, runs Noise XX, and checks trust. Unknown peers trigger the SAS confirmation on the receiver, with the same code shown on the sender.
4. Sender sends `TransferOffer`. Receiver answers `TransferDecision` (auto-accept for trusted devices if enabled).
5. Sender opens data connections and streams the manifest and chunks. Receiver verifies each chunk, writes it, journals it and acknowledges in batches.
6. Both sides publish progress through event streams. The UI renders progress, speed, ETA and the per-file list.
7. On completion, both sides store a history entry. The receiver shows a notification with "Open" and "Show in folder".

### Discovery

Beacon loop by visibility mode. Peer list state machine: `Seen → Online → Stale → Offline`, with last-seen from history for offline trusted devices ("Last seen 2 h ago").

### Presence session

While both sides run (Android with its foreground service), a trusted phone and computer keep one idle session open with keepalive pings. Clipboard pushes and call events use it for low latency.

## 5. Threading and lifecycle

- Android: one application-scoped `CoroutineScope` owned by the node in the foreground service. Presentation scopes are tied to screens. All IO on `Dispatchers.IO`. The UI collects state with lifecycle awareness.
- Desktop: one tokio runtime owned by `wdt-node`. Tauri commands call into the node. Events go out through the event bridge. The UI thread never blocks. Native window calls (Win32 and GTK in `wdt-window-chrome`) run only on the main thread: an `async` command hops there with `run_on_main_thread` and awaits a `tokio::sync::oneshot` result, never a synchronous receive on a tokio worker (D-65 point 9).
- Desktop startup (D-57): the main window is created first, with the saved geometry and the canvas background, and shows the static splash. The node starts behind it on the runtime. Commands that need the node wait for its readiness state. The splash ends when the backend is ready and the Nearby screen has rendered its first snapshots.

## 6. Errors and logging

- Domain errors are sealed types (Kotlin) or enums (Rust) with stable codes that match PROTOCOL.md where they cross the wire. Each code has one recovery class (`docs/testing/TRANSFER_RELIABILITY.md` section 4).
- Both implementations write the same JSON-lines transfer trace (TRANSFER_RELIABILITY.md section 6). How the Kotlin and Rust sockets are kept byte-compatible: `CROSS_LANGUAGE_NETWORKING.md`.
- Logs never contain a secret, at any level and in any build: private and session keys, pairing tokens, the QR code payload, clipboard content, file content, message text, and the phone numbers and contact names of phone alerts (D-73). The desktop honours `RUST_LOG` in release builds, so the level is not a protection. A type that holds a secret prints a redacted value from `Debug` (Rust) or `toString` (Kotlin). Full file paths of received files never appear at info level or above (D-62). Android uses `Log` behind a small logger interface. Rust uses `tracing`.
- Text that comes from the WebView or from a peer is logged only as a named field after cleaning, never as the tracing `message` field or inside a format string (D-62).

## 7. Test infrastructure outside the products

| Path | Responsibility |
|---|---|
| `tools/transfer-lab/` | Fault-injection runner (network namespaces, Toxiproxy, netem, process and storage faults), scenarios, invariant checker, trace diff, real-device campaign script |
| `tools/vector-generator/` | Independent generator of the conformance vectors in `docs/protocol/vectors/` |
| `tools/performance-lab/` | Performance harness: desktop startup, throughput against raw TCP, micro-benchmarks, Android startup, frames and memory, baseline comparison and device reports (D-58, `PERFORMANCE.md`) |
| `tools/style-gate/`, `tools/branch-guard/`, `tools/agent-lanes.json` | Code rule gate, branch policy hook and agent lanes (D-24) |

## 8. Security model (summary)

Attacker on the same LAN: can see beacons and can try connections and offers. Defenses: Noise XX with trust checks at fixed points, no device details before trust, rejection of non-canonical and low-order keys, final failure on any handshake error, SAS confirmation for new devices, limits on unauthenticated connections, strict input validation, path sanitizing, visibility modes with the listener closed when hidden (D-06, D-08). Details: PROTOCOL.md sections 4 and 10.

Diagnostics, CI and release builds (WP-0.5c security review, FU-57):

- `WDT_STARTUP_TRACE` is a diagnostic that release builds honor, like `RUST_LOG` (section 6). Whoever can set it can already run the app as the user, so it is not a privilege boundary. What keeps it safe is its content and its size. It holds mark names, clock readings, the reveal trigger and, for a policy violation, the directive and the blocked resource; never a secret, a user's file path or peer data. The writer stays bounded: at most 256 entries, the rest dropped and counted, and a symbolic link as the trace path is refused (D-57 point 11). A later diagnostic variable follows the same rules.
- CI starts the release app today: the step "Start the release build and verify its startup trace" of `desktop-extended.yml`, on Linux and on Windows. Once the app opens network listeners (discovery and the session listener), every CI step that starts it, that one and any later one such as a performance lab run, binds the listeners to loopback only or runs the app in a network namespace, so a runner never offers a listener on its network.
- Release binaries embed build paths of the runner (WP-0.5c security review), for example the Cargo registry paths in the panic locations of dependencies. WP-8.4 removes them, with rustc `--remap-path-prefix` for the workspace, the Cargo home and the toolchain, or with Cargo's `trim-paths` profile setting if it is stable by then (researcher check), and checks the built binaries for runner paths.

## 9. Product-wide user interface rules

| Topic | Rule | Decision |
|---|---|---|
| Name | "Wireless Data Transmission" wherever the system or a store shows the app's name; "WDT" in identifiers | D-27 |
| Languages | English, Russian, Ukrainian; every user-visible string externalized; device names, file names, error codes, logs and traces never translated | D-33 |
| Theme | Dark only in v2.0; semantic tokens only, never raw colors | D-34 |
| Desktop window | Custom title bar on Windows and Linux with the native move, resize, tiling, window menu and Windows 11 snap layouts behavior; the move starts after 4 CSS px; minimum window width 500 effective pixels or less | D-31, D-46, D-65 |
| Android file selection | Built-in file manager on API 19 to 29; system pickers on API 30 and later; no All files access | D-32 |
| Desktop startup | One window: the splash is drawn inside the main window, on the canvas color from the first frame, until the app is fully ready | D-57 |
| Performance | Budgets and their measurement in `PERFORMANCE.md`; no telemetry | D-58 |

## 10. Module list changes

| Date | Change | Decision |
|---|---|---|
| 2026-12-13 | Added `android/localization` | D-33 |
| 2026-12-13 | Added `desktop/crates/wdt-window-chrome` | D-31 |
| 2026-12-13 | Removed `desktop/crates/wdt-relay` | D-30 |
| 2026-12-13 | Added `desktop/crates/wdt-ipc-contract`; specta derives live only there, not in `wdt-protocol` | D-43 |
| 2026-12-13 | `presentation` owns the navigation back stack for both UIs | D-41 |
| 2026-12-14 | Added `desktop/crates/wdt-sleep-prevention`; sleep prevention moves out of `src-tauri` | D-47 |
| 2026-12-14 | `wdt-ipc-contract` depends on `wdt-protocol` for `SafeJsonInteger` | D-49 |
| 2026-12-14 | Event streams in `core/eventstream` and `wdt-eventstream` report lag per event type | D-50 |
| 2026-12-14 | Kotlin package base `com.revik.wdt` for every Android module | D-53 |
| 2026-12-14 | Added `tools/performance-lab/` | D-58 |
| 2026-12-15 | Added `desktop/crates/wdt-platform-clock`, the only crate allowed `unsafe`; it replaces the nested `desktop/src-tauri/monotonic-clock` of WP-0.4c, and `wdt-transfer` implements its `UptimeClock` over it | D-59 |
| 2026-12-21 | `desktop/crates/wdt-window-chrome` joins the `unsafe` exception for its Windows module only; the guard tests list both crates | D-59, D-65 |
| 2026-12-22 | Added `android/design-resources` (WP-0.6a as `design-fonts`, renamed with the icon drawables in WP-0.6b): bundled fonts and generated icons, shared by both flavors | D-13 |
