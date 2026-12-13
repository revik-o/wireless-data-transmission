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
 Optional: wdt-relay (self-hosted, opt-in) forwards encrypted bytes between two peers over the internet.
 Optional: Quick Share compatibility (desktop receives from phones without WDT).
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
| `build-logic` | Gradle | Convention plugins: Kotlin JVM module, Android library, flavors, Metro, lint, detekt, ktlint |
| `core/eventstream` | Kotlin JVM | `EventStream` and state stream helpers (D-11) |
| `core/protocol` | Kotlin JVM | Wire types, JSON control codec, binary record codec, limits, error codes |
| `core/crypto` | Kotlin JVM | Noise XX, SAS derivation, fingerprints, identity key generation (BouncyCastle) |
| `core/session` | Kotlin JVM | Connection lifecycle, handshake, trust decisions, record routing |
| `core/discovery` | Kotlin JVM | Beacon codec, peer list state machine, over an abstract datagram channel |
| `core/transfer` | Kotlin JVM | Transfer state machine without I/O (D-25): sender scheduler, receiver writer decisions, chunking, BLAKE3, entry digests, journal interface, resume, reliability rules of PROTOCOL.md section 7 |
| `core/simulation` | Kotlin JVM, test fixtures | Seeded scheduler, simulated transport and crash-consistent file store for the L1 reliability suites |
| `core/jvm-peer` | Kotlin JVM application | Command-line peer on the pure Kotlin core with the same commands, `--json` output and `--trace` option as `wdt-cli`; used by the interop suite and the reliability lab |
| `core/clipboard` | Kotlin JVM | Clipboard item model, classification (link, text, code, image), sensitivity rules |
| `core/telephony` | Kotlin JVM | Call event model, command handling, capability negotiation |
| `core/interop-tests` | Kotlin JVM | Interop suite against `wdt-cli` (test-only module) |
| `data/persistence` | Android library, minSdk 19 | Framework SQLite repositories, SharedPreferences settings, migrations |
| `platform` | Android library, minSdk 19 | Sockets, multicast lock, network monitor, local network permission, storage (MediaStore, SAF, files), notifications, receiver foreground service, share target, sharing shortcuts, process-text, clipboard access per API level, telephony observer and actions, QR decoding (ZXing core) and camera frame sources (Camera API 1 for legacy, CameraX for modern) |
| `presentation` | Kotlin, no Android UI | One state holder per screen: Nearby, SendSheet, FileBrowser, ShareTo, Sending, IncomingRequest, Clipboard, Pairing, Devices, Settings, Transfers, Calls |
| `ui-modern` | Android library, minSdk 24 | Compose screens, phone and tablet adaptive layouts, Material 3 theme from tokens |
| `ui-legacy` | Android library, minSdk 19 | View-based screens for phones, themes and styles from tokens |
| `app` | Android application | Flavors `legacy` and `modern`, Metro application graph, manifest merging per flavor |

Dependency direction: `ui-*` → `presentation` → `core/*` ← `platform`, `data/persistence`. `app` wires everything. `core/*` never depends on Android.

## 3. Desktop modules (`desktop/`)

| Crate or folder | Responsibility |
|---|---|
| `crates/wdt-eventstream` | `EventStream` helpers on `tokio` `watch` and `broadcast` (D-11) |
| `crates/wdt-protocol` | Wire types, codecs, limits, error codes (serde camelCase) |
| `crates/wdt-crypto` | Noise XX through `snow`, SAS, fingerprints, identity keys |
| `crates/wdt-session` | Connection lifecycle, handshake, trust decisions, record routing |
| `crates/wdt-discovery` | Beacons, peer list, multicast and broadcast sockets |
| `crates/wdt-transfer` | Transfer state machine without I/O (D-25) plus its drivers: folder walker, scheduler, chunking, BLAKE3, entry digests, receiver writer, journal, resume, reliability rules of PROTOCOL.md section 7 |
| `crates/wdt-simulation` | Test-only: seeded scheduler, simulated network and crash-consistent file store for the L1 reliability suites |
| `crates/wdt-storage` | SQLite trust store, journal, history, clipboard history, settings, key storage (OS keychain, file fallback) |
| `crates/wdt-clipboard` | Clipboard read, write and monitoring per platform, sensitivity detection |
| `crates/wdt-telephony` | Call event handling; Linux HFP control through PipeWire telephony on D-Bus |
| `crates/wdt-shell-integration` | Install and remove Windows and Linux file manager entries, Send To, desktop entries, autostart helpers |
| `crates/wdt-node` | Composition of the services above into one running node, exposed as async API plus event streams |
| `crates/wdt-cli` | Reference peer for tests and debugging: discover, pair, send, receive, clipboard, simulate calls, generate vectors, `--trace`, and in test builds `trust import` and `--fault-plan` |
| `crates/wdt-quickshare` | Phase 7: Quick Share receive compatibility |
| `crates/wdt-relay` | Phase 7: relay server and client |
| `src-tauri` | Tauri app: commands, channels, events, tray, windows, single instance, deep links and CLI arguments, notifications |
| `frontend` | Angular app: design system, shell layout, feature screens, bridge services |

## 4. Main flows

### Send (any device to any device)

1. The user selects items (file picker, built-in file manager, share sheet, drag and drop, context menu, Send To).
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
- Desktop: one tokio runtime owned by `wdt-node`. Tauri commands call into the node. Events go out through the event bridge. The UI thread never blocks.

## 6. Errors and logging

- Domain errors are sealed types (Kotlin) or enums (Rust) with stable codes that match PROTOCOL.md where they cross the wire. Each code has one recovery class (`docs/testing/TRANSFER_RELIABILITY.md` section 4).
- Both implementations write the same JSON-lines transfer trace (TRANSFER_RELIABILITY.md section 6). How the Kotlin and Rust sockets are kept byte-compatible: `CROSS_LANGUAGE_NETWORKING.md`.
- Logs never contain keys, clipboard text, or full file paths of received files at info level. Android uses `Log` behind a small logger interface. Rust uses `tracing`.

## 7. Test infrastructure outside the products

| Path | Responsibility |
|---|---|
| `tools/transfer-lab/` | Fault-injection runner (network namespaces, Toxiproxy, netem, process and storage faults), scenarios, invariant checker, trace diff, real-device campaign script |
| `tools/vector-generator/` | Independent generator of the conformance vectors in `docs/protocol/vectors/` |
| `tools/style-gate/`, `tools/branch-guard/`, `tools/agent-lanes.json` | Code rule gate, branch policy hook and agent lanes (D-24) |

## 8. Security model (summary)

Attacker on the same LAN: can see beacons and can try connections and offers. Defenses: Noise XX with trust checks, SAS confirmation for new devices, rate limits, strict input validation, path sanitizing, visibility modes. Details: PROTOCOL.md section 9.
