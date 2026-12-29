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
| `build-logic` | Gradle | Convention plugins: `wdt.kotlin-jvm-base` (shared Kotlin JVM setup), `wdt.kotlin-jvm-module` (shipped, with the API 19 signature check), `wdt.kotlin-jvm-unshipped-module` (`jvm-peer`, `interop-tests`, `simulation`), the root plugin `wdt.module-boundaries` (no shipped module depends on an unshipped one, in any configuration) (D-56); `wdt.android-common` (compileSdk, Java and Kotlin target 17, lint), `wdt.android-library` (minSdk 19), `wdt.android-application` (the flavors, the version codes of D-04, legacy multidex), `wdt.compose`, `wdt.metro`, `wdt.legacy-pins` (the `strictly` constraints of the `legacyLibs` bundle `platformPins`, D-38), `wdt.static-analysis` (ktlint, and detekt with `check` running `detektMain` and `detektTest`), `wdt.license-check` and the root plugin `wdt.license-check-aggregation` (`checkLicenses`, D-70). Compiled and run on the build JDK 21; every module it configures compiles with the JDK 17 toolchain at target 17 (D-51), against compileSdk 37.1 (D-52) |
| `core/eventstream` | Kotlin JVM | `EventStream` with one bounded buffer per event type (64 by default), a non-suspending `publish`, and `subscribe` yielding `EventStreamOutcome` (`ReceivedEvent` or `EventStreamLagged(skippedEventCount)`); state stream helpers (D-11, D-50) |
| `core/protocol` | Kotlin JVM | Wire types, JSON control codec with its own strict parser and no JSON library (D-81), binary record codec, the record checks of PROTOCOL.md section 5 with the BLAKE3 digest of each received chunk (BouncyCastle `Blake3Digest`, D-42), QR code and local address rules, the pairing token with its constant-time comparison (D-06 rule 7), the cleaning of text from peers (PROTOCOL.md 10.1), limits, error codes |
| `core/crypto` | Kotlin JVM | Noise XX with the hostile key checks of D-06 rule 1, the two sides of the code exchange (nonces, commitment, check, SAS; PROTOCOL.md 4.4, D-91), fingerprints, identity key generation, the constant-time check of Diffie-Hellman results (BouncyCastle `bcprov-jdk15to18` lightweight API, D-42). Depends on `core/protocol`, which owns `DeviceFingerprint`, `ProtocolFailure` and the limits; never the other way round. Its tests also run on both emulators: `app` takes them as a jar through the configuration `deviceTestElements`, so their names are in camelCase, and a class named `*HostOnlyTest` stays on the JVM. `detekt.yml` lets only named callers use the test hooks |
| `core/session` | Kotlin JVM | Connection lifecycle, handshake, trust decisions, record routing, the place of each message of the code exchange (PROTOCOL.md 4.4 rule 6) |
| `core/discovery` | Kotlin JVM | Beacon codec, peer list state machine, over an abstract datagram channel |
| `core/transfer` | Kotlin JVM | Transfer state machine without I/O (D-25): sender scheduler, receiver writer decisions, chunking, BLAKE3 digests of the chunks it reads and of entries (received chunks are hashed in `core/protocol`), journal interface, resume, reliability rules of PROTOCOL.md section 7, retention time over the `UptimeClock` interface (D-35). Its ports, inputs, outputs, journal records and trace follow the contract of PROTOCOL.md 7.14 and 7.15 (D-76), its drivers the duties of a record consumer (section 4) |
| `core/simulation` | Kotlin JVM, unshipped | Seeded scheduler, simulated transport and crash-consistent file store, and the L1 reliability suites that use them in its own tests (D-56: shipped modules' tests may not depend on it) |
| `core/jvm-peer` | Kotlin JVM application, unshipped | Command-line peer on the pure Kotlin core with the same commands, `--json` output and `--trace` option as `wdt-cli`; used by the interop suite and the reliability lab |
| `core/clipboard` | Kotlin JVM | Clipboard item model, classification (link, text, code, image, files), sensitivity rules, the sync rules for copied files: announcements, pending requests, the answers to requests and their limits (D-68, D-71) |
| `core/telephony` | Kotlin JVM | Phone alerts (D-14, D-73): call and message event models, command handling, capability negotiation. Consumes the call state and incoming message streams of `platform`, applies the switches per trusted computer and each computer's `phoneAlertSubscription`, produces `phoneAlertState` per computer, keeps the in-memory queue of unacknowledged messages and missed calls (PROTOCOL.md 6.1) |
| `core/interop-tests` | Kotlin JVM, unshipped | Interop suite against `wdt-cli` (test-only module) |
| `core/conformance` | Kotlin JVM with `wdt.kotlin-jvm-module`, test-only | Vector loaders and conformance suites over `docs/protocol/vectors/` (copied into its resources), run by the JVM tests of `core/*` and, through `app` `androidTest`, on the API 19 and API 37 emulators. Consumed only by test configurations; a `wdt.module-boundaries` rule and a release APK check keep it out of every release build (D-77) |
| `data/persistence` | Android library, minSdk 19 | Framework SQLite repositories (the duties of the trust store: section 4, "Trust store, sessions and record consumers"; the memory of compared codes, D-91), SharedPreferences settings, migrations |
| `platform` | Android library, minSdk 19 | Sockets, multicast lock, network monitor, local network permission, storage (MediaStore, SAF, files) and `FileSelectionCapabilities` (built-in file manager on API 19 to 29 only, D-32), notifications, receiver foreground service, share target, sharing shortcuts, process-text, clipboard access per API level (reading and writing `ClipData` with URIs, the `FileProvider` and the clipboard file cache, D-68), telephony observer and actions, the incoming SMS receiver registered by the receiver service while "Messages on this computer" is on for a computer (D-73), QR decoding (ZXing core) and camera frame sources (Camera API 1 for legacy, CameraX for modern), and the `UptimeClock` on `SystemClock.uptimeMillis()` (D-35) |
| `presentation` | Kotlin, no Android UI | One state holder per screen: Nearby, SendSheet, FileBrowser (API 19 to 29, D-32), ShareTo, Sending, IncomingRequest, Clipboard, Pairing, Devices, Settings, Transfers, Calls. Text leaves this layer as typed `UserText` values, never as strings (D-33). Owns navigation: `NavigationBackStack`, a state stream of an immutable list of typed destinations that both UIs render (D-41) |
| `localization` | Android library, minSdk 19 | String and plural resources in English, Russian and Ukrainian, one copy for both UI flavors and for notifications, and `UserTextResolver`, which turns `UserText` values into localized text (D-33) |
| `design-resources` | Android library, minSdk 19, resources only | The bundled fonts as `res/font` files (Inter 4.1 regular, medium, semibold and bold; JetBrains Mono 2.304 regular and medium; complete and unmodified, D-44) and one generated vector drawable per icon of `design/icons/` (`icon_<name>`, inflated by AppCompat on every API level through `vectorDrawables.useSupportLibrary`). Both flavors share it through `api` dependencies of `ui-modern` and `ui-legacy`. Its files come from `tools/design-tokens/` and are committed (D-13). Added by WP-0.6a as `design-fonts`, renamed and given the icons by WP-0.6b |
| `ui-modern` | Android library, minSdk 24 | Compose screens, phone and tablet adaptive layouts, Material 3 dark theme from tokens (D-34), Navigation 3 rendering the presentation back stack (D-41) |
| `ui-legacy` | Android library, minSdk 19 | View-based screens for phones, dark theme and styles from tokens (D-34); one activity renders the presentation back stack without a navigation library (D-41) |
| `app` | Android application | Flavors `legacy` and `modern`, Metro application graph, manifest merging per flavor, and the launcher icons from the owner's logo in its `res` (WP-0.6c, `android/app/README.md`): an adaptive icon with a monochrome layer from API 26, square and round PNG icons for API 19 to 25 |

Kotlin packages are `com.revik.wdt.<module>`, and each Android module's namespace uses the same package; the application ID stays `com.revik_o.wdt` (D-53). A module name with a hyphen drops it: `design-resources` has the namespace `com.revik.wdt.designresources`.

Dependency direction: `ui-*` → `localization` → `presentation` → `core/*` ← `platform`, `data/persistence`. `ui-*` also depend on `design-resources`, which depends on no project module. `platform` does not depend on `localization` or `presentation`: it receives the texts of its notifications through constructor-injected interfaces that `app` implements with `UserTextResolver`. `app` wires everything. `core/*` never depends on Android. Inside `core/*`, `core/crypto` depends on `core/protocol` (section 10, 2026-12-28). In Rust the two crates do not depend on each other: `wdt-crypto` owns its own `DeviceFingerprint`.

## 3. Desktop modules (`desktop/`)

| Crate or folder | Responsibility |
|---|---|
| `crates/wdt-eventstream` | `EventStream` with one tokio `broadcast` channel per event type, capacity 64 per type, whose `subscribe` yields `Result<Arc<E>, EventStreamLagged { skipped_event_count }>`; `ObservableState` on tokio `watch` (D-11, D-50) |
| `crates/wdt-protocol` | Wire types, codecs, the record checks of PROTOCOL.md section 5 with the BLAKE3 digest of each received chunk, the pairing token with its constant-time comparison (D-06 rule 7), the cleaning of text from peers (PROTOCOL.md 10.1), limits, error codes (serde camelCase) |
| `crates/wdt-crypto` | Noise XX through `snow` with an own resolver that rejects non-canonical and low-order public keys (D-06 rule 1), the two sides of the code exchange (nonces, commitment, check, SAS; PROTOCOL.md 4.4, D-91), fingerprints, identity keys held in wiping holders |
| `crates/wdt-session` | Connection lifecycle, handshake, trust decisions, record routing, the place of each message of the code exchange (PROTOCOL.md 4.4 rule 6); `ProcessHardening`, which `src-tauri` calls once at start (D-79) |
| `crates/wdt-discovery` | Beacons, peer list, multicast and broadcast sockets |
| `crates/wdt-transfer` | Transfer state machine without I/O (D-25) plus its drivers: folder walker, scheduler, chunking, BLAKE3 digests of the chunks it reads and of entries (received chunks are hashed in `wdt-protocol`), receiver writer, journal, resume, reliability rules of PROTOCOL.md section 7, retention time over its own `UptimeClock` trait, implemented for `wdt-platform-clock`'s `SystemUptimeClock` (D-35, D-59). Its ports, inputs, outputs, journal records and trace follow the contract of PROTOCOL.md 7.14 and 7.15 (D-76), its drivers the duties of a record consumer (section 4) |
| `crates/wdt-platform-clock` | Reads the operating system clocks through the platform calls and does nothing else: `SystemMonotonicClock` (`CLOCK_MONOTONIC` on Linux, `QueryPerformanceCounter` on Windows) for the startup marks (D-57), and `SystemUptimeClock` (`CLOCK_MONOTONIC` on Linux, `QueryUnbiasedInterruptTime` on Windows) for retention time (D-35), each returning nanoseconds or `ClockReadingError`. `rustix` on Linux, `windows-sys` on Windows. Exports no trait and no test double; consumers own their ports. One of the two crates allowed `unsafe`, with `wdt-window-chrome`: its own lint tables, the guard tests for both crates, and the review rule of D-59. Built so far: `SystemMonotonicClock`; `SystemUptimeClock` comes with the work package that implements retention time (D-59 point 1) |
| `crates/wdt-tcp-acknowledgement` | Asks Windows whether the peer's system has acknowledged everything that was written to a TCP socket, and does nothing else (D-90). Only `wdt-session` uses it, and only on Windows; elsewhere the crate offers no function. For tests, the feature `test-support` adds `read_connection_counters` on Windows, which reads the state and the counters of a connection through the same `tcp_information` |
| `crates/wdt-simulation` | Test-only: seeded scheduler, simulated network and crash-consistent file store for the L1 reliability suites |
| `crates/wdt-storage` | SQLite trust store (its duties towards sessions: section 4, "Trust store, sessions and record consumers"), the memory of compared codes (D-91), journal, history, clipboard history, the clipboard file cache (`ClipboardFileCache`, D-68), settings, key storage (OS keychain, file fallback) |
| `crates/wdt-clipboard` | Clipboard read, write and monitoring per platform, sensitivity detection. On Linux: XFixes on X11, `ext_data_control_manager_v1` or else `zwlr_data_control_manager_v1` on Wayland, focused-window reads without either (GNOME). Produces the event stream `ClipboardChange` (copied, a copy of files as its list of locations, or cleared) and the state `ClipboardMonitoringMode`, both consumed by the clipboard sync service in `wdt-node`, which writes received text, images and file lists through `ClipboardWriter` (D-15, D-67, D-68) |
| `crates/wdt-telephony` | Phone alerts from every trusted phone (D-14, D-73): consumes the call and message messages that `wdt-node` routes from presence sessions and the HFP events, keys calls and messages by phone, acknowledges recorded alerts, sends `phoneAlertSubscription` from the "Phone alerts" setting, keeps the alert history in memory only, and produces the phone alert state stream (per phone: ringing and active calls, history, what the phone shares and allows), consumed by `src-tauri` for notifications and by the frontend over IPC. Linux HFP control through PipeWire telephony on D-Bus, one audio gateway per phone, the stored link from a gateway's Bluetooth address to a device, one call on the computer's audio at a time |
| `crates/wdt-shell-integration` | Install and remove Windows and Linux file manager entries, Send To, desktop entries, autostart helpers |
| `crates/wdt-node` | Composition of the services above into one running node, exposed as async API plus event streams. Its clipboard sync service announces copied files, keeps the pending requests, answers requests by starting transfers through the transfer service, and publishes the clipboard history state (D-71) |
| `crates/wdt-cli` | Reference peer for tests and debugging: discover, pair, send, receive, clipboard, simulate calls, generate vectors, `--trace`, and in test builds `trust import` and `--fault-plan` |
| `crates/wdt-ipc-contract` | Every type that crosses the Tauri IPC boundary (command arguments and results, event payloads, Channel messages) with serde and specta derives, the 64-bit number newtype, and its guard tests: the regenerated TypeScript file must match the committed one and contain no comments and no required `null` type; the Rust sources must give every `Option` field the omit-when-absent serde options, keep `Option` out of tuple positions, nested types and aliases, and use no `rename` attribute. Depends on `wdt-protocol` only for `SafeJsonInteger`, so IPC and the wire share one limit, `ProtocolLimits::MAXIMUM_JSON_INTEGER` (2^53 − 1). No Tauri dependency (D-43, D-49) |
| `crates/wdt-window-chrome` | Native side of the custom title bar (D-31, D-46, D-65): on Windows 11 the overlay child window over the maximize button that answers `HTMAXBUTTON` for the snap layouts flyout, and the system menu on right click; on Linux the window menu through `gdk`, the button layout from the settings portal, `kwinrc` or GNOME's `button-layout` key with its completion to three buttons, and GNOME's double-click action. Every Win32 and GTK call runs on the main thread, reached through a oneshot channel that `async` commands await. Resize borders on Windows and the shadow come from Tauri; the frontend draws the Linux resize handles. `unsafe` only in its Windows module, under the D-59 status note of 2026-12-21 |
| `crates/wdt-sleep-prevention` | Keeps the computer from idle sleep while transfers move data (D-36, D-47): a pure policy over active transfers, the setting and the release delay, a Windows power request and a Linux portal inhibitor with a logind fallback. No Tauri dependency. Not in the skeleton: WP-3.2 creates the crate (WP-0.4c brief, "out of scope") |
| `crates/wdt-quickshare` | Phase 7: Quick Share receive compatibility |
| `src-tauri` | Tauri app: commands, channels, events (all typed by `wdt-ipc-contract`), the tray through the `tray-icon` crate with the `ksni` backend on Linux, optional there (D-44), windows, single instance, deep links and CLI arguments, notifications, wiring of `wdt-sleep-prevention` to transfer state and the setting (D-47), Rust-side strings in three languages through Fluent (D-33, D-48), the startup order with the window before the node, the backend readiness state and the startup marks on `wdt-platform-clock` (D-57, D-59), application identifier `com.revik.wdt` (D-60), the startup settings file with its single owner and the window geometry saver (D-61), and the WebView boundary rules: cleaned and bounded IPC text, navigation limited to the app origin, no development mode in release builds, an untrusted single instance hand-over (D-62) |
| `frontend` | Angular app: design system (dark theme only, D-34) on the generated token properties and icon paths and the bundled Inter and JetBrains Mono `woff2` files (D-13, from `tools/design-tokens/`), custom title bar with its own move start and Linux resize handles (D-31, D-65), shell layout, feature screens, bridge services that call `invoke` and `listen` by hand with the generated TypeScript types (D-43), translations loaded before bootstrap with `@angular/localize` (D-33, D-48), the static splash in `index.html`, a title bar that renders before backend readiness, and lazy routes for every screen except Nearby (D-57) |

`desktop/Cargo.lock` is generated by Cargo and begins with Cargo's fixed two-line `#` header, which Cargo writes on every run and offers no option to disable; it is not project source, and the style gate does not scan it (VERSION_BASELINE.md).

### Unsafe code

The workspace forbids `unsafe`. Only the crates named in D-59 may contain it: `wdt-platform-clock`, the Windows module of `wdt-tcp-acknowledgement` (D-90), and from WP-3.2 on the Windows module of `wdt-window-chrome`. Every `unsafe` block has one row here, because the code carries no comments. The security reviewer checks each row against the code; a work package that adds, changes or removes a block is tagged `security`.

| Crate | File and function | Call | Documented preconditions | Why they hold |
|---|---|---|---|---|
| `wdt-platform-clock` | `windows_clock_reading.rs`, `query_counter` | `QueryPerformanceCounter(*mut i64) -> BOOL` | The pointer refers to a writable `i64` | It points to a local `i64` of the same function, which outlives the call. A zero result becomes `ClockReadingError`; Microsoft documents that the call always succeeds on Windows XP and later |
| `wdt-platform-clock` | `windows_clock_reading.rs`, `query_frequency` | `QueryPerformanceFrequency(*mut i64) -> BOOL` | The pointer refers to a writable `i64` | As above. The frequency is read once and cached; zero or a negative value becomes `ClockReadingError` |
| `wdt-tcp-acknowledgement` | `windows_send_progress_query.rs`, `tcp_information` | `WSAIoctl` with `SIO_TCP_INFO`, version 0 | An open socket; a readable `u32` with the version; a writable buffer of at least the size of `TCP_INFO_v0`; a writable `u32` for the returned length; the right sizes. With both overlapped arguments null the call is not overlapped and returns only when it is done | The caller's `BorrowedSocket` keeps the socket open during the call. The three pointers go to locals of the same function, which outlive the call, and both sizes are taken from these locals. The last two arguments are null, so Windows writes nothing after the return. A status other than zero, or a returned length other than the size of `TCP_INFO_v0`, becomes `AcknowledgementError`, and the caller takes an error as a no |

Planned by D-35 and D-59: `QueryUnbiasedInterruptTime(*mut u64) -> BOOL` for `SystemUptimeClock`, added with its row by the work package that implements retention time.

Planned by D-59 point 6 and D-65: the `src/windows/` module of `wdt-window-chrome`, added with its rows by WP-3.2. It holds the thin Win32 wrappers, the `SUBCLASSPROC` callback, the two functions over the subclass reference data with their invariant, and the overlay constructor (26 items in the spike, a guide and not a limit). A row may name several wrappers, function by function, when their arguments are only handles and plain values and so share their preconditions.

## 4. Main flows

### Send (any device to any device)

1. The user selects items (system pickers, the built-in file manager on Android 10 and earlier (D-32), share sheet, drag and drop, context menu, Send To).
2. The presentation layer calls `TransferService.send(peer, items)`.
3. The session layer connects, runs Noise XX, and checks trust. For an unknown peer, the offer of step 4 starts the code exchange before the receiver asks its user, and both devices then show the same code (PROTOCOL.md 4.4). When the sender does not trust the receiver, step 5 waits until the sender's user has compared the code or has chosen to send without one.
4. Sender sends `TransferOffer`. Receiver answers `TransferDecision` (auto-accept for trusted devices if enabled).
5. Sender opens data connections and streams the manifest and chunks. Receiver verifies each chunk, writes it, journals it and acknowledges in batches.
6. Both sides publish progress through event streams. The UI renders progress, speed, ETA and the per-file list.
7. On completion, both sides store a history entry. The receiver shows a notification with "Open" and "Show in folder".

### Discovery

Beacon loop by visibility mode. Peer list state machine: `Seen → Online → Stale → Offline`, with last-seen from history for offline trusted devices ("Last seen 2 h ago").

### Presence session

While both sides run (Android with its foreground service), two devices trusted by pairing keep one idle session open with keepalive pings. Clipboard pushes and call events use it for low latency. A device trusted only from an incoming offer gets no presence session (PROTOCOL.md 4.3, D-76 point 19). The session layer checks every message against the current trust store, and removing a device closes its sessions at once (PROTOCOL.md 4.3 "Trust changes").

### Trust store, sessions and record consumers (D-83)

Three parties share the rules of PROTOCOL.md 4.3 and section 5. The trust store implements `LocalTrustView`, the only way in which the session layer sees trust, over `wdt-storage` on the desktop and `data/persistence` on Android. The session layer (`wdt-session`, `core/session`) checks trust before each record. The record consumers take the records of a session: the drivers of the transfer engine and the pairing, clipboard, presence and phone alert services. The trust store produces the event stream `TrustRevocation`; every session and every record consumer subscribes to it.

Duties of the trust store:

1. The revocation count of a fingerprint rises in the same step as the removal of its entry, so no reader sees one without the other.
2. The count is kept apart from the entry. It outlives the entry and never falls while the process runs. It is not stored, because no session outlives the process. Adding or raising trust does not change it, and neither does restoring the earlier trust after a failed pairing attempt (PROTOCOL.md 4.8 rule 5). That one publishes `TrustRevocation` all the same, so that sessions compare.
3. "Reset identity" removes every entry, replaces the key pair and invalidates the shown pairing token before the identity generation rises, or in the same step. The transaction that deletes the entries also marks every unfinished transfer, whatever the trust of its peer, and empties the memory of compared codes.
4. The store changes first and publishes `TrustRevocation` after that. The stream may lose events, so nothing relies on it alone.
5. Every read of `LocalTrustView` answers from memory without waiting, because it runs before each record. `valid_pairing_token` returns only a token that is unused and has not expired, and none from the moment at which `is_pairing_screen_open` is false (PROTOCOL.md 4.5, D-94). The two change in one step, and the check of a token and its use are one step too. This state lives in memory next to the trust store, not in a view: opening it makes the token, and it ends after 120 seconds on a clock that counts sleep, which every read compares, so a page or an activity that is gone cannot keep it open. The view reports the other closing events and shows a code only while the state is open.
6. A removal is one database transaction: it deletes the entry with every switch that belongs to it (automatic accept, phone alerts), deletes the device from the memory of compared codes, and marks every unfinished transfer with the device. So the trust store, that memory and the journal are in one database. After a restart a marked transfer ends as PROTOCOL.md 4.3 says. The mark is no journal record of PROTOCOL.md 7.14: the driver reads it, the state machine does not. When the transaction fails, nothing is removed, in memory either, and the UI says that the device is still trusted.

Duties of a record consumer:

1. It takes one record at a time and keeps no queue of its own. The bounded queue of the session stays the only one, and the trust check at its exit stays the last step before the record is used.
2. It asks the session again whether trust was removed right before each lasting effect: a journal commit, publishing a file, a clipboard write, a change of the trust store. The session answers this question itself.
3. It subscribes to `TrustRevocation` itself, because a transfer or a request can exist without an open session. It keeps the revocation count and the identity generation from the start of each piece of work. At each event, and after lost ones, it ends the work for which one of them differs, a transfer through `userCommand` `cancel` with `userRequested` (PROTOCOL.md 7.14). A restored trust changes neither, so it cancels no transfer. The consumer does not send the `transferCancel` of an open session; the session layer does.
4. It never waits for the peer or for a user without a timer of its own, because a session whose delivery is blocked does not time out. The 120 seconds for the decision on an offer, the 120 seconds of a pairing attempt, the 10 seconds for each wait of the code exchange and the 120 seconds for the release by the sender's user are its timers (PROTOCOL.md 4.4 rule 5).
5. It ends every session with an explicit graceful close, also right after its last message, and uses the abort only where PROTOCOL.md 7.14 or 4.4 rule 5 names it. It never drops a session in order to close it.
6. It takes the records of a session until it receives the end, also while a user decides and after it has asked for the close itself, or it lets the session go. A session from an unknown device keeps its place among the four until then (PROTOCOL.md section 5, "Closing a session", rule 6), so a consumer that forgets a session keeps strangers out. It lets a session go only when no work on its last record still runs, blocking work included. Cancelling the task that waits for a journal write does not stop the write, so the place would be free while the record is still held, and a stranger could repeat that under new keys (FU-122).
7. What it keeps of a record beyond that needs a limit of its own. For strangers that is the offer that waits for its decision: the receiving side of the transfer engine keeps at most 4 of them. For the next one it gives up the oldest that has neither a code nor an open session: it drops the state machine and deletes the journal records of that offer, after the commit that still runs. Without such an offer it refuses the next one (PROTOCOL.md 7 item 1 and section 8).

### The code exchange (D-91)

Who does what for the six-digit code of PROTOCOL.md 4.4:

- `wdt-crypto` and `core/crypto` offer one type for each side, the committing responder and the initiator. Each is made from the handshake result of one session, draws its own nonce and is used up by each step, so no step can run twice. The code comes only out of the last step, and there is no other way to get one. No type prints a nonce or a code.
- `wdt-session` and `core/session` check the place, the direction and the count of the three messages. They know no code. They also run lines a to d of the checks of a `pairingRequest` (PROTOCOL.md 4.8 rule 1), because the rates are theirs. For line b the session layer only looks; the pairing service checks again and uses the token in one step, and answers `pairingRejected` when it has ended in between. What they cannot know they ask through a small interface, `PairingAdmission`, that the pairing service implements and answers from memory without waiting: whether a request from this fingerprint is the expected crossing one (true once for each start by the user), and whether strangers are paused. A second request is a repeat (line a) only on the session of its attempt.
- The pairing service is the only owner of the pairing place. It runs lines e to g, takes and frees the place as the table of PROTOCOL.md 4.8 rule 1 says, counts the attempts of strangers, and writes the trust store. All of this happens in one task or coroutine, so two attempts can never both take the place. It publishes one state stream: the attempt, with its code as soon as there is one, and the notice of withdrawn requests. Each attempt in it has an identifier of its own, with or without a code, and the user's answer, a cancel included, carries it back, so an answer to an attempt that is no longer shown does nothing (PROTOCOL.md 4.8 rule 3).
- The pairing service, and the drivers of the transfer engine for an offer, run the exchange: they decide when it starts, send the three messages and hold the timers. They publish the code in their state streams, and `presentation` or the desktop frontend consumes it. The state machines of `wdt-transfer` and `core/transfer` never see it. The driver of the sender counts the codes of a transfer.
- The driver of the sender is the gate for a receiver that is not in the trust store (PROTOCOL.md 4.4 rule 11). One function says whether it is open, from the trust store as it is now and the release in memory, and from nothing in the journal. The driver asks it before it answers `listManifestEntries`, and after a restart before it starts the state machine of a transfer that has listed entries. It publishes the question, with or without a code, and consumes the user's answer. No other part of the engine sends anything about a file of such a transfer before that, and without an answer nothing is sent, so an error in the UI can block a send but never let one through.
- The memory of compared codes (PROTOCOL.md 4.4 rule 11) is a small interface of its own over `wdt-storage` and `data/persistence`, not a part of `LocalTrustView`: remember, forget, and whether a fingerprint is known under a name. The driver of the sender and the pairing service write it. Only the driver of the sender reads it, to say in the question which of the two forms it has.

### Listener and its consumer (D-89)

The session listener (`wdt-session`, `core/session`) produces one event stream: the established incoming sessions, in a hand-over queue of 16 (PROTOCOL.md 4.6). It has exactly one consumer, the node of section 5. The consumer gives each session to the record consumer that its `connectionPurpose` and its first message ask for.

Duties of the listener's consumer:

1. It takes each session at once. Between two sessions it awaits no peer, no user and no storage, the journal included, and nothing that can wait for one of them: no lock that is held during such a wait, and no `send` into a queue that can be full. It starts one task or coroutine for the session and takes the next session.
2. Everything that can wait runs in that task: the first message, a look into the journal, the question to the user, the answer to the peer.
3. It refuses a session by a graceful close in the session's own task, never by leaving it in the queue. The limits on connections and sessions belong to the session layer.
4. It also takes sessions that have ended while they waited. Their task handles the records that came before the end (PROTOCOL.md section 5, "Blocked delivery") and then receives the end, because an ended session keeps its inbound queue, and that of a stranger its place too, until then.

A consumer that stands still costs two things. 16 sessions in the queue and 16 pending handshakes are all that the listener holds, so it then closes every new connection, those of trusted devices included. And each waiting session of a trusted device keeps its inbound queue, up to 4 MiB in Rust and 1 MiB in Kotlin, which passes the engine budget of 64 MiB and 24 MiB, because the worst case with this duty already takes 53.6 MiB and 23.9 MiB of it (all computed, D-89 point 4). The sessions of strangers stay inside the budget also then, because they keep their places: no more than 4, and one for a pairing token, exist at a time, in the queue and in tasks together.

## 5. Threading and lifecycle

- Android: one application-scoped `CoroutineScope` owned by the node in the foreground service. Presentation scopes are tied to screens. All IO on `Dispatchers.IO`. The UI collects state with lifecycle awareness.
- Desktop: one tokio runtime owned by `wdt-node`. Tauri commands call into the node. Events go out through the event bridge. The UI thread never blocks. Native window calls (Win32 and GTK in `wdt-window-chrome`) run only on the main thread: an `async` command hops there with `run_on_main_thread` and awaits a `tokio::sync::oneshot` result, never a synchronous receive on a tokio worker (D-65 point 9).
- Desktop startup (D-57): the main window is created first, with the saved geometry and the canvas background, and shows the static splash. The node starts behind it on the runtime. Commands that need the node wait for its readiness state. The splash ends when the backend is ready and the Nearby screen has rendered its first snapshots.

## 6. Errors and logging

- Domain errors are sealed types (Kotlin) or enums (Rust) with stable codes that match PROTOCOL.md where they cross the wire. Each code has one recovery class (`docs/testing/TRANSFER_RELIABILITY.md` section 4).
- Both implementations write the same JSON-lines transfer trace (TRANSFER_RELIABILITY.md section 6). How the Kotlin and Rust sockets are kept byte-compatible: `CROSS_LANGUAGE_NETWORKING.md`.
- Logs never contain a secret, at any level and in any build: private and session keys, pairing tokens, the QR code payload, clipboard content, file content, message text, and the phone numbers and contact names of phone alerts (D-73). The desktop honours `RUST_LOG` in release builds, so the level is not a protection. A type that holds a secret prints a redacted value from `Debug` (Rust) or `toString` (Kotlin). Full file paths of received files never appear at info level or above (D-62). Android uses `Log` behind a small logger interface. Rust uses `tracing`.
- Text that comes from the WebView or from a peer is logged only as a named field after cleaning, never as the tracing `message` field or inside a format string (D-62). Message senders, contact names and photos and clipboard text never reach logs or traces, and file names and paths never reach traces; the peer-supplied `detail` of an `error` is logged only after the same cleaning (PROTOCOL.md 10.1, D-82 point 7).

## 7. Test infrastructure outside the products

| Path | Responsibility |
|---|---|
| `tools/transfer-lab/` | Fault-injection runner (network namespaces, Toxiproxy, netem, process and storage faults), scenarios, invariant checker, trace diff, real-device campaign script. Built so far (WP-0.7a2, WP-0.7b): rootless namespaces, Toxiproxy, the runner, the I1 to I6 checker, the scenario and trace schemas, the link-flap smoke scenario and the resume-disabled self-test, storage faults (size-limited tmpfs, FAT32 loop image), netem loss, jitter and reordering, and `trace_diff.py`, run against the Rust S3 prototype peer in `spikes/S3/desktop`. GitHub CI runs the `ci` suite and the self-test; netem scenarios run only on the owner's workstation (`--suite netem` before each promotion, owner answer Q-37), and in CI the lab lists them as `localOnly` without touching `tc`. WP-0.7c adds Kotlin traces and pairings; WP-1.12 moves the peers to `wdt-cli` and `jvm-peer` |
| `tools/vector-generator/` | Independent generator of the conformance vectors in `docs/protocol/vectors/`. Created by WP-1.2 |
| `tools/performance-lab/` | Performance harness: desktop startup, throughput against raw TCP, micro-benchmarks, Android startup, frames and memory, baseline comparison and device reports (D-58, `PERFORMANCE.md`). Built so far: `desktop-startup` (WP-0.4e); WP-1.13, WP-2.12 and WP-3.10 add the rest |
| `tools/design-tokens/` | Style Dictionary generator from `design/tokens.json` and `design/icons/` to the Compose token object, the Android resources and icon drawables, the SCSS properties and the Angular icon paths, with its tests; outputs committed, staleness checked by `design-tokens.yml` (D-13, D-34) |
| `tools/package-check/` | Checks of the built desktop packages and of the release policy: package dependencies (D-44 point 5), linked libraries, the Tauri capabilities and the release CSP against `release-policy.json` (WP-0.5c, WP-0.5e). A change to `release-policy.json` or `release_policy.py` gets a security review |
| `tools/github/rulesets/` | The GitHub rulesets for `main` and the integration branch (D-24) |
| `tools/style-gate/`, `tools/branch-guard/`, `tools/agent-lanes.json` | Code rule gate, branch policy hook and agent lanes (D-24) |

## 8. Security model (summary)

Attacker on the same LAN: can see beacons and can try connections and offers. Defenses: Noise XX with trust checks at fixed points, no device details before trust, rejection of non-canonical and low-order keys, final failure on any handshake error, QR pairing or a six-digit code with a commitment for new devices (D-91), refusal of the own key (D-92), limits on unauthenticated connections, strict input validation, path sanitizing, visibility modes with the listener closed when hidden (D-06, D-08). Details: PROTOCOL.md sections 4 and 10.

Attacker on the same computer (D-79): a process that runs as the same user as WDT is outside the threat model, on Linux and Windows. It can read WDT's memory where the system allows it, and it can probably reach the keys in other ways. Arguments and hand-overs from such processes are still untrusted input (D-62 point 5). On Linux the desktop app sets its core dump limit to 1 at start, so a crash leaves no copy of keys or clipboard content in a core file or in a crash report made through a pipe handler (the gap and its limits: D-79). It stays dumpable, because xdg-desktop-portal refuses calls from a non-dumpable process. On Windows nothing is done about crash dumps yet; the research is due before H2.

Diagnostics, CI and release builds (WP-0.5c security review, FU-57):

- `WDT_STARTUP_TRACE` is a diagnostic that release builds honor, like `RUST_LOG` (section 6). Whoever can set it can already run the app as the user, so it is not a privilege boundary. What keeps it safe is its content and its size. It holds mark names, clock readings, the reveal trigger and, for a policy violation, the directive and the blocked resource; never a secret, a user's file path or peer data. The writer stays bounded: at most 256 entries, the rest dropped and counted, and a symbolic link as the trace path is refused (D-57 point 11). A later diagnostic variable follows the same rules.
- CI starts the release app today: the step "Start the release build and verify its startup trace" of `desktop-extended.yml`, on Linux and on Windows. Once the app opens network listeners (discovery and the session listener), every CI step that starts it, that one and any later one such as a performance lab run, binds the listeners to loopback only or runs the app in a network namespace, so a runner never offers a listener on its network.
- Release binaries embed build paths of the runner (WP-0.5c security review), for example the Cargo registry paths in the panic locations of dependencies. WP-8.4 removes them, with rustc `--remap-path-prefix` for the workspace, the Cargo home and the toolchain, or with Cargo's `trim-paths` profile setting if it is stable by then (researcher check), and checks the built binaries for runner paths.

## 9. Product-wide user interface rules

| Topic | Rule | Decision |
|---|---|---|
| Name | "Wireless Data Transmission" wherever the system or a store shows the app's name; "WDT" in identifiers | D-27 |
| Languages | English, Russian, Ukrainian; every user-visible string externalized; device names, file names, error codes, logs and traces never translated | D-33 |
| Theme | Dark only in v2.0; semantic tokens only, never raw colors; desktop windows are created with the dark theme set | D-34, D-80 |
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
| 2026-12-21 | `desktop/crates/wdt-window-chrome` joins the `unsafe` exception for its Windows module only; the guard tests list both crates from WP-3.2 on, which adds the first `unsafe` block (D-59 point 6 "When"); until then the crate keeps `[lints] workspace = true` and the guard lists only `wdt-platform-clock` | D-59, D-65 |
| 2026-12-22 | Added `android/design-resources` (WP-0.6a as `design-fonts`, renamed with the icon drawables in WP-0.6b): bundled fonts and generated icons, shared by both flavors | D-13 |
| 2026-12-22 | Added `android/core/conformance`, a test-only Kotlin JVM module with the API 19 check, built by WP-1.2; `core/transfer` and `wdt-transfer` follow the state machine contract of PROTOCOL.md 7.14 | D-76, D-77 |
| 2026-12-22 | Presence sessions only between devices trusted by pairing; trust checked on every message; transfers, journals and outcome records keyed by peer fingerprint and transfer identifier (WP-1.1 security review) | D-76 points 16 to 22 |
| 2026-12-28 | Named the dependency of `core/crypto` on `core/protocol`, built by WP-1.4b1 (FU-124) | section 2 |
| 2026-12-28 | Added `desktop/crates/wdt-tcp-acknowledgement`, the second crate with `unsafe`, for one call in its Windows module (WP-1.3r, FU-128) | D-90, D-59 |
| 2026-12-28 | `core/crypto` and `wdt-crypto` get the two sides of the code exchange in place of a code from the handshake hash (FU-125) | D-91 |

### Phase 0 exit drift check (2026-12-22)

Step 1 of the Phase 0 exit, by `wdt-architect`, at commit 13b926e. Evidence: `android/settings.gradle.kts`, the `build-logic` plugins and every module build file; `desktop/Cargo.toml`, every member manifest, the `src-tauri` file list and the `desktop/frontend/src/app` tree; `.github/workflows/`; `tools/`; `spikes/` with the spike reports in `docs/research/`; the reviews in `docs/plan/reviews/`. No large source file was read.

Matches: the 19 Android modules of section 2 exist with the flavors of D-03, the version codes of D-04, compileSdk 37.1 (D-52), the JDK roles of D-51, the API 19 check and module boundaries of D-56, and the dependency direction of section 2 (most `core/*` modules have no project dependency yet). Every crate of section 3 exists except `wdt-sleep-prevention` (WP-3.2) and `wdt-quickshare` (Phase 7); `src-tauri` runs a stand-in node instead of `wdt-node` until WP-3.2 (D-57 consequences). The frontend has the bridge, startup, localization, title bar and design system folders of section 3 and a placeholder route. CI has the nine workflows of WP-0.5 and the design token check of WP-0.6; `interop.yml` stays a placeholder until WP-1.10. The event streams have the shape of D-50 in both languages. Linux packages are deb and rpm only and no Windows 10 or AppImage remnant is left (D-66, D-72).

Drift:

| # | Document says | Code does | Action |
|---|---|---|---|
| 1 | D-55: releases shrink with R8; CI reports the method references of each legacy APK and fails when the legacy release APK has more than one dex file (WP-0.5). D-42: R8 removes unused classes from release builds | No `release` build type setting, so R8 is off; CI builds only the debug APKs; no dex report and no single-dex check | Resolved by WP-0.8f (3e32fb4): R8 on for the release builds of both flavors, both unsigned release APKs built in CI, dex report, and the single-dex check of the legacy release APK (1 dex, 8,078 method references; legacy debug still 2 dex); status notes on D-55 and D-42 |
| 2 | D-53 and section 2: every module uses `com.revik.wdt.<module>`, and a hyphen is dropped | `ui-modern` uses `com.revik.wdt.modern`, `ui-legacy` uses `com.revik.wdt.legacy`, `core/interop-tests` uses `com.revik.wdt.interop`, each with the same namespace | Resolved by WP-0.8g (f795cfe): renamed to `com.revik.wdt.uimodern`, `com.revik.wdt.uilegacy` and `com.revik.wdt.interoptests`, package and namespace; application ID `com.revik_o.wdt` unchanged; status note on D-53 |
| 3 | D-11: backend events reach Angular through `DesktopEventStream.subscribe(eventKind)` | `IpcTransport.listen(eventName)` returns an `Observable`, feature bridges (`TransferBridge`, `BackendReadinessBridge`) turn it into signals, and `IpcTransport.stream` carries Channel messages (WP-0.4b) | Doc: status note on D-11, the rule is unchanged |
| 4 | Phase 0 exit: decisions updated by the architect for every spike | No decision recorded the outcome of spike S2 | Doc: status note on D-08 |
| 5 | MASTER_PLAN.md Phase 0 and `spikes/README.md`: spike code is deleted once its decision is recorded | All six spikes remain (497 tracked files); `reliability.yml` builds `spikes/S3/desktop`, the `windows-shell-spike` job of `desktop-extended.yml` builds `spikes/S5/desktop/windows`; D-14, D-59, D-64, D-65, D-67 and D-69 cite spike READMEs as sources | D-75, accepted on 2026-12-22 (owner answer Q-59): each spike is deleted by the WP that replaces its last use |
| 6 | Sections 2, 3 and 7 described as present: `SystemUptimeClock`, `wdt-sleep-prevention`, the two-crate guard list, `tools/vector-generator/`; section 7 lacked `tools/design-tokens/`, `tools/package-check/` and the rulesets; the `build-logic` row lacked nine convention plugins | As listed under "Matches" | Doc updated in this change |
| 7 | D-65 points 1 to 4 and D-57 point 6 as amended: the title bar starts moves itself, without Tauri's drag region | `title-bar.html` keeps `data-tauri-drag-region="deep"`; `wdt-window-chrome` keeps skeleton types such as `ResizeBorderHitTest` | None: tracked by FU-41 (WP-3.1) and FU-42 (WP-3.2) |
| 8 | D-33 and D-48: Rust strings through Fluent in three languages | The startup stall dialog uses English constants | None: the scope split of D-57 point 10 keeps it until WP-3.2 |

Gaps without a conflict, each with a proposed default:

- G1, conformance vectors on API 19. Spike S1 needs a module with the vector suites that the instrumented tests use and the APK never contains, and D-56 forbids `app` test configurations from depending on an unshipped module. Default for WP-1.1 to decide and WP-1.2 to build: a module `core/conformance` with `wdt.kotlin-jvm-module`, so its code gets the API 19 check, consumed only by test and `androidTest` configurations, and a `wdt.module-boundaries` rule that fails when a release runtime classpath contains it. Settled by D-77 (2026-12-22, WP-1.1) as proposed, plus a release APK class check; WP-1.2 builds it with `wdt-devops-engineer`.
- G2, `wdt-simulation` is test-only by this document alone. Default: a guard test in the style of D-59 point 4 fails when a workspace member lists it outside `[dev-dependencies]`; WP-1.11, or WP-1.6 if it uses the crate first.
- G3, the browser fake IPC transport and its fake scenarios (`desktop/frontend/src/app/bridge/`) are part of the production bundle and are selected only outside Tauri. No decision is broken. Default: WP-3.1 puts them behind the build-time constant of D-74 point 3 and extends the D-74 point 5 release check to them.
- G4, PROTOCOL.md items for WP-1.1: the text form of `deviceFingerprint` states its letter case (spike S2: Rust accepted lowercase only, Kotlin did not validate); `callCommand` drops `silenceRinger` and its vectors (FU-28, D-14 revision of 2026-12-15). Settled by D-76 points 3 and 12 (2026-12-22, WP-1.1): 64 lowercase hex characters, uppercase malformed; `silenceRinger` removed from `callCommand` and `callCommandResult`, with an invalid vector for it.
- G5, exact version constraints at the latest version without a row in the VERSION_BASELINE.md "Pins" table: `tauri =2.13.1` and `tauri-build =2.8.1` in `desktop/Cargo.toml`, `style-dictionary 5.8.1` in `tools/design-tokens/package.json`. Default: the Phase 0 dependency refresh records why each is exact, or moves it to a caret range (D-38). Resolved by WP-0.8e (b3227ee): `tauri = "2.13.1"` and `tauri-build = "2.8.1"` are normal requirements and `style-dictionary` is `^5.8.1`; `Cargo.lock` and the generator's `package-lock.json` fix the resolved versions, so no row in "Pins" is needed.

Spikes against the decisions they were meant to confirm:

| Spike | Decisions | Outcome | Recorded in |
|---|---|---|---|
| S1 Noise | D-06, D-42 | Own Kotlin Noise XX on `bcprov-jdk15to18` 1.87 passes the official vectors on the JVM, API 19 and API 37 and interoperates with `snow` 0.10.3; the classes load from the app on API 19 | D-06 hardening (FU-16), D-42 status note of this check |
| S2 Discovery | D-08 | Confirmed unchanged; the API 37 permission failure modes and the Linux socket rules carry into WP-1.5 and WP-2.2 | D-08 status note of this check |
| S3 Throughput | D-07, D-26 | 8 MiB chunks, 2 to 4 streams, 16 MiB acknowledgement batches per stream, blocking `java.net` on API 19 | D-64, status notes on D-07 and D-26 |
| S4 Calls | D-14 | PipeWire telephony on Linux, Windows remote control only, silencing the ringer unsupported on every Android level | D-14 revision of 2026-12-15, CALLS.md |
| S5 OS integration | D-15, D-16 | Linux entry per file manager and the clipboard backends; Windows verbs and Send To | D-67, D-69 |
| S6 Window chrome | D-31, D-46, D-59 | D-31 and D-46 hold on Linux; Windows compile-checked only | D-65, D-59 status note of 2026-12-21 |

Still open from the spikes, by plan: the Windows rows of S2, S5b and S6 by hand at H2 (D-66); KitKat throughput at H1 (risk R1).

Closed (2026-12-22): the `turmoil` and `kotlinx-coroutines-test` evaluation of WP-0.7 (`docs/research/simulation-layer.md`). The L1 simulation stays on the sans-IO design of D-25: `wdt-simulation` and `core/simulation` grow a seeded scheduler and simulated transport, file store, journal and clock ports, which D-25 needs whatever framework is used. `turmoil` is not adopted now: it would test the engine through tokio sockets, its 0.7 API is announced to change, and `turmoil-net` and `turmoil-fs` are at 0.1.0. It may be evaluated again for L2 tests of the tokio socket drivers once those crates are past 0.1 (an early adoption would be an exact pin with the exit "API stable", D-38). Kotlin L1 tests use `kotlinx-coroutines-test` 1.11.0 (already in the baseline): `runTest` with a `StandardTestDispatcher`, the test scheduler's virtual time injected as the clock port, and every dispatcher injected, because code that reaches `Dispatchers.IO` or `Dispatchers.Default` leaves virtual time and loses determinism.
