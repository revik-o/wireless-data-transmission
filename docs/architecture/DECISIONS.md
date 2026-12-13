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

- Status: Accepted (2026-12-13), confirmed by the owner on 2026-12-13 (Q-03: Compose plus Views)
- Context: New AndroidX releases default to minSdk 24, and Jetpack Compose never supported API 19. The owner requires API 19 support and up-to-date dependencies wherever the OS allows.
- Decision: Flavor dimension `platformGeneration`:
  - `legacy`: minSdk 19, View-based UI (`ui-legacy`), AndroidX pinned to the newest versions that still support API 19 (`legacyLibs` catalog), phone layouts only.
  - `modern`: minSdk 24, Compose with Material 3 and adaptive layouts for phone and tablet (`ui-modern`), latest AndroidX (`libs` catalog).
  - Both: same targetSdk and compileSdk (latest stable), same application ID and signing key.
- Everything below rendering is shared: domain, protocol, crypto, transfer, persistence, platform services, and the presentation state holders. The UI modules only render immutable view state and forward user intents.
- Alternative considered: one View-based UI for both flavors, with different AndroidX versions per flavor. More DRY, less modern. Rejected for now because Compose makes the tablet and adaptive designs much simpler and is where Android is going. The legacy UI is a thin port that can be frozen once complete.
- Consequences: Two rendering layers to keep visually identical. The design reviewer checks both against the same references.

## D-04 Application identity and version codes

- Status: Accepted (2026-12-13). The display name is superseded by D-27; application ID, version codes and APK names stay in force.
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

- Status: Superseded by D-28 (2026-12-13)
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

- Status: Accepted (2026-12-13). D-34 limits the generated themes to dark for v2.0 and allows documented contrast corrections of Figma values.
- `design/tokens.json` (W3C Design Tokens format, full-word names), normalized from the owner's Figma export in `design/figma-export/` (see `docs/design/DESIGN_TOKENS.md`), is the single source. Icons come from `design/icons/`. Style Dictionary generates the Compose token object, Android XML resources for the legacy UI, and SCSS custom properties for Angular. Generators are configured to emit no comments. Generated files are committed, and CI fails if they are stale.

## D-14 Calls from the computer

- Status: Accepted (2026-12-13), see `docs/features/CALLS.md`. The owner confirmed remote control only on Windows (Q-08) and the SMS reply behind a setting that is off by default (Q-14). Google Play constraints on the SMS and call log permissions: D-29.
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

- Status: Superseded by D-29 (2026-12-13)
- GitHub Releases for both APKs, Windows NSIS and MSI installers, and Linux AppImage, deb and rpm. F-Droid metadata for both APKs. No Google Play in v2.0, because the planned permissions (all files access, call state, SMS) need Play policy exceptions.
- Windows code signing through the SignPath Foundation program for open source projects. The owner applies. Android release key held by the owner.

## D-18 Quick Share compatibility

- Status: Accepted (2026-12-13), experimental, Phase 7. The owner confirmed the Android chip (Q-15).
- Desktop: receive from Android phones without WDT, implemented clean-room from NearDrop's protocol documentation (Unlicense) and the protobuf definitions in Google's `nearby` repository (Apache-2.0). Never copy code from GPL implementations such as rquickshare.
- Android "Quick Share" chip: hands the selected items to the system Quick Share through its documented intents. Hide the chip when the device has no Quick Share (for example on KitKat).

## D-19 Internet relay

- Status: Superseded by D-30 (2026-12-13). Kept as the starting point if a later version adds a relay.
- Opt-in, self-hostable relay (`wdt-relay` Rust binary and container image). Both peers connect outward. The relay pairs them by a rendezvous token derived from a secret created at pairing time and forwards bytes. Noise still runs end to end, so the relay never sees keys, file names or content.

## D-20 License

- Status: Accepted (2026-12-13), owner answer Q-01
- Apache-2.0, with `LICENSE` and `NOTICE` at the root. No per-file license headers, because of the no-comments rule.

## D-21 Desktop window chrome

- Status: Superseded by D-31 (2026-12-13)
- Windows: custom title bar as in the references. Linux: native window decorations with the same in-app layout, so the app behaves correctly under GNOME and KDE.

## D-22 Android storage access

- Status: Superseded by D-32 (2026-12-13)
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

- Status: Accepted (2026-12-13), requested by the owner. The retention period of partial data is under review in D-35.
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

## D-27 Product display name

- Status: Accepted (2026-12-13), owner answer Q-02. Supersedes the display name in D-04.
- Context: D-04 set the display name "WDT". The owner kept the application ID `com.revik_o.wdt` and asked for the full name.
- Decision:
  - Display name: "Wireless Data Transmission". It is used wherever the operating system or a store shows the app's name: Android application and launcher label, the share sheet target, the desktop window title (taskbar, Alt+Tab), the Windows Start menu entry, installers and the installed apps list, the Linux desktop entry `Name`, store listings, and the About screen.
  - The name is a brand and is not translated (D-33).
  - "WDT" stays the short name in identifiers: application ID, module and crate names, `.wdtpart`, protocol magic values, APK names (D-04), and `Keywords=WDT;` in the Linux desktop entry so a search for "WDT" finds the app.
  - Running UI text ("Open WDT on the other device", "Send with WDT") and the logo lockup in the desktop title bar: proposed default, waiting for the owner, is the full name in the title bar lockup and "WDT" in running text, where the full name makes sentences and menu entries too long.
- Android: the same `android:label` in both flavors on API 19 and API 37. Many launchers show about 12 characters under an icon, so they shorten the label on every API level.
- Alternatives considered: "WDT" (D-04), declined by the owner. "WDT — Wireless Data Transmission" as the label: too long for every system surface; used only as the README heading.
- Consequences: The desktop title bar lockup and store listings change. Nothing on the wire changes.

## D-28 Pairing flow and screen copy

- Status: Accepted (2026-12-13), owner answer Q-10. Supersedes D-09.
- Context: The pairing design shows a six-digit code before any connection ("OR ENTER THIS CODE"). A code typed before a connection is safe only with a password-authenticated key exchange (PAKE), which is out of scope. D-09 also asked users to compare the code after QR pairing, which contradicts PROTOCOL.md 4.5 (the QR code already authenticates both directions).
- Decision:
  - No code is shown before a connection. The "Show code" screen shows the QR code, its expiry, and how to pair without a camera.
  - Pair by QR code: the scanning device connects, checks the fingerprint from the QR code and sends the one-time token (PROTOCOL.md 4.5). Both directions are authenticated, so there is no code comparison. Both devices show "Paired with <device>".
  - Pair without a camera: the user picks the device in Nearby, or adds it by address. After the Noise handshake both devices show the same six-digit code (SAS, PROTOCOL.md 4.4). Each user confirms "Codes match" or "Codes don't match". The devices trust each other only when both users confirm. "Codes don't match" on either side ends the attempt with `sasMismatch` and shows a warning on both devices.
  - First transfer from an unknown device (visibility Everyone): the receiver shows the code with Accept, Decline and "Trust this device"; the sender shows the same code while it waits.
  - Trust store, unchanged from D-09: fingerprint, public key, name, platform, paired-at, last-seen, auto-accept flag. Removing a device deletes its entry.
  - Screen copy, "How pairing works" text and the export format of D-37: `docs/features/PAIRING.md`.
- Android: identical flows on API 19 and API 37. QR scanning uses Camera API 1 in the legacy flavor and CameraX in the modern flavor (WP-2.9). On API 37 the local network permission must be granted before either flow can connect (D-08).
- Alternatives considered: typing the other device's code after the handshake (the wording of D-09): the same security as comparing, but slower, and the owner chose comparison. A PAKE (for example CPace) before any connection: extra cryptography and vectors in both languages; out of scope for v2.0.
- Consequences: Design gap G15 is now specified copy. No protocol change: PROTOCOL.md 4.3 to 4.5 already describe these flows. Open point for WP-1.1: a timeout for an unanswered code confirmation, proposed 120 seconds like the pairing token.

## D-29 Distribution channels

- Status: Accepted (2026-12-13), owner answer Q-04. Supersedes D-17. Items marked (verify) wait for a `wdt-researcher` task.
- Context: D-17 excluded Google Play because the planned permissions needed Play policy exceptions. The owner wants WDT to be available everywhere: GitHub Releases, F-Droid, Google Play and other stores.
- Decision:
  - Android: GitHub Releases (both APKs), F-Droid (both flavors), Google Play (both flavors in one listing, chosen by minSdk and the version code order of D-04). Other Android stores receive the same artifacts when the owner registers there.
  - Windows: GitHub Releases (NSIS and MSI) and a winget manifest that points to the release. Microsoft Store later.
  - Linux: GitHub Releases (AppImage, deb, rpm). Flatpak and Snap stay out of v2.0 because their sandboxes block file manager integration and the Bluetooth telephony service (`docs/features/OS_INTEGRATION.md`); the owner is asked to confirm.
  - One build per artifact type serves every channel. No proprietary SDKs in any build (no Google Play services, Firebase or store SDKs), which F-Droid requires anyway. No feature differences between channels unless a store policy forces one.
  - Store policies are design constraints from the start:
    1. All files access is never requested (D-32), so Play's All files access policy does not apply.
    2. `SEND_SMS` (SMS reply) and `READ_CALL_LOG` (caller number on API 28 and later) belong to permission groups that Play allows only for default handlers and listed exceptions (verify whether syncing calls and messages to a computer qualifies, and what the declaration needs). Both stay optional, requested only when the user turns the feature on, after an explanation. If Play refuses them, a flavor dimension `distributionChannel` is added at that point, and the Play build omits these permissions and the features that need them. It is not added before a refusal.
    3. Every runtime permission (`READ_PHONE_STATE`, `READ_CONTACTS`, `ANSWER_PHONE_CALLS`, `ACCESS_LOCAL_NETWORK`, `CAMERA`, `POST_NOTIFICATIONS`) is requested in context after an in-app explanation (Play prominent disclosure). The Data safety form states that no data leaves the user's devices.
    4. The `connectedDevice` foreground service type is declared in the Play Console with a description of its use (verify what Play requires for targetSdk 34 and later).
    5. `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` is not used. If tests show drops, the app explains and opens the system battery settings (verify the Play rule).
    6. No `QUERY_ALL_PACKAGES`. Quick Share detection uses `<queries>` (D-18).
    7. Play requires app bundles (verify that two bundles with different minSdk can ship in one release and that Play still installs on API 19 to 23). If Play cannot serve API 19 to 23, the Play listing carries only the modern flavor, and the legacy APK stays on GitHub Releases and F-Droid.
    8. A privacy policy page is required (WP-8.5).
  - F-Droid: the build runs from source with dependencies from public Maven repositories. Generated design tokens and strings are committed (D-13), so F-Droid needs no Node.js toolchain.
  - Signing: the owner holds the Android release key. To let users switch channels without reinstalling, the owner uses the same key for Play App Signing, and F-Droid publishes the owner-signed reproducible build (verify both). Where that is impossible, the user guide says that switching channels needs a reinstall, and a reinstall creates a new identity, so trusted devices must pair again (keys are excluded from backup).
  - Windows code signing through the SignPath Foundation program; the owner applies (unchanged from D-17).
- Android: the same APKs on API 19 and API 37. Store clients may no longer run on API 19 (verify for the F-Droid and Play clients), so GitHub Releases is the guaranteed channel for KitKat. Targeting API 37 meets Play's target API rule.
- Alternatives considered: GitHub Releases and F-Droid only (D-17): simplest, declined by the owner. A separate Play flavor from the start: twice the variants for a refusal that may never come.
- Consequences: WP-8.4 adds the Play listing, app bundles, Data safety form, permission declarations and the winget manifest; WP-8.5 adds the privacy policy. `docs/features/CALLS.md` and `ANDROID_PLATFORM_MATRIX.md` list the Play constraints. Research task for every (verify) item.

## D-30 No internet relay in v2.0

- Status: Accepted (2026-12-13), owner answer Q-07 ("No"). Supersedes D-19.
- Decision: v2.0 has no relay. Devices connect only over the local network, including manual addresses on it. There is no `wdt-relay` crate, no relay setting and no rendezvous secret in the trust store. The only network call outside the local network that remains allowed is the opt-in link preview (D-15).
- Android: nothing to build on API 19 or API 37.
- Alternatives considered: an opt-in, self-hosted relay (D-19), left for a later version.
- Consequences: WP-7.3 is removed. The relay row in desktop Settings and design gap G14 for the relay are dropped. Diagnostics for networks that isolate devices suggest a hotspot or another network. PROTOCOL.md section 12 no longer plans the relay for v2.0. The CLAUDE.md exception for "the opt-in relay" is void.

## D-31 Desktop window chrome: custom title bar with native window behavior

- Status: Accepted (2026-12-13), owner answer Q-09. Supersedes D-21. The implementation path is confirmed by a spike before WP-3.1 (proposed WP-0.S6).
- Context: The owner wants the custom title bar on Windows and on Linux, with the native window features of each system: resizing, tiling, and on Windows 11 the snap layouts flyout when the pointer rests on the maximize button. A window without system decorations loses these unless the app hands them back to the system.
- Decision:
  - One custom title bar, as in `app-refs/desktop-windows/01-nearby.png`, on Windows and Linux. System decorations are off.
  - Required native behavior:

    | Behavior | Windows 10 | Windows 11 | Linux (GNOME and KDE, X11 and Wayland) |
    |---|---|---|---|
    | Move by dragging the title bar through the system, so snapping and tiling work (drag to the top maximizes, drag to a side tiles) | yes | yes | yes (compositor move request) |
    | Resize from every edge and corner with system cursors | yes | yes | yes (compositor resize request) |
    | Double-click on the title bar toggles maximize | yes | yes | yes, following the desktop setting where it can be read (verify) |
    | Right-click on the title bar, and Alt+Space on Windows, opens the system window menu | yes | yes | where the platform offers it (verify) |
    | Snap layouts flyout when hovering the maximize button, Win+Z | no such feature | yes | no such feature |
    | Keyboard tiling (Win+Arrow, Super+Arrow) | yes | yes | yes |
    | System shadow; rounded corners on Windows 11 | yes | yes | compositor decides |
    | Maximize and restore icon follows the real window state, including changes made by the system | yes | yes | yes |
    | Window buttons reachable by keyboard and screen readers, with translated names (D-33) | yes | yes | yes |

  - Windows 11 shows the snap layouts flyout only when the system's hit test reports the maximize button (`HTMAXBUTTON` for `WM_NCHITTEST`). The native part answers the hit test for the rectangle where the Angular title bar draws its maximize button.
  - Linux: the side and order of the window buttons follow the desktop's button layout when it can be read (for example GNOME's `button-layout` through the XDG settings portal, verify). Otherwise minimize, maximize and close sit on the right.
  - Ownership: a Rust crate `wdt-window-chrome` holds the native part per system (hit testing on Windows; move, resize and window menu requests on Linux; reading the desktop button layout). The Angular title bar reports its button rectangles and calls commands. The hit test is a pure function of the pointer position, the button rectangles and the window state, unit tested without a window. Tauri's own window APIs (drag regions, start dragging, start resize dragging) come first; native code fills only the gaps. A third-party plugin is used only with a permissive license and after the spike.
- Android: not affected (API 19 and API 37 unchanged).
- Alternatives considered: native decorations on Linux and the custom bar only on Windows (D-21, the proposed default): least work and most native on GNOME and KDE, declined by the owner. System decorations with the custom bar below them: two title rows, rejected.
- Consequences: New spike before WP-3.1 that proves every row of the table on Windows 10, Windows 11, GNOME on Wayland, KDE on Wayland and one X11 desktop. WP-3.1 and WP-3.2 grow. Design gap G9 "Linux window chrome" is answered: the Windows design, with the button side taken from the desktop. Linux screenshots compare against the same reference.

## D-32 Android file selection and storage access

- Status: Accepted (2026-12-13), owner answer Q-12. Supersedes D-22.
- Context: D-22 had the built-in file manager ask for All files access (`MANAGE_EXTERNAL_STORAGE`) on API 30 and later, which Google Play restricts (D-29). The owner decided that the built-in file manager exists only below Android 11, and that Android 11 and later use the system file manager and pickers. The owner asked that user-facing documentation not mention this difference.
- Decision:
  - API 19 to 29 (Android 4.4 to 10): the built-in file manager is available. `READ_EXTERNAL_STORAGE` and `WRITE_EXTERNAL_STORAGE` with `android:maxSdkVersion="29"`, install-time on API 19 to 22 and runtime on API 23 to 29. On API 29 the manifest sets `requestLegacyExternalStorage="true"` so the file manager keeps path access (verify that API 29 devices honor it when targetSdk is 37). Saving: `Download/WDT` by path on API 19 to 28, MediaStore Downloads on API 29.
  - API 30 and later (Android 11 and newer): no built-in file manager, no `MANAGE_EXTERNAL_STORAGE`, and no storage or media permissions at all. Picking: the system document picker (`ACTION_OPEN_DOCUMENT` with multiple selection), the folder picker (`ACTION_OPEN_DOCUMENT_TREE`), the system photo picker for photos and videos, and the share sheet from any file manager. Saving: MediaStore Downloads into `Download/WDT`, or a folder the user picked through the Storage Access Framework, with a persisted grant.
  - One platform component, `FileSelectionCapabilities`, answers whether the built-in file manager is available. The presentation layer hides every entry to it when it is not, and opens the system pickers instead.
  - On KitKat, removable SD cards stay read-only for apps outside their own folders (unchanged from D-22).
  - User-facing documentation (README, user guide, store listings, release notes, in-app help) does not describe this difference. It is recorded only here, in `docs/features/ANDROID_FILE_SELECTION.md` and in the engineering documents that must implement it.
- Android: API 19 uses the built-in file manager with install-time permissions. API 37 uses only the system pickers and requests no storage permission; a manifest test asserts that no storage permission applies above API 29.
- Alternatives considered: All files access with a fallback (D-22): most capable, but restricted on Play and alarming to users; declined by the owner. A built-in browser over Storage Access Framework trees on API 30 and later: duplicates the system file manager and still cannot open the storage root or `Download`; rejected.
- Consequences: The Compose file manager is needed only for the modern flavor on API 24 to 29. The modern Files tab and the tablet Files screen appear only there; navigation on API 30 and later has no Files destination (proposed default, waiting for the owner). Design gap G6 loses the All files access explanation. WP-2.3 and WP-2.8 change scope.

## D-33 Languages and localization

- Status: Accepted (2026-12-13), owner answer Q-11. Library and API details marked (verify) wait for a `wdt-researcher` task.
- Context: The owner wants English, Russian and Ukrainian in v2.0. The proposed default was English only.
- Decision:
  - Languages: English (source and fallback), Russian (`ru`), Ukrainian (`uk`).
  - Every user-visible string is externalized from the first UI work package. Hard-coded UI text fails lint. Each UI work package ships its strings in all three languages. A parity test per platform fails when a key is missing in a language or when placeholders differ.
  - Plurals follow the CLDR rules (Russian and Ukrainian use one, few, many and other). Sentences and plurals are never built by concatenation.
  - Android: a new Android library module `android/localization` (minSdk 19) holds the string and plural resources (`values`, `values-ru`, `values-uk`) once for both UI flavors and for notifications. The presentation layer exposes typed `UserText` values, never strings, and `UserTextResolver` in `localization` turns them into text. The app follows the system language. From API 33 the system's per-app language setting works through a generated `locales_config` (verify the build support). No in-app language picker on Android in v2.0.
  - Desktop: Angular's built-in internationalization (`@angular/localize`) with translations loaded at startup, so one build serves all languages (verify runtime loading with ICU messages in the current Angular major). Changing the language reloads the WebView; the Rust engine keeps running (TRANSFER_RELIABILITY.md F-P8). Strings that Rust shows (tray menu, notifications, file manager entries) use Project Fluent (verify crate versions and licenses). Settings offers Language: System, English, Русский, Українська, each written in its own language.
  - Linux desktop entries and file manager actions carry `Name[ru]` and `Name[uk]`. Windows context menu entries are written in the active language at install and on a language change. Installers offer the three languages (verify NSIS and WiX support in the Tauri bundler).
  - Never translated: device names, file names, the product name (D-27), protocol error codes, logs, traces and diagnostics bundles (English, so they stay readable for maintainers).
  - Dates, times, numbers and sizes use the platform's locale formatters, with translated units. Shared Kotlin code avoids `java.time` (desugaring rule in ANDROID_PLATFORM_MATRIX.md).
  - Fonts: the bundled Inter and JetBrains Mono files must contain Cyrillic, including the Ukrainian letters ґ, є, і and ї (verify the files chosen in WP-0.6). Roboto, the KitKat fallback, covers Cyrillic.
  - Layouts tolerate text 40% longer than English. Screenshot tests render a smoke set of screens in Russian and Ukrainian, and the design reviewer checks for truncation.
  - Agents write the Russian and Ukrainian strings; the owner reviews them at the checkpoints (proposed default, waiting for the owner).
- Android: `values-ru` and `values-uk` resources work on every level from API 19 to API 37. Per-app language in system settings exists from API 33; on API 19 to 32 the app follows the system language.
- Alternatives considered: one string catalog for Android and desktop with a generator: more DRY, but it needs a generator for three formats and plural conversion, while much of the copy differs per platform; revisit if the translations drift. A runtime translation library on the desktop: live switching without reload, but a third-party dependency where the first-party mechanism is enough. English only (proposed default): declined by the owner.
- Consequences: New module `android/localization` (ARCHITECTURE.md). WP-8.3 becomes a translation and accessibility review instead of the first translation pass. A glossary of key terms keeps the translations consistent across platforms.

## D-34 Dark theme only in v2.0

- Status: Accepted (2026-12-13), owner answer Q-20. Amends D-13 for v2.0.
- Context: The tokens define dark and light themes, but only dark screens are designed (gap G1), and several light pairs fail text contrast. The owner said the app does not support the light theme for now, and that the failing tokens may be corrected.
- Decision:
  - v2.0 ships the dark theme only, on Android (both flavors) and on the desktop. There is no theme setting; the "Theme" row of `desktop-windows/06-settings.png` is not shown. A light theme comes later through a new decision.
  - The light values stay in `design/tokens.json`. The generators emit the dark theme only. UI code uses semantic tokens only, never raw colors, so a light theme later is a generation and review task.
  - Contrast: dark pairs below 4.5:1 for normal text (`text.tertiary` on canvas, surface and raised, 3.2 to 3.7) get corrected values in `design/tokens.json` that reach 4.5:1 on all three backgrounds. Each correction is listed in DESIGN_TOKENS.md with the original Figma value, and the owner mirrors it in Figma. Light pairs wait for the light theme.
  - Android: the legacy flavor uses a dark parent theme without day and night switching; the modern flavor always uses the dark color scheme. The launch window background is dark to avoid a white flash, and the system bars use light icons.
  - Desktop: CSS `color-scheme: dark`. System dialogs such as file pickers follow the system theme.
- Android: API 19 renders the dark View theme from the pinned libraries; API 37 renders the Compose dark scheme edge to edge. System force-dark plays no role because the app is already dark.
- Alternatives considered: dark, light and system from the start (the original scope): no light designs exist and the light tokens fail contrast; deferred.
- Consequences: WP-0.6 generates dark only. WP-3.1 and WP-3.7 drop theme switching. The manual checklist step for themes and the light screenshot baselines in TEST_STRATEGY.md change. Design gap G1 becomes "later".

## D-35 How long the receiver keeps an unfinished transfer

- Status: Proposed (2026-12-13). The owner answered Q-18 with 15 minutes and asked that it be tested in each case. That value conflicts with reliability invariants, so PROTOCOL.md section 8 (24 hours) and TRANSFER_RELIABILITY.md stay unchanged until the owner chooses an option below.
- Context: PROTOCOL.md 7.3 step 5 and section 8 keep the journal and the `.wdtpart` files 24 hours after the last activity, configurable from 1 hour to 7 days. The same period bounds how long a cancellation is remembered (section 7 step 11) and how long a decision is remembered for a repeated offer (7.5 step 1).
- Conflicts with 15 minutes:
  1. Invariant I3 promises automatic recovery after any transient fault, including sleep, reboot and a killed process. With 15 minutes, a laptop lid closed for 20 minutes, a Windows update reboot, or an Android force-stop followed by opening the app later makes the receiver delete the partial data, and the transfer must start again from zero. F-N2 (outages of minutes or hours), F-P3, F-P4 and F-P5 describe resuming within the retention period.
  2. PROTOCOL.md 7.3 step 4 and section 8 give the sender 30 minutes of timed reconnect attempts. With 15 minutes of retention, the second half of that window can only end in `transferExpired`.
  3. Invariant I6 and F-R10: a sender that returns after the receiver forgot a cancellation gets `transferExpired` instead of `cancelled`, so the two sides end in different terminal states. F-R5: an offer repeated after 15 minutes asks the user a second time.
  4. Transfers paused by the user or for full or removed storage would lose their partial data after 15 minutes if the session is not kept open during the pause.
  5. Large transfers (the desktop design shows 1.02 TB) would lose hours of progress after a short interruption. TRANSFER_RELIABILITY.md section 7 also says "after 24 hours".
- Options for the owner:
  - A, literal: delete partial data 15 minutes after the last contact by wall clock. Needs amendments to I3, F-N2, F-P3, F-P4, F-P5, a 15-minute timed reconnect window, and new copy.
  - B, recommended: 15 minutes, counted only while the receiver runs and is awake and has no open session with the sender for that transfer. Sleep, power-off and a stopped receiver app do not consume the period, and the period does not run while a session stays open, including a paused one kept alive by Ping. Decisions and terminal outcomes are kept as small records without file data (transfer identifier, decision, outcome) for 7 days, independent of the partial data, which fixes conflict 3. The sender's timed reconnect window becomes 15 minutes. I3 then needs one bound: an outage on the sender's side or the network longer than 15 minutes of receiver uptime ends with "send again". Needs a clock per platform that stops during sleep (verify: Linux `CLOCK_MONOTONIC`, Windows `QueryUnbiasedInterruptTime`, Android `SystemClock.uptimeMillis`, which also stops in the frequent deep sleep of a phone with the screen off and so lengthens the period), with the consumed time persisted in the journal.
  - C: keep 24 hours as the default and offer 15 minutes as a setting. Keeps every invariant, but is not the owner's answer.
- Tests the owner asked for, valid for every option: for each case, one run that resumes just before the period ends and one that comes back just after it. L1 runs the real 15 minutes on virtual time; L2 and L3 use a shortened test period; L4 runs once with the real value. Cases: short and long network loss (F-N1, F-N2), receiver killed (F-P1), sender killed (F-P2), Android force-stop (F-P3), sleep of each side (F-P4), reboot of each side (F-P5), app update (F-P6), wall clock jump during the wait (F-P9), user pause, storage full (F-S2), storage removed (F-S4), cancel followed by a late resume (F-R10), repeated offer (F-R5), and expiry while the receiver app is not running, which is cleaned up at the next start. After expiry: no `.wdtpart` file is left (I4), both sides reach the same terminal state (I6), and the sender shows the "send again" state.
- Android: the same rules on API 19 and API 37. The Android force-stop exception of I3 is bounded by the chosen period.
- Consequences once decided: PROTOCOL.md 7.3, section 7 step 11 and section 8, TRANSFER_RELIABILITY.md sections 1, 3 and 7, new reliability vectors for the expiry boundary, and the manual checklist.

## D-36 Desktop sleep prevention during transfers

- Status: Accepted (2026-12-13), owner answer Q-19. Linux details marked (verify) wait for a `wdt-researcher` task.
- Decision:
  - While at least one transfer is moving data (not paused and not waiting for a device), the desktop app prevents idle sleep. Setting "Keep this computer awake during transfers", on by default. The request is released within 5 seconds after the last active transfer stops.
  - The display may still turn off. Sleep the user or the hardware asks for (closed lid, power button, Sleep from the menu, critical battery) is never blocked.
  - Windows: a power request (`PowerCreateRequest`, then `PowerSetRequest` with `PowerRequestSystemRequired`), released with `PowerClearRequest`. Unlike `SetThreadExecutionState`, it is not bound to one thread, which suits a tokio runtime, and `powercfg /requests` shows the reason "Wireless Data Transmission: transfer in progress". Verify the behavior on Modern Standby laptops such as the owner's ThinkPad, where turning off the idle display may enter standby despite a system-required request.
  - Linux: an inhibitor that blocks automatic suspend on idle but not a closed lid or an explicit suspend, on GNOME and KDE (verify which one does that: the XDG Desktop Portal `Inhibit` interface, a logind inhibitor, or the session manager's own interface).
  - After a sleep that was not prevented, sessions are found dead and reconnect (TRANSFER_RELIABILITY.md F-P4).
- Android: not affected. On API 19 and API 37 the partial wake lock and the Wi-Fi lock during active transfers stay mandatory and have no setting, because Android drops Wi-Fi without them (ANDROID_PLATFORM_MATRIX.md).
- Alternatives considered: no prevention (idle sleep stalls long transfers); preventing sleep whenever the app runs (drains batteries); `SetThreadExecutionState` from a dedicated thread (works, but the reason is invisible to the user).
- Consequences: WP-3.2 implements it with the setting; the settings row needs a design; WP-3.9 tests it on Windows and Linux.

## D-37 Export keys: public data only

- Status: Accepted (2026-12-13), owner answer Q-13.
- Decision:
  - "Export keys" writes one JSON file with public data only: the device's own public identity and, for each trusted device, its name, platform, fingerprint, static public key and paired-at time. Private keys, pairing tokens and any other secret are never exported.
  - Enforced by construction: the exporter depends only on read-only interfaces for the public identity and the trust store, never on the key store. The security reviewer checks that dependency list.
  - The format is in `docs/features/PAIRING.md`. Release builds have no import in v2.0. The test-only `trust import` of `wdt-cli` and `jvm-peer`, used by the lab to pre-pair peers, reads the same format.
- Android: the file is saved through `ACTION_CREATE_DOCUMENT` (Storage Access Framework), which works the same on API 19 and API 37 and needs no storage permission. Desktop: the system save dialog.
- Alternatives considered: exporting private keys for backup or migration: a stolen file would let anyone impersonate the device; declined by the owner.
- Consequences: WP-7.4 follows this format; one format serves export and the lab's pre-pairing.

## D-38 Version policy: latest stable, and the three kinds of pin

- Status: Accepted (2026-12-13). It interprets CLAUDE.md rule 7; the owner is informed and a wording change to the rule is proposed.
- Context: Rule 7 asks for the latest stable version the target platform allows, with pins only where an old OS forces them. WP-0.2 (`docs/research/VERSION_BASELINE.md`) found other reasons a latest stable cannot be used: a vendor compatibility table ends below it (the Kotlin Gradle plugin 2.5.0 documents AGP up to 9.4.1 and Gradle up to 9.8.1), a framework declares a peer range that excludes it (Angular 22 requires TypeScript below 6.1), and hard requirements that no stable release meets (detekt built on Kotlin 2.5, TypeScript bindings without comments).
- Decision:
  - The default is the latest stable release.
  - Three kinds of deviation are allowed. Each one is a pin with a row in the "Pins" table of VERSION_BASELINE.md: the artifact, the kind, the reason, the exit condition, and the decision that allows it.
    1. Platform pin: an old operating system needs an older version. Only the legacy flavor has these (AndroidX for API 19, D-03). They are declared with `strictly` constraints so that a transitive dependency cannot raise them.
    2. Compatibility pin: the vendor of a directly connected tool documents a range that ends below the latest stable, or a framework's declared peer range excludes it. The newest version inside every documented range is used. A newer version outside a documented range is adopted only after the full build and test suite pass with it (both Android flavors including the API 19 and API 37 emulator tests, or both desktop systems), and the result is recorded in VERSION_BASELINE.md.
    3. Pre-release exception: allowed only when no stable release meets a hard project requirement, only for build and test tools or for code that never runs in the shipped apps, always pinned to an exact version, and moved to the first stable release at the next dependency refresh.
  - A pin never hides a failure. When the latest stable breaks something, the work package reports it; nobody pins silently.
  - The dependency refresh work package at each phase exit re-examines every pin.
- Android: platform pins exist only for the legacy flavor on API 19 to 23. The modern flavor (API 24 to 37) has no platform pin.
- Alternatives considered: the literal rule (pins only for an old OS): it would force combinations the vendors do not support, such as TypeScript 7 with Angular 22, which does not install, or drop tools such as detekt. Pinning freely: versions drift without reasons.
- Consequences: Proposed CLAUDE.md rule 7 wording that names the three kinds. VERSION_BASELINE.md gets a "Pins" table. D-39, D-40, D-43 and D-44 are the first pins under this policy.

## D-39 Android and JVM build toolchain

- Status: Accepted (2026-12-13). Source of every version: VERSION_BASELINE.md (WP-0.2).
- Decision:
  - Baseline set: Kotlin 2.5.0 (its Compose compiler and serialization plugins at the same version), Metro 1.6.1, Android Gradle Plugin 9.4.1, Gradle 9.8.1, Android SDK Build-Tools 36.0.0, compileSdk and targetSdk 37. Every pair lies inside the ranges the vendors document.
  - Compatibility pins (D-38): AGP 9.4.1 while 9.5.3 is the latest stable, and Gradle 9.8.1 while 9.9.4 is the latest, because the Kotlin Gradle plugin 2.5.0 documents AGP up to 9.4.1 and Gradle up to 9.8.1.
  - WP-0.3 builds the skeleton with AGP 9.5.3 and Gradle 9.8.1 first. It adopts 9.5.3 only when the whole WP-0.3 acceptance passes with it: both flavors assemble, unit tests, lint, detekt and ktlint pass, and the instrumented smoke tests pass on the API 19 and API 37 emulators. Otherwise 9.4.1 stays and the failure is recorded in VERSION_BASELINE.md. Newer Gradle versions are tried at a dependency refresh, not in WP-0.3.
  - JDK 17 everywhere: the JVM that runs Gradle, the Java toolchain that compiles, CI, and the JVM that runs `android/core/jvm-peer`. Reason: AGP 9.4 and 9.5 name 17 as their minimum and default, the only JDK with a vendor statement. One JDK also keeps the F-Droid reproducible build simple (D-29). It is a compatibility pin; exit condition: AGP release notes that name a newer default, or a dependency refresh that proves the full build on a newer LTS.
  - One JVM bytecode target for every Kotlin module, Android and plain JVM alike, set in one convention plugin, so Gradle never rejects a `core/*` module for an Android consumer. Proposed value: 17. WP-0.3 proves it on the KitKat path: the instrumented smoke test on the API 19 emulator runs code from a `core/*` module that uses lambdas, sealed hierarchies and string templates. If D8 cannot handle that target for minSdk 19, every module drops to the highest target that passes.
  - Metro moves together with Kotlin (risk R11): a Kotlin upgrade waits for a Metro release that lists it.
- Android: the legacy APK (API 19) and the modern APK (API 37) come from the same toolchain. The API 19 smoke test is the proof for the KitKat path.
- Alternatives considered: AGP 9.5.3 without proof (no source says it works with Kotlin 2.5.0); JDK 21 or 25 (inside Gradle's range, but no AGP statement); a different bytecode target per module type (Gradle variant matching would fail between `core/*` and the Android modules).
- Consequences: WP-0.3 acceptance grows by the AGP 9.5.3 trial and the API 19 bytecode check. VERSION_BASELINE.md records the outcome.

## D-40 Kotlin static analysis: detekt 2.0 alpha and ktlint 2.0

- Status: Accepted (2026-12-13).
- Decision:
  - detekt 2.0.0-alpha.8 (group `dev.detekt`), pinned exactly. Pre-release exception (D-38). Reason: detekt analyses the sources with its own embedded Kotlin compiler front end. The newest stable, 1.23.8, embeds Kotlin 2.0.21, five minor language versions behind the Kotlin 2.5 code it would check, so it cannot be trusted with syntax and analysis added since 2.0. 2.0.0-alpha.8 is built on Kotlin 2.5.0. It is a build tool and never enters an APK. Exit condition: detekt 2.0.0 stable.
  - detekt configuration stays small: the default rules plus the size and complexity rules that back CODING_STYLE.md section 6. No custom rules; comments and names belong to the style gate.
  - If 2.0.0-alpha.8 does not run with the toolchain of D-39, WP-0.3 reports it, and the architect decides between 1.23.8 and removing detekt. detekt is never switched off silently.
  - ktlint 2.0.0 under its new group `io.github.ktlint.core`: confirmed. It is the latest stable and is built on Kotlin 2.5.0. WP-0.3 verifies that the Gradle plugin that provides `ktlintCheck` (`org.jlleitschuh.gradle.ktlint` 15.0.1) runs ktlint 2.0.0 from the new group, and the researcher confirms the plugin's license, which its POM does not state. If either check fails, the architect chooses another runner, and the `ktlintCheck` command in CLAUDE.md may change.
- Android: build tools only; nothing changes on API 19 or API 37.
- Alternatives considered: detekt 1.23.8 (stable, but analyses with an outdated front end). No detekt (ktlint and Android lint do not check function and class size, which CODING_STYLE.md relies on).
- Consequences: The detekt row in the "Pins" table. WP-0.3 acceptance includes a detekt and ktlint run on both flavors.

## D-41 Navigation: one back stack in presentation, Navigation 3 in the modern flavor

- Status: Accepted (2026-12-13).
- Context: VERSION_BASELINE.md lists `androidx.navigation3:navigation3-runtime` 1.2.2 and `navigation-compose` 2.10.2, both stable with minSdk 24. D-03 shares everything below rendering, and the UI modules only render state and forward intents. The legacy flavor cannot use either library.
- Decision:
  - `presentation` owns navigation: `NavigationBackStack` exposes a state stream of an immutable list of typed destinations (a sealed `Destination` hierarchy) and offers push, pop and switching the top-level destination. It is pure Kotlin and unit tested like every state holder.
  - Modern flavor: Navigation 3 renders that list with `NavDisplay`. Tablet two-pane layouts use its scenes together with the Material 3 adaptive library (verify the artifact names, versions and minSdk of at most 24). `navigation-compose` is not used.
  - Legacy flavor: no navigation library. One activity renders the same back stack, one view tree per destination, and back presses go through `OnBackPressedDispatcher` to the back stack.
  - Entry points (share sheet, notifications, Quick Settings tile, app shortcuts) start with their own initial back stack.
  - After the process dies, the app starts at its top-level destination. Everything that must survive (transfers, settings, trust) lives in the node and in persistence, not in navigation.
- Android: API 19 to 23 (legacy) and API 24 to 37 (modern) follow the same navigation state, so both UIs behave alike. Navigation 3 needs minSdk 24, which the modern flavor has.
- Alternatives considered: `navigation-compose` 2.10.2: its `NavController` keeps the back stack inside the Compose UI, so navigation would be written twice, once per UI. Fragments in the legacy flavor: more lifecycle complexity than one activity that swaps views.
- Consequences: ARCHITECTURE.md rows for `presentation`, `ui-modern` and `ui-legacy`. WP-2.4 tests navigation transitions; WP-2.5 and WP-2.7 render them.

## D-42 BouncyCastle artifact: bcprov-jdk15to18

- Status: Accepted (2026-12-13). WP-0.S1 confirms it on the API 19 emulator.
- Decision:
  - `org.bouncycastle:bcprov-jdk15to18` 1.87 in `core/crypto`, used by both flavors and by `jvm-peer`. Only the lightweight API (`org.bouncycastle.crypto.*`) is used, never the JCA provider.
  - Reason: this JAR is Java 5 bytecode built for old runtimes, so it cannot call Java 8 library APIs that API 19 lacks, and it is a single-release JAR without `META-INF/versions` entries to package. Version and classes are the same as `bcprov-jdk18on` 1.87 (VERSION_BASELINE.md), so this is not a rule 7 deviation.
  - WP-0.S1 checks on the API 19 emulator that X25519, ChaCha20-Poly1305, SHA-256, HMAC and BLAKE3 pass their vectors, and that these classes load from the app, not from a BouncyCastle copy inside the platform (check the class loader of a loaded class). If `bcprov-jdk15to18` fails there, `bcprov-jdk18on` is tried and this decision is superseded.
  - The modern flavor uses the same artifact, because `core/crypto` is one module shared by both flavors.
  - R8 removes unused classes from release builds. Debug builds of the legacy flavor rely on multidex; WP-0.3 reports the method count.
- Android: API 19 gets the most conservative bytecode; API 37 runs the same classes without a difference.
- Alternatives considered: `bcprov-jdk18on` (the researcher's recommendation): Java 8 multi-release JAR; fine for the modern flavor, but more risk on API 19 for no gain here. A different artifact per flavor: impossible without splitting the shared `core/crypto` module.
- Consequences: The researcher's recommendation in VERSION_BASELINE.md changes. If BouncyCastle stops publishing the `jdk15to18` line, this decision is revisited.

## D-43 Desktop IPC contract and TypeScript bindings

- Status: Accepted (2026-12-13). Source: `docs/research/binding-generator.md` (WP-0.2).
- Context: The frontend needs TypeScript types for everything the Rust side sends or receives over Tauri IPC. Only the specta family produces output without comments through an option; `ts-rs` and `tauri-specta` write fixed comments. The specta family has no stable release that supports this API.
- Decision:
  - New crate `desktop/crates/wdt-ipc-contract` holds every type that crosses the IPC boundary: command arguments and results, event payloads and Channel messages, with serde and `specta::Type` derives. It has no Tauri dependency, so the export runs on any CI runner without WebKitGTK. `src-tauri` uses these types. Wire types in `wdt-protocol` do not derive `specta::Type` and never cross IPC directly; the UI sees view-level types, not protocol messages.
  - Generator: `specta` 2.0.0-rc.29, `specta-serde` 0.0.16 and `specta-typescript` 0.0.16, each pinned exactly (`=`). Pre-release exception (D-38). Reasons: no stable generator meets the no-comments rule by an option; the derives only describe types for the export test and run no code in the app; the generated file is committed, and the JSON on the wire and over IPC comes from serde, so replacing the generator later changes no data. Exit condition: specta 2.0.0 stable, with all three crates moved together at a dependency refresh.
  - Export settings: `framework_prelude("")` and the single-file layout. The module-tree layout cannot recognise its own earlier output without the banner, so it is not used. The generated file lives in the frontend at a path fixed by WP-0.4, and nobody edits it by hand.
  - No generated wrappers: the Angular bridge services call `invoke` and `listen` by hand and use the generated types on both sides. The IPC contract tests of WP-3.2 cover command and event names.
  - Every serde enum with struct variants, in `wdt-ipc-contract` and in `wdt-protocol`, carries `rename_all_fields = "camelCase"` next to `rename_all = "camelCase"`. Without it serde keeps snake_case field names inside the variants. CROSS_LANGUAGE_NETWORKING.md section 3 states the same rule for the wire.
  - 64-bit numbers: specta refuses `u64` and `i64`. Sizes and byte counts above 4 GiB cross IPC through one newtype in `wdt-ipc-contract` that serializes as a JSON number, is typed `number` in TypeScript, and rejects values above 2^53 − 1, the same limit as protocol JSON. WP-0.4 picks the specta override that achieves this.
  - Two tests in `wdt-ipc-contract`, run by `cargo test --workspace`: one regenerates the file and fails when it differs byte for byte from the committed one, printing the command that regenerates it; one fails when the generated file contains `//` or `/*`, which also catches doc comments and the `/** @deprecated */` that `#[deprecated]` would add.
  - The generated file needs no style gate exclusion.
- Android: not affected; Android has no IPC boundary of this kind (API 19 and API 37 unchanged).
- Alternatives considered: `tauri-specta` (typed command wrappers, but fixed comments that need a style gate exclusion, and also a release candidate). `ts-rs` (stable, but a fixed banner comment in every file). Hand-written TypeScript types (no generator, but Rust and TypeScript drift apart, caught only by contract tests).
- Consequences: ARCHITECTURE.md gains `wdt-ipc-contract`. WP-0.4 creates the crate, the export and both tests. The "Impact on the plan" in `binding-generator.md`, which put the derives on `wdt-protocol`, is superseded by this decision.

## D-44 Frontend tool versions and the license policy

- Status: Accepted (2026-12-13).
- Decision:
  - TypeScript 6.0.x, the newest patch (6.0.3 on 2026-12-13). Compatibility pin (D-38): `@angular/compiler-cli` 22 requires `>=6.0 <6.1`, so the npm `latest` 7.0.2 cannot install with Angular 22. Exit condition: the first Angular release that accepts TypeScript 7 (Angular 23 is expected in June 2027).
  - Style Dictionary 5.x (5.8.0), the latest stable. The "Style Dictionary 4" in DESIGN_TOKENS.md is outdated and must not become a pin. WP-0.6 checks that 5.x reads `design/tokens.json` (W3C format) as intended and that its outputs carry no generated header comment (D-13). It needs Node 22 or newer; the project uses Node 26 LTS.
  - ktlint is covered by D-40.
  - Licenses of shipped code (APKs, desktop installers, the frontend bundle): permissive licenses such as Apache-2.0, MIT, BSD, ISC, Zlib, CC0, Unicode and the Bouncy Castle Licence, plus MPL-2.0 for unmodified third-party packages (file-level copyleft). Fonts under SIL OFL 1.1 are bundled unmodified and complete, without subsetting, which keeps the Cyrillic glyphs (D-33) and respects the Reserved Font Name, with the license texts in the third-party notices. The exact allow lists live in the supply chain checks of WP-0.5 (`cargo deny`, the Gradle license report, an npm license check). Any other license needs an architect decision.
  - GPL, LGPL and AGPL code is never linked, bundled or vendored. `desugar_jdk_libs` (GPL v2 with the Classpath Exception) is not used; shared code avoids `java.time` (ANDROID_PLATFORM_MATRIX.md).
  - Copyleft tools may run as unmodified external programs that the products do not contain. Renovate (AGPL-3.0-only) runs as the hosted Renovate GitHub app or as the unmodified official container in CI, in dashboard-only mode (D-24). It is never a `package.json` dependency and is never vendored or modified. Its configuration file is the project's own. Confirmed.
- Android: the license policy applies to both flavors; nothing differs between API 19 and API 37.
- Alternatives considered: TypeScript 7 with an Angular override (unsupported by Angular 22). Keeping Style Dictionary 4 (an older major without a reason). Banning every copyleft license including MPL-2.0 (would block common Rust packages in the desktop dependency tree).
- Consequences: Rows in the VERSION_BASELINE.md "Pins" table for TypeScript. DESIGN_TOKENS.md names Style Dictionary 5. WP-0.5 writes the allow lists.
