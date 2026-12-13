# Architecture decisions

Owner: `wdt-architect`. Never delete an entry. To change one, add a new entry that supersedes it and mark the old one `Superseded by D-xx`.

Status values: Accepted, Proposed (waiting for the project owner, see `docs/plan/DECISIONS_NEEDED.md`), Superseded.

---

## D-01 Greenfield v2 in a monorepo

- Status: Accepted (2026-12-13)
- Context: The repository has a v1 (2021, branch `test`) and an unfinished v2 Android prototype on `main` (Kotlin, View UI, unencrypted TCP, no DI framework) plus an empty Win32 C++ project. v2 needs encryption, resumable parallel transfers, a Tauri desktop app and new code rules.
- Decision: Build v2 from scratch on branch `v2.0.0-AI-agents` in one repository: `android/`, `desktop/`, `design/`, `docs/`, `tools/`. Remove the old `Android/` and `Windows/` folders from this branch in WP-0.1. They stay in git history, on `main`, and under tag `WDT-v2.0.0-dev`.
- Reused as knowledge, not code: the module split idea (core, infrastructure, platform), the database entities (device, trusted device, untrusted device, history), the command set (device information, clipboard, remote clipboard, resources), and application ID `com.revik_o.wdt`.
- Consequences: No wire compatibility with v1 or the v2 prototype.

## D-02 Supported platforms

- Status: Accepted (2026-12-13)
- Android: API 19 (4.4) to API 37 (17), phones and tablets.
- Windows: Windows 10 22H2 and Windows 11, x64. ARM64 later.
- Linux: x86_64 distributions that ship WebKitGTK 4.1 (Ubuntu 22.04+, Debian 12+, Fedora 40+, Arch). X11 and Wayland, with GNOME and KDE Plasma as first-class desktops.

## D-03 Two Android flavors from one codebase

- Status: Accepted (2026-12-13), owner may switch to the alternative (see DECISIONS_NEEDED Q-03)
- Context: New AndroidX releases default to minSdk 24, and Jetpack Compose never supported API 19. The owner requires API 19 support and up-to-date dependencies wherever the OS allows.
- Decision: Flavor dimension `platformGeneration`:
  - `legacy`: minSdk 19, View-based UI (`ui-legacy`), AndroidX pinned to the newest versions that still support API 19 (`legacyLibs` catalog), phone layouts only.
  - `modern`: minSdk 24, Compose with Material 3 and adaptive layouts for phone and tablet (`ui-modern`), latest AndroidX (`libs` catalog).
  - Both: same targetSdk and compileSdk (latest stable), same application ID and signing key.
- Everything below rendering is shared: domain, protocol, crypto, transfer, persistence, platform services, and the presentation state holders. The UI modules only render immutable view state and forward user intents.
- Alternative considered: one View-based UI for both flavors, with different AndroidX versions per flavor. More DRY, less modern. Rejected for now because Compose makes the tablet and adaptive designs much simpler and is where Android is going. The legacy UI is a thin port that can be frozen once complete.
- Consequences: Two rendering layers to keep visually identical. The design reviewer checks both against the same references.

## D-04 Application identity and version codes

- Status: Accepted (2026-12-13)
- Application ID `com.revik_o.wdt` for both flavors. Display name "WDT".
- `versionCode = major * 100000 + minor * 1000 + patch * 10 + flavorDigit`, with legacy = 1 and modern = 2. Example: 2.0.0 gives 200001 (legacy) and 200002 (modern). For the same release, the modern APK always has the higher code, so a device that upgrades from Android 6 to 7 can install the modern APK as an update.
- APK names: `wdt-<version>-legacy.apk` (Android 4.4 to 6.0) and `wdt-<version>-modern.apk` (Android 7.0 and later).

## D-05 Native implementation per platform, one specification

- Status: Accepted (2026-12-13)
- Context: A shared Rust core on Android would remove duplicate protocol code. But Android NDK r26 and later support only API 21+, Rust tracks the current LTS NDK and tests against API 21, and the owner asked for Kotlin on Android.
- Decision: Kotlin implementation on Android, Rust implementation on desktop. `docs/protocol/PROTOCOL.md` is the single source of truth. Conformance vectors in `docs/protocol/vectors/` and the interop suite (Kotlin core on the JVM against `wdt-cli`) keep them identical. No NDK code on Android.
- Consequences: Protocol changes are made in the spec first, then in both implementations within the same milestone. The interop suite runs on every push.

## D-06 Secure channel: Noise XX

- Status: Accepted (2026-12-13)
- Context: TLS on API 19 needs a bundled provider, because the platform lacks modern cipher suites and current Conscrypt releases require API 21. Certificates add complexity that a peer-to-peer app does not need.
- Decision: `Noise_XX_25519_ChaChaPoly_SHA256` over TCP for every connection.
  - Rust: the `snow` crate.
  - Kotlin: a small Noise implementation (HandshakeState, SymmetricState, CipherState from the Noise specification) built on BouncyCastle lightweight primitives (X25519, ChaCha20-Poly1305, SHA-256, HMAC). It must pass the official Noise test vectors for this protocol name before any other code uses it. Spike S1 evaluates existing JVM Noise libraries first, and adopts one only if it is maintained and passes the vectors.
  - Identity: one static X25519 key pair per installation. Fingerprint: SHA-256 of the static public key. The UI shows the first 8 bytes as colon-separated hex (`4F:A2:91:0C:7E:13:B8:55`).
  - Short authentication string (SAS): six decimal digits derived from the handshake hash, exact formula in PROTOCOL.md.
- Consequences: The same code path on every Android version. No certificate generation. The SAS gives the pairing screens their six-digit code.

## D-07 Transport and transfer engine

- Status: Accepted (2026-12-13)
- TCP, default port 47001 (configurable). One control connection per session, plus up to four data connections per transfer. Files are split into 8 MiB chunks, each verified with BLAKE3. Small files are sent back to back without round trips. Folders stream while they are still being indexed. Transfers resume from a persisted journal after network loss, sleep or app restart.
- Android writes received files through the storage abstraction (D-22). The desktop writes to the chosen folder through `.wdtpart` files that are published under the final name when verified (PROTOCOL.md 7.2).

## D-08 Discovery

- Status: Accepted (2026-12-13)
- UDP multicast beacons to `239.255.47.1:47001`, plus subnet broadcast as a fallback, plus unicast replies to queries. Peers expire after three missed beacons. Manual connection by IP address or QR code covers networks with client isolation.
- Visibility modes: Everyone (switches back to Trusted only after 10 minutes, shown as a countdown in the UI), Trusted only (beacons carry no device name), Hidden (no beacons, no replies).
- mDNS is not used by WDT itself. It is used only by the Quick Share compatibility module (D-18).
- Android: hold a `MulticastLock` while discovering. Request `ACCESS_LOCAL_NETWORK` when targeting API 37.

## D-09 Pairing and trust

- Status: Accepted (2026-12-13), screen copy needs a design update (Q-10)
- Pair by QR code: the QR code holds address, port, fingerprint and a one-time token. The scanning device connects, the handshake runs, and the fingerprint must match the QR code. The users then confirm the SAS on both devices.
- Pair without a camera: pick the device in Nearby, the handshake runs, and both devices show the same six-digit SAS. Each user confirms the match. The "enter this code" field in the design becomes "type the code shown on the other device" after the handshake has started. That is equivalent to comparing the codes.
- First transfer from an unknown device (Everyone visibility): the receiver shows the SAS and Accept or Decline, plus "Trust this device".
- Trust store: fingerprint, public key, name, platform, paired-at, last-seen, auto-accept flag. Removing a device deletes the entry.
- A typed-PIN flow before any handshake would need a PAKE. It is out of scope for v2.0.

## D-10 Dependency injection

- Status: Accepted (2026-12-13)
- Android: Metro, a compile-time DI framework built as a Kotlin compiler plugin. Constructor injection everywhere. Android components get member injection from the application graph. No Hilt, because it needs AndroidX versions above the legacy pins.
- Rust: an explicit composition root (`ApplicationComposition::builder()...build()`) that wires trait objects at startup. No DI framework.
- Angular: Angular DI with `inject()`.

## D-11 Observer streams

- Status: Accepted (2026-12-13)
- Kotlin: `StateFlow` for state, `SharedFlow` for events, through `EventStream.subscribe<EventType>()`.
- Rust: `tokio` `watch` for state and `broadcast` for events, exposed as `Stream` through `EventStream::subscribe::<EventType>()`.
- Angular: signals for UI state. RxJS `Observable` for backend events through `DesktopEventStream.subscribe(eventKind)`. Tauri `Channel`s for transfer progress.

## D-12 Persistence

- Status: Accepted (2026-12-13)
- Android: framework SQLite behind repositories, framework SharedPreferences for settings. Identical on every API level.
- Desktop: `rusqlite` with bundled SQLite, one database file in the platform data directory, settings included.
- Schema versions with explicit, tested migration steps.

## D-13 Design tokens

- Status: Accepted (2026-12-13)
- `design/tokens.json` (W3C Design Tokens format, full-word names), normalized from the owner's Figma export in `design/figma-export/` (see `docs/design/DESIGN_TOKENS.md`), is the single source. Icons come from `design/icons/`. Style Dictionary generates the Compose token object, Android XML resources for the legacy UI, and SCSS custom properties for Angular. Generators are configured to emit no comments. Generated files are committed, and CI fails if they are stale.

## D-14 Calls from the computer

- Status: Accepted (2026-12-13), see `docs/features/CALLS.md`
- Call events and remote commands travel over the WDT session: ringing, caller name and number, answer, decline, silence ringer, optional SMS reply.
- Call audio on the computer uses Bluetooth Hands-Free Profile, with the computer acting as a headset or car kit:
  - Linux: supported through PipeWire's Bluetooth telephony service, with BlueZ as an alternative.
  - Windows: the Windows phone-line API needs a restricted capability and refuses third-party apps, so Windows gets remote control only. Audio stays on the phone or its headset.
- Android answer and decline use `TelecomManager` (deprecated since API 29 but available, needs `ANSWER_PHONE_CALLS`). There is no public answer API below API 26.

## D-15 Clipboard

- Status: Accepted (2026-12-13), see `docs/features/CLIPBOARD.md`
- Android 9 and earlier: automatic sync while the receiver service runs. Android 10 and later: one tap (in-app button, notification action, Quick Settings tile, and "Send with WDT" in the text selection menu).
- Desktop: automatic monitoring on Windows, on X11, and on Wayland compositors with the data-control protocol (KDE, wlroots-based). GNOME on Wayland: in-app and tray actions, with an optional GNOME Shell extension later.
- Items marked sensitive are never sent.

## D-16 Operating system integration

- Status: Accepted (2026-12-13), see `docs/features/OS_INTEGRATION.md`
- Classic integrations first, because they need no package identity or signing: Android share target and sharing shortcuts; Windows classic context menu entry and the Send To folder; Linux file manager actions for Nautilus, Dolphin, Nemo, Thunar and Caja; desktop entries. Windows 11 modern context menu and Windows Share target come later through a sparse package once code signing exists.

## D-17 Distribution and signing

- Status: Proposed (Q-04)
- GitHub Releases for both APKs, Windows NSIS and MSI installers, and Linux AppImage, deb and rpm. F-Droid metadata for both APKs. No Google Play in v2.0, because the planned permissions (all files access, call state, SMS) need Play policy exceptions.
- Windows code signing through the SignPath Foundation program for open source projects. The owner applies. Android release key held by the owner.

## D-18 Quick Share compatibility

- Status: Accepted (2026-12-13), experimental, Phase 7
- Desktop: receive from Android phones without WDT, implemented clean-room from NearDrop's protocol documentation (Unlicense) and the protobuf definitions in Google's `nearby` repository (Apache-2.0). Never copy code from GPL implementations such as rquickshare.
- Android "Quick Share" chip: hands the selected items to the system Quick Share through its documented intents. Hide the chip when the device has no Quick Share (for example on KitKat).

## D-19 Internet relay

- Status: Proposed (Q-07)
- Opt-in, self-hostable relay (`wdt-relay` Rust binary and container image). Both peers connect outward. The relay pairs them by a rendezvous token derived from a secret created at pairing time and forwards bytes. Noise still runs end to end, so the relay never sees keys, file names or content.

## D-20 License

- Status: Proposed (Q-01)
- Apache-2.0, with `LICENSE` and `NOTICE` at the root. No per-file license headers, because of the no-comments rule.

## D-21 Desktop window chrome

- Status: Proposed (Q-09)
- Windows: custom title bar as in the references. Linux: native window decorations with the same in-app layout, so the app behaves correctly under GNOME and KDE.

## D-22 Android storage access

- Status: Accepted (2026-12-13)
- Legacy (API 19-28): `READ_EXTERNAL_STORAGE` and `WRITE_EXTERNAL_STORAGE`, files saved to `Download/WDT`. On KitKat, removable SD cards are read-only for apps except their own folders.
- API 29: MediaStore Downloads for saving, plus the Storage Access Framework for picked folders.
- API 30+: the built-in file manager asks for "All files access" (`MANAGE_EXTERNAL_STORAGE`) with an explanation. If the user declines, it falls back to the system picker and MediaStore. Media-only flows use the photo picker where available.

## D-23 Android background receiving

- Status: Accepted (2026-12-13)
- A foreground service of type `connectedDevice` runs while the app is visible to others or while "receive in background" is on. It shows a persistent notification with the visibility state and transfer progress. Transfers started by the user run inside the same service. `dataSync` is avoided, because Android 15 limits it to six hours per day.

## D-24 Branch policy: one integration branch, owner-only promotion to main

- Status: Accepted (2026-12-13), requested by the owner
- Context: The owner wants all agent work on `v2.0.0-AI-agents` and nowhere else, and only verified, code-reviewed code on `main`. The repository's default branch is `main`; there is no `master`.
- Decision:
  - Agents work only on `v2.0.0-AI-agents`, in the main checkout. No other local or remote branches, no git worktrees, no stashes, no tags, no merges, no rebases, no force pushes.
  - Engineers change files only inside their lane (`tools/agent-lanes.json`) and never commit. The orchestrator commits each reviewed work package as one commit with an explicit path list, plus the review record in `docs/plan/reviews/`, and pushes it. CI runs on every push.
  - `main` receives code only through a promotion pull request from `v2.0.0-AI-agents`, opened with `/wdt-promote` after the owner passes a checkpoint. Only the owner merges it, with a merge commit. Between a checkpoint build and its promotion, agents commit only fixes for checkpoint findings and documentation (promotion freeze), so `main` receives exactly what the owner tested.
  - Enforcement in layers: Claude Code permission rules, the `tools/branch-guard` PreToolUse hook (branch, lanes, committing agents, protected paths), and GitHub rulesets on `main` and `v2.0.0-AI-agents`, which are the real lock.
- Alternatives considered: one branch and pull request per work package (more parallelism, but branches other than the integration branch); local-only scratch branches that are never pushed (keeps the remote clean, but still creates branches). Both rejected because the owner asked for one branch only.
- Consequences: At most two engineering lanes in parallel (Android and desktop), with exclusive lanes for cross-cutting work. Review happens on uncommitted changes, so reviewers look at `git diff HEAD -- <scope>`. Agents may pause while the owner tests a checkpoint.

## D-25 Transfer reliability by design

- Status: Accepted (2026-12-13), requested by the owner
- Context: Transfers must be as stable as possible and handle every expected failure: network loss, crashes, sleep, full or removed storage, file system limits, changing sources, hostile input.
- Decision:
  - The transfer engine in both languages is a deterministic state machine without I/O. Drivers execute its outputs. All time comes from a monotonic clock port.
  - Durability order: data flush, then journal commit, then acknowledgement. Files are published under their final name only after chunk and entry digests match, onto an exclusively reserved name, never replacing an existing file.
  - The sender owns reconnection with bounded, jittered backoff; the receiver keeps partial data for a retention period; every message involved in recovery is idempotent.
  - Every error code has one recovery class: transient, needs the user, per entry, or permanent.
  - Both implementations emit the same JSON-lines trace.
  - Proof comes from the lab in `docs/testing/TRANSFER_RELIABILITY.md`: deterministic simulation, fault injection in network namespaces with all four Kotlin and Rust pairings, platform suites, real devices and a soak. Invariants I1 to I6 and the service levels there are exit criteria for phases and promotions.
- Alternatives considered: testing reliability only at the end (WP-8.2 in the first plan). Rejected: recovery logic shapes the engine and the protocol, so it must be designed and tested from Phase 0.
- Consequences: New protocol messages (`entryEndBatch`, `entryCompletionBatch`, `entryRestart`, `entryUnavailable`), receiver-side name mapping, more vectors, and work packages WP-0.7, WP-1.11, WP-1.12, WP-2.11, WP-3.9 and a new WP-8.2.

## D-26 Kotlin and Rust networking compatibility

- Status: Accepted (2026-12-13)
- Context: Android uses Kotlin and the desktop uses Rust (D-05). The owner asked how their sockets work together.
- Decision:
  - The implementations share no code and no runtime. They share the byte-level contract in PROTOCOL.md and the rules in `CROSS_LANGUAGE_NETWORKING.md`: big-endian unsigned integers, length-prefixed frames, UTF-8 JSON with fixed rules for names, optionals, defaults and unknown fields, 64-bit offsets.
  - Kotlin uses blocking `java.net` sockets on `Dispatchers.IO` with one reader and one writer coroutine per connection and bounded channels. This works the same on API 19 and API 37. Rust uses tokio with `socket2` for socket options and the same reader and writer split.
  - Both map platform errors to the same `TransportFailure` names and use the same timeouts from PROTOCOL.md section 8.
  - Compatibility is proven bottom-up: codec vectors, fixed-key handshake vectors, loopback interop in all four pairings on Linux and Windows, the fault lab, emulators, real devices.
- Alternatives considered: a shared Rust core through JNI (rejected in D-05), `java.nio` channels on Android (more complex, no benefit at four streams per transfer; WP-0.S3 may revisit it with numbers).
- Consequences: Every protocol or codec change ships with vectors and both implementations in the same milestone. `android/core/jvm-peer` exists as the Kotlin twin of `wdt-cli`.
