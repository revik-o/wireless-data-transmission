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

- Status: Accepted (2026-12-13). The display name is superseded by D-27; application ID, version codes and APK names stay in force. Kotlin package names differ from the application ID and are set in D-53 (2026-12-14).
- Application ID `com.revik_o.wdt` for both flavors. Display name "WDT".
- `versionCode = major * 100000 + minor * 1000 + patch * 10 + flavorDigit`, with legacy = 1 and modern = 2. Example: 2.0.0 gives 200001 (legacy) and 200002 (modern). For the same release, the modern APK always has the higher code, so a device that upgrades from Android 6 to 7 can install the modern APK as an update.
- APK names: `wdt-<version>-legacy.apk` (Android 4.4 to 6.0) and `wdt-<version>-modern.apk` (Android 7.0 and later).

## D-05 Native implementation per platform, one specification

- Status: Accepted (2026-12-13)
- Context: A shared Rust core on Android would remove duplicate protocol code. But Android NDK r26 and later support only API 21+, Rust tracks the current LTS NDK and tests against API 21, and the owner asked for Kotlin on Android.
- Decision: Kotlin implementation on Android, Rust implementation on desktop. `docs/protocol/PROTOCOL.md` is the single source of truth. Conformance vectors in `docs/protocol/vectors/` and the interop suite (Kotlin core on the JVM against `wdt-cli`) keep them identical. No NDK code on Android.
- Consequences: Protocol changes are made in the spec first, then in both implementations within the same milestone. The interop suite runs on every push.

## D-06 Secure channel: Noise XX

- Status: Accepted (2026-12-13). Revised on 2026-12-14 (FU-16): hardening rules from the security reviews of spike S1 (`docs/plan/reviews/WP-0.S1a.md`, findings N1 to N14 and the threat model notes; `docs/plan/reviews/WP-0.S1b.md`, the Kotlin half: non-canonical keys, the message 1 size, the failure step, and notes for WP-1.x). They are binding for WP-1.1, WP-1.3 and WP-1.4. PROTOCOL.md 4.2, 4.3, 4.6, 4.7, sections 5, 8, 10 and 11 carry the wire rules.
- Context: TLS on API 19 needs a bundled provider, because the platform lacks modern cipher suites and current Conscrypt releases require API 21. Certificates add complexity that a peer-to-peer app does not need.
- Decision: `Noise_XX_25519_ChaChaPoly_SHA256` over TCP for every connection.
  - Rust: the `snow` crate.
  - Kotlin: a small Noise implementation (HandshakeState, SymmetricState, CipherState from the Noise specification) built on BouncyCastle lightweight primitives (X25519, ChaCha20-Poly1305, SHA-256, HMAC). It must pass the official Noise test vectors for this protocol name before any other code uses it. Spike S1 evaluates existing JVM Noise libraries first, and adopts one only if it is maintained and passes the vectors.
  - Identity: one static X25519 key pair per installation. Fingerprint: SHA-256 of the static public key. The UI shows the first 8 bytes as colon-separated hex (`4F:A2:91:0C:7E:13:B8:55`).
  - Short authentication string (SAS): six decimal digits derived from the handshake hash, exact formula in PROTOCOL.md.
- Hardening rules (FU-16, 2026-12-14):
  1. Hostile public keys (N1 of WP-0.S1a; threat model notes of WP-0.S1b). Every Diffie-Hellman operation (ee, es, se) checks the remote public key and the result, inside the Diffie-Hellman function of each implementation:
     1. Canonical encoding. A public key with bit 255 set, or with a value of p = 2^255 - 19 or more, fails with `nonCanonicalKey`. X25519 itself ignores bit 255 and reduces such values modulo p. Without this check, one private key would have several public encodings and therefore several fingerprints: the S1b probe completed a handshake with bit 255 of the initiator's static key flipped, and the responder recorded a different fingerprint for the same private key, in both BouncyCastle and `snow`. Such aliases cannot impersonate anyone, but they would let one key look like several devices.
     2. Low order. A result of 32 zero bytes, compared in constant time, fails with `lowOrderKey`. Today `snow` 0.10.3 accepts such a result, while BouncyCastle 1.87 throws, so honest-key interop tests cannot show the difference.
     3. Failure point. Both checks run inside the first Diffie-Hellman operation that uses the hostile key, before its result is mixed into the handshake state, and nowhere else, so both languages fail at the same step with the same failure kind. A hostile `e` in message 1 fails on the responder at `ee` inside the writing of message 2, before any byte of message 2 is sent. A hostile `e` in message 2 fails on the initiator at `ee` inside the reading of message 2, before the encrypted static key is decrypted. A hostile `s` fails at `es` (initiator, message 2) or `se` (responder, message 3), before that message's payload is decrypted.
     - Rust: `wdt-crypto` gives `snow` its own resolver. Its X25519 wraps the default one and runs checks 1 and 2 inside `dh`.
     - Kotlin: the Diffie-Hellman function runs check 1 before BouncyCastle's `generateSecret`. It maps BouncyCastle's exception for an all-zero result to `lowOrderKey` and also checks the output itself, so a library change cannot remove the rule silently.
     - Both implementations must produce every outcome, failure kind and failing step in `docs/protocol/vectors/noise/hostile-public-keys.json`, including its accepted control case (RFC 7748).
     - Remaining aliases: adding a point of small order to a public key gives another canonical key with the same Diffie-Hellman results, so a key still has a few aliases. A check that the key lies in the prime-order subgroup would remove them, but it needs a scalar multiplication that neither library offers, so it is not done. This is acceptable because anyone can create new key pairs at no cost anyway. Abuse limits therefore never rely on fingerprints alone: the per-address and total limits of PROTOCOL.md section 8 back every per-fingerprint limit.
  2. Any failure ends the connection (N4). A failed preamble, handshake message or transport record closes the connection with an abort. Nothing is retried on that connection, and the handshake state is discarded. Neither implementation may continue from a state rolled back before the failed message (the `snow` behavior behind RUSTSEC-2026-0626 is never used), and the Kotlin implementation must not copy that rollback. Tests tamper with messages 2 and 3 (tag flip, truncation, reordering) and with the prologue through the real connection code, and expect `protocolViolation` (N11).
  3. Sizes and deadlines before decryption (N2, N3, N8, N9). Message 1 is exactly 32 bytes: the initiator's `e` and nothing else. The spike accepted a 65,535-byte message 1 with an unauthenticated payload; that is now rejected from its frame length. Message 2 is exactly 96 bytes (empty payload). Message 3 is 65 to 320 bytes. A transport frame is 17 to 65,535 bytes. Every length is checked from the frame header, before the body is read or decrypted. The handshake has a deadline for the whole phase and one per frame. "Silence" means that no complete frame has arrived, not that no byte has (PROTOCOL.md 4.2 and section 8, CROSS_LANGUAGE_NETWORKING.md section 4). Section 8 limits on message counts are enforced like size limits.
  4. Trust checks at fixed points (N3). The initiator checks the responder's static key against the fingerprint it expects (QR code, trust store or beacon) after message 2 and before it sends message 3. The responder checks trust after message 3 and before it sends or accepts any application record (PROTOCOL.md 4.3).
  5. Identity before trust (threat model). Message 2 carries no payload, so a device that only probes the port learns the fingerprint and nothing else. Both sides exchange their full `deviceHello` as the first control record, each after its own trust check has passed. Hidden visibility closes the listener (D-08, PROTOCOL.md 4.6).
  6. Unauthenticated handshakes are limited (N10). There is a rate limit per source address, a cap on pending handshakes, and a cap on sessions from unknown devices (PROTOCOL.md section 8). A rule for simultaneous connections in both directions keeps duplicates from filling the per-peer session limit (PROTOCOL.md 4.7).
  7. Key handling (N6, N7, N12, N14).
     - Private keys, the static one and the ephemeral ones, live in holders that wipe their bytes when dropped: `zeroize` (`Zeroizing`, `ZeroizeOnDrop`) in Rust; in Kotlin, one `ByteArray` that is filled with zeros after use and never turned into a `String`. Key holders have no derived `Debug` and no default `toString`; they print at most the fingerprint. Keys never appear in error values, logs or traces.
     - Fixed-ephemeral test hooks exist only in test code. Rust: `snow`'s `fixed_ephemeral_key_for_testing_only` is in `disallowed-methods` of `clippy.toml`, and test code allows it explicitly. Kotlin: the fixed-ephemeral factory lives only in test source sets.
     - Release logs and traces never contain the handshake hash, the SAS, the pairing token, keys or plaintext. The SAS appears only on screen. Debug-only key logging stays as in CROSS_LANGUAGE_NETWORKING.md section 8.
     - The QR pairing token is compared in constant time: `subtle` in Rust, and in Kotlin an XOR-accumulating loop over the full length in `core/crypto`, with a test. `MessageDigest.isEqual` is not relied on, because its timing on API 19 is unverified.
  8. Supply chain floors for WP-0.5 (N5): `snow` 0.10.2 or newer, `curve25519-dalek` 5.1.0 or newer, `serde_json` 1.0.157 or newer. `cargo deny` bans every older version in the lock file, and the devops brief cites this point. Floors are minimums, not pins (D-38): the latest stable version still applies.
  9. Notices (N13): the third-party notices carry the BSD-3-Clause attributions of `curve25519-dalek` and `subtle`. Official Noise vectors copied into `docs/protocol/vectors/` keep their license notice (MIT, noise-c).
  10. Implementation notes for WP-1.3 and WP-1.4 (WP-0.S1b):
      - SAS: the formula in PROTOCOL.md 4.4 is RFC 5869 HKDF with salt and info, not the Noise-internal HKDF. Kotlin uses BouncyCastle's `HKDFBytesGenerator` with SHA-256. Rust uses an RFC 5869 implementation recorded in VERSION_BASELINE.md. Both pass the SHA-256 test cases of RFC 5869 before the SAS vectors.
      - Randomness, Kotlin: only `SecureRandom()` with the default constructor. `SecureRandom.getInstance("SHA1PRNG")`, `setSeed` and `SecureRandom(byte[])` are forbidden. The BouncyCastle provider is never inserted with `Security.addProvider` or `insertProviderAt`, because the code uses BouncyCastle's lightweight API directly. A detekt `ForbiddenMethodCall` rule enforces all of this in `core/*` and `platform`. On API 19, `SecureRandom()` resolves to AndroidOpenSSL, and the 2013 PRNG fix concerns API 16 to 18 only, so nothing else is needed. Rust uses the operating system generator through `snow`'s default resolver.
      - Encryption limits: each side checks the plaintext limit (65,519 bytes for a transport record; the payload limits of 4.2 for handshake messages) before it encrypts, never after, so an oversized record never uses a nonce.
      - Nonces: a test with an injected counter checks the nonce encoding at high counters (unsigned 64-bit counter, little-endian at offset 4, the value 2^64 - 1 reserved), with a matching vector produced by `snow`.
- Android: rules 1 to 10 hold on API 19 and API 37. BouncyCastle's X25519, its HKDF and the constant-time loop are pure Java and behave the same on both levels.
- Consequences: The same code path on every Android version. No certificate generation. The SAS gives the pairing screens their six-digit code. From FU-16: WP-1.1 reviews the hardening text in PROTOCOL.md and confirms the proposed numbers; WP-1.2 generates the remaining handshake vectors (hostile static keys in messages 2 and 3, size limits); WP-1.3 and WP-1.4 implement rules 1 to 7 with the tamper tests; WP-0.5 adds the floors of rule 8.

## D-07 Transport and transfer engine

- Status: Accepted (2026-12-13). Amended by D-64 (2026-12-15, FU-37, spike S3). Status note (2026-12-15): the spike confirms TCP, 8 MiB chunks each verified with BLAKE3, small files back to back, and resume from a journal. "Up to four data connections" is corrected by D-64 point 2: four streams per transfer, counting the control session as stream 0 (PROTOCOL.md 7 item 2 and section 8), so at most three `transferData` connections. D-64 adds the start with two streams and the growth rule, the acknowledgement batch defined in bytes with a window per stream, and hashing off the cipher thread.
- TCP, default port 47001 (configurable). One control connection per session, plus up to four data connections per transfer. Files are split into 8 MiB chunks, each verified with BLAKE3. Small files are sent back to back without round trips. Folders stream while they are still being indexed. Transfers resume from a persisted journal after network loss, sleep or app restart.
- Android writes received files through the storage abstraction (D-22). The desktop writes to the chosen folder through `.wdtpart` files that are published under the final name when verified (PROTOCOL.md 7.2).

## D-08 Discovery

- Status: Accepted (2026-12-13). Revised on 2026-12-14 (FU-16): the visibility modes now also govern the TCP listener, after the S1 threat model note that any prober could read the device identity from handshake message 2.
- UDP multicast beacons to `239.255.47.1:47001`, plus subnet broadcast as a fallback, plus unicast replies to queries. Peers expire after three missed beacons. Manual connection by IP address or QR code covers networks with client isolation.
- Visibility modes: Everyone (switches back to Trusted only after 10 minutes, shown as a countdown in the UI), Trusted only (beacons carry no device name), Hidden (no beacons, no replies).
- Listener per mode (FU-16, PROTOCOL.md 4.6):
  - Everyone and Trusted only: the TCP listener is open. A device that connects without being trusted learns only the fingerprint, which the beacons already show. Handshake message 2 has no payload, and the device name follows only after the trust check (D-06 rule 5).
  - Hidden: the listener is closed, so the device does not answer a port scan or a handshake. The only exception is the pairing screen ("Show code"): while it is open, the listener is open, so that a scanning device can connect; it closes with the screen. Outgoing connections work in every mode, and sessions that are already open stay until they end. While the device is hidden, other devices cannot reconnect to it, so an incoming transfer waits until the device becomes visible again.
- mDNS is not used by WDT itself. It is used only by the Quick Share compatibility module (D-18).
- Android: hold a `MulticastLock` while discovering. Request `ACCESS_LOCAL_NETWORK` when targeting API 37. The listener rules are the same on API 19 and API 37; in Hidden mode without an open session or pairing screen, nothing needs the foreground service for listening (D-23).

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

- Status: Accepted (2026-12-13). Amended by D-50 (2026-12-14): event streams are bounded per event type and report lag to the subscriber in both languages.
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

- Status: Accepted (2026-12-13), see `docs/features/CALLS.md`. The owner confirmed remote control only on Windows (Q-08) and the SMS reply behind a setting that is off by default (Q-14). Google Play constraints on the SMS and call log permissions: D-29. Revised on 2026-12-15 after spike WP-0.S4 (`spikes/S4/android/README.md`, `docs/research/spike-S4-calls.md`), details in CALLS.md: silencing the ringer needs `MODIFY_PHONE_STATE` (measured on API 26 and 37, no public API on API 19), so the phone always reports it unsupported and the computer never shows it; answer and end work on API 37 although deprecated since API 29; Linux uses `org.pipewire.Telephony` (PipeWire 1.4.0 and later), and BlueZ `Telephony1` is a later backend behind the same trait; the Windows reason below is corrected: the phone-line API needs the restricted capability `phoneLineTransportManagement`, package identity and the Windows "Phone calls" privacy setting, and fails without explanation on current Windows 11 builds, but no document says that it refuses third-party apps. Windows stays remote control only (Q-08). Android 21 to 25, 27, 28 and 29 to 36 were not run; their matrix cells come from the documentation.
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

- Status: Accepted (2026-12-13), requested by the owner. The retention period of partial data is set by D-35 (accepted 2026-12-14): 15 minutes of retention time, which runs only while the receiver is running and awake with no session for the transfer.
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

- Status: Accepted (2026-12-13). Amended by D-64 (2026-12-15, FU-37, spike S3). Status note (2026-12-15): confirmed. Blocking `java.net` with one reader and one writer coroutine per connection and bounded channels runs on API 19 with kotlinx.coroutines 1.11.0. On the emulators it costs 17 to 25 percent CPU over the bare cipher, and raw TCP is far faster than the cipher, so `java.nio` is not revisited. D-64 point 4 adds one stream worker per transfer stream for hashing and file I/O, beside the reader and writer, which only frame, decrypt and encrypt.
- Context: Android uses Kotlin and the desktop uses Rust (D-05). The owner asked how their sockets work together.
- Decision:
  - The implementations share no code and no runtime. They share the byte-level contract in PROTOCOL.md and the rules in `CROSS_LANGUAGE_NETWORKING.md`: big-endian unsigned integers, length-prefixed frames, UTF-8 JSON with fixed rules for names, optionals, defaults and unknown fields, 64-bit offsets.
  - Kotlin uses blocking `java.net` sockets on `Dispatchers.IO` with one reader and one writer coroutine per connection and bounded channels. This works the same on API 19 and API 37. Rust uses tokio with `socket2` for socket options and the same reader and writer split.
  - Both map platform errors to the same `TransportFailure` names and use the same timeouts from PROTOCOL.md section 8.
  - Compatibility is proven bottom-up: codec vectors, fixed-key handshake vectors, loopback interop in all four pairings on Linux and Windows, the fault lab, emulators, real devices.
- Alternatives considered: a shared Rust core through JNI (rejected in D-05), `java.nio` channels on Android (more complex, no benefit at four streams per transfer; WP-0.S3 may revisit it with numbers).
- Consequences: Every protocol or codec change ships with vectors and both implementations in the same milestone. `android/core/jvm-peer` exists as the Kotlin twin of `wdt-cli`.

## D-27 Product display name

- Status: Accepted (2026-12-13), owner answer Q-02. Supersedes the display name in D-04. Revised on 2026-12-14 (FU-14): the owner confirmed the running text rule (Q-24).
- Context: D-04 set the display name "WDT". The owner kept the application ID `com.revik_o.wdt` and asked for the full name.
- Decision:
  - Display name: "Wireless Data Transmission". It is used wherever the operating system or a store shows the app's name: Android application and launcher label, the share sheet target, the desktop window title (taskbar, Alt+Tab), the Windows Start menu entry, installers and the installed apps list, the Linux desktop entry `Name`, store listings, and the About screen.
  - The name is a brand and is not translated (D-33).
  - "WDT" stays the short name in identifiers: application ID, module and crate names, `.wdtpart`, protocol magic values, APK names (D-04), and `Keywords=WDT;` in the Linux desktop entry so a search for "WDT" finds the app.
  - Running UI text and the desktop title bar (owner answer Q-24): the logo lockup in the desktop title bar shows the full name. Running text uses "WDT" ("Open WDT on the other device", "Send with WDT"), because the full name makes sentences and menu entries too long. The Android launcher label stays the full name, and launchers shorten it.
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

- Status: Accepted (2026-12-13), owner answer Q-04. Supersedes D-17. Amended by D-45 (2026-12-14), which resolves the (verify) items from research R-1 and R-2 and replaces "both flavors in one listing" on Google Play with the modern flavor only. Revised on 2026-12-14 (FU-14): Google Play is deferred, so v2.0 does no Play-specific work (owner answer Q-32, D-45 point 10). The Flatpak and Snap exclusion is confirmed (Q-26). Revised on 2026-12-14 (FU-15): the AppImage depends on Q-38 (D-44). Amended by D-63 (2026-12-15, owner answer Q-38): Linux ships deb, rpm and an installation script for Arch Linux; there is no AppImage.
- Context: D-17 excluded Google Play because the planned permissions needed Play policy exceptions. The owner wants WDT to be available everywhere: GitHub Releases, F-Droid, Google Play and other stores.
- Decision:
  - Android: GitHub Releases (both APKs), F-Droid (both flavors), Google Play (both flavors in one listing, chosen by minSdk and the version code order of D-04). Other Android stores receive the same artifacts when the owner registers there.
  - Windows: GitHub Releases (NSIS and MSI) and a winget manifest that points to the release. Microsoft Store later.
  - Linux: GitHub Releases (deb, rpm, and a `PKGBUILD` that installs the deb's files as a pacman package on Arch Linux, D-63). Flatpak and Snap stay out of v2.0 because their sandboxes block file manager integration and the Bluetooth telephony service (`docs/features/OS_INTEGRATION.md`); the owner confirmed this (Q-26). No AppImage (owner answer Q-38, D-63).
  - Google Play is deferred (owner answer Q-32): v2.0 ships through GitHub Releases, F-Droid and winget. The Play constraints below stay design rules, so a later Play release needs no redesign, but no Play listing, declaration or upload is prepared in v2.0. D-45 point 10 lists what is deferred and what stays.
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
- Consequences: WP-8.4 adds the winget manifest; the Play listing, app bundles, Data safety form and permission declarations are deferred with Play (D-45 point 10). WP-8.5 adds the privacy policy. `docs/features/CALLS.md` and `ANDROID_PLATFORM_MATRIX.md` list the Play constraints. Research task for every (verify) item.

## D-30 No internet relay in v2.0

- Status: Accepted (2026-12-13), owner answer Q-07 ("No"). Supersedes D-19.
- Decision: v2.0 has no relay. Devices connect only over the local network, including manual addresses on it. There is no `wdt-relay` crate, no relay setting and no rendezvous secret in the trust store. The only network call outside the local network that remains allowed is the opt-in link preview (D-15).
- Android: nothing to build on API 19 or API 37.
- Alternatives considered: an opt-in, self-hosted relay (D-19), left for a later version.
- Consequences: WP-7.3 is removed. The relay row in desktop Settings and design gap G14 for the relay are dropped. Diagnostics for networks that isolate devices suggest a hotspot or another network. PROTOCOL.md section 12 no longer plans the relay for v2.0. The CLAUDE.md exception for "the opt-in relay" is void.

## D-31 Desktop window chrome: custom title bar with native window behavior

- Status: Accepted (2026-12-13), owner answer Q-09. Supersedes D-21. The implementation path is confirmed by a spike before WP-3.1 (WP-0.S6). Amended by D-46 (2026-12-14), which specifies the native mechanisms from research R-4 and adds the minimum window width.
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

- Status: Accepted (2026-12-13), owner answer Q-12. Supersedes D-22. The (verify) item on API 29 is resolved by research R-3 (2026-12-14): Android 10 sets the legacy storage flag from an explicit `requestLegacyExternalStorage="true"` whatever the targetSdk, so the rule stands unchanged and an instrumented test on API 29 confirms it. Photo picking on API 19 to 29 is specified in D-45 and ANDROID_FILE_SELECTION.md. Revised on 2026-12-14 (FU-14): the owner confirmed that navigation on API 30 and later has no Files destination (Q-25).
- Context: D-22 had the built-in file manager ask for All files access (`MANAGE_EXTERNAL_STORAGE`) on API 30 and later, which Google Play restricts (D-29). The owner decided that the built-in file manager exists only below Android 11, and that Android 11 and later use the system file manager and pickers. The owner asked that user-facing documentation not mention this difference.
- Decision:
  - API 19 to 29 (Android 4.4 to 10): the built-in file manager is available. `READ_EXTERNAL_STORAGE` and `WRITE_EXTERNAL_STORAGE` with `android:maxSdkVersion="29"`, install-time on API 19 to 22 and runtime on API 23 to 29. On API 29 the manifest sets `requestLegacyExternalStorage="true"` so the file manager keeps path access (verify that API 29 devices honor it when targetSdk is 37). Saving: `Download/WDT` by path on API 19 to 28, MediaStore Downloads on API 29.
  - API 30 and later (Android 11 and newer): no built-in file manager, no `MANAGE_EXTERNAL_STORAGE`, and no storage or media permissions at all. Picking: the system document picker (`ACTION_OPEN_DOCUMENT` with multiple selection), the folder picker (`ACTION_OPEN_DOCUMENT_TREE`), the system photo picker for photos and videos, and the share sheet from any file manager. Saving: MediaStore Downloads into `Download/WDT`, or a folder the user picked through the Storage Access Framework, with a persisted grant.
  - One platform component, `FileSelectionCapabilities`, answers whether the built-in file manager is available. The presentation layer hides every entry to it when it is not, and opens the system pickers instead.
  - On KitKat, removable SD cards stay read-only for apps outside their own folders (unchanged from D-22).
  - User-facing documentation (README, user guide, store listings, release notes, in-app help) does not describe this difference. It is recorded only here, in `docs/features/ANDROID_FILE_SELECTION.md` and in the engineering documents that must implement it.
- Android: API 19 uses the built-in file manager with install-time permissions. API 37 uses only the system pickers and requests no storage permission; a manifest test asserts that no storage permission applies above API 29.
- Alternatives considered: All files access with a fallback (D-22): most capable, but restricted on Play and alarming to users; declined by the owner. A built-in browser over Storage Access Framework trees on API 30 and later: duplicates the system file manager and still cannot open the storage root or `Download`; rejected.
- Consequences: The Compose file manager is needed only for the modern flavor on API 24 to 29. The modern Files tab and the tablet Files screen appear only there; navigation on API 30 and later has no Files destination: phones keep three bottom navigation tabs, and the tablet rail has no Files item (owner answer Q-25). Design gap G6 loses the All files access explanation. WP-2.3 and WP-2.8 change scope.

## D-33 Languages and localization

- Status: Accepted (2026-12-13), owner answer Q-11. Amended by D-48 (2026-12-14), which resolves the (verify) items from research R-6 and makes the MSI installer English only. Revised on 2026-12-14 (FU-14): the translation review follows the owner's answer to Q-27.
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
  - Agents write the Russian and Ukrainian strings. The owner reviews them later, at a time the owner chooses (Q-27). Checkpoints and promotions do not wait for that review. Until it happens, the glossary and the parity tests keep the translations consistent, and the owner's findings are fixed in a later work package.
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

- Status: Accepted (2026-12-14), owner answer Q-23 (option B). Proposed on 2026-12-13 after the owner's answer to Q-18 (15 minutes, tested in each case). Revised on 2026-12-14 (FU-14): the options became the decision below. Option B keeps the owner's 15 minutes and keeps the reliability invariants except for one stated bound. Revised on 2026-12-14 (FU-21): the clock facts are checked (`docs/research/PROFILING_AND_CLOCKS.md` section 1); point 2 names the platform calls, rules out Rust `Instant` and Android `elapsedRealtime` for retention time, and sends the sleep states that no source covers to the L4 sleep test. Amended by D-59 (2026-12-15): the Rust platform calls of point 2 live in `wdt-platform-clock` as `SystemUptimeClock`, through `rustix` on Linux and `windows-sys` on Windows; `wdt-transfer` keeps the `UptimeClock` trait and implements it for that type.
- Context: PROTOCOL.md 7.3 step 5 and section 8 kept the journal and the `.wdtpart` files 24 hours after the last activity, configurable from 1 hour to 7 days. The same period bounded how long a cancellation is remembered (section 7 step 11) and how long a decision is remembered for a repeated offer (7.5 step 1). A literal 15 minutes by wall clock would break these promises:
  1. Invariant I3 promises automatic recovery after any transient fault, including sleep, reboot and a killed process. A laptop lid closed for 20 minutes, a Windows update reboot, or an Android force-stop followed by opening the app later would make the receiver delete the partial data. F-N2 (outages of minutes or hours), F-P3, F-P4 and F-P5 describe resuming within the retention period.
  2. The sender's 30 minutes of timed reconnect attempts (7.3 step 4) would end in `transferExpired` in their second half.
  3. Invariant I6 and F-R10: a sender that returns after the receiver forgot a cancellation would get `transferExpired` instead of `cancelled`. F-R5: an offer repeated after 15 minutes would ask the user a second time.
  4. Transfers paused by the user, or for full or removed storage, would lose their partial data during the pause.
  5. Large transfers (the desktop design shows 1.02 TB) would lose hours of progress after a short interruption.
- Decision:
  1. Retention period: the receiver keeps the journal and the `.wdtpart` files of an unfinished transfer until the transfer has had 15 minutes of retention time. Retention time runs only while all three hold: the receiver process runs, the device is awake, and no session with the sender for that transfer is open. Sleep, power-off and a stopped receiver app do not consume it. A paused transfer whose session stays open (kept alive by Ping) does not consume it either.
  2. Clock: an uptime clock that stops during sleep and ignores wall clock changes. The code reads it through the platform call directly:
     - Linux: `clock_gettime` with `CLOCK_MONOTONIC`, which does not count suspend. `CLOCK_BOOTTIME` counts suspend and is not used.
     - Windows: `QueryUnbiasedInterruptTime`, in units of 100 ns, which excludes sleep and hibernation and which neither the user nor the time service can change. It exists from Windows 7.
     - Android: `SystemClock.uptimeMillis()`, which stops in deep sleep. `SystemClock.elapsedRealtime()` counts deep sleep and is not used.
     Rust `std::time::Instant` is not used for retention time. Its documentation leaves open whether suspend counts, and on Windows it reads `QueryPerformanceCounter`, not the clock above. In Rust, `wdt-transfer` defines a small `UptimeClock` trait with one implementation per platform; the Linux and Windows calls go through a system-interface crate (candidates from the research: `rustix` or `libc`, and `windows-sys`), and the work package that adds the clock asks the researcher for its VERSION_BASELINE.md row. In Kotlin, `core/transfer` defines the `UptimeClock` interface, `platform` implements it with `SystemClock.uptimeMillis()`, `core/jvm-peer` with `System.nanoTime()` for tests, and the L1 suites with virtual time. Every clock restarts from zero at boot, so the journal stores consumed retention time as a duration, never a clock reading. The startup marks of D-57 point 11 keep their own clock, because they measure seconds in which the computer does not sleep.
     The receiver adds the consumed retention time to the transfer's journal at least every 60 seconds and when it stops. After a crash at most 60 seconds of consumption are lost, which only lengthens the period.
     No source covers two sleep states: Windows Modern Standby (connected standby) and Linux suspend-to-idle (`s2idle`). The L4 sleep test below settles both. If a clock runs during one of them, retention time is consumed while the computer sleeps, which breaks point 1 for that state. The measurement then goes to a status note on this decision with a correction before release.
  3. Expiry: when retention time reaches 15 minutes, the receiver deletes the `.wdtpart` files and the journal entries of that transfer. A transfer that expired while the receiver app was not running is cleaned up at the next start, after 15 minutes of retention time have elapsed in total. A later `transferResumeRequest` gets `error` with code `transferExpired`, and the sender shows the "send again" state.
  4. Outcome records: the receiver keeps a small record for each transfer, with no file data: the transfer identifier, the peer fingerprint, the decision (accepted or declined) and the terminal outcome (completed, cancelled or expired). Records live 7 days by wall clock, independent of the partial data. A repeated offer within that time gets the stored decision (7.5 step 1, F-R5). A late resume of a cancelled transfer gets `cancelled` (section 7 step 11, F-R10, I6). A wall clock jump only moves the deletion of these small records.
  5. Sender: the timed reconnect window becomes 15 minutes (7.3 step 4). After it, the transfer waits for the device and tries again when discovery sees the receiver or the user asks, as before.
  6. The period is fixed at 15 minutes and is not a setting in v2.0. Settings (WP-3.7, the Android settings) offer no retention choice.
  7. Invariant I3 gets one bound: an outage on the sender's side or of the network that lasts longer than 15 minutes of receiver retention time ends with "send again". Every other promise of I3 and I6 stands.
- Tests the owner asked for. For each case, one run resumes just before the period ends and one comes back just after it. L1 runs the real 15 minutes on virtual time; L2 and L3 use a shortened test period; L4 runs once with the real value. Cases: short and long network loss (F-N1, F-N2), receiver killed (F-P1), sender killed (F-P2), Android force-stop (F-P3), sleep of each side (F-P4), reboot of each side (F-P5), app update (F-P6), wall clock jump during the wait (F-P9), user pause with the session open and with it closed, storage full (F-S2), storage removed (F-S4), cancel followed by a late resume (F-R10), repeated offer (F-R5), and expiry while the receiver app is not running. After expiry: no `.wdtpart` file is left (I4), both sides reach the same terminal state (I6), and the sender shows the "send again" state. One more test per platform proves that sleep does not consume retention time: the receiver's operating system sleeps for longer than the period, and the transfer then resumes. The operating system itself must sleep; a paused VM does not test the clock. On Windows the test runs in Modern Standby where the hardware uses it, and in S3 sleep where it offers that. On Linux it runs with `s2idle` and with `deep` where `/sys/power/mem_sleep` offers both. On Android it runs on a physical phone with the screen off and no charger, because whether an emulator enters deep sleep is not established.
- Android: the same rules on API 19 and API 37; `SystemClock.uptimeMillis` exists on both. It also stops in the deep sleep of a phone with the screen off, so the period can last longer than 15 minutes of wall time; that only keeps partial data longer. During an active transfer the wake lock keeps the device awake (WP-2.2). The Android force-stop exception of I3 is bounded by the same 15 minutes of retention time.
- Alternatives considered:
  - A, literal: delete partial data 15 minutes after the last contact by wall clock. It breaks I3 for every sleep, reboot and force-stop, and needs amendments to I3, F-N2, F-P3, F-P4 and F-P5. Not chosen by the owner.
  - C: keep 24 hours as the default and offer 15 minutes as a setting. It keeps every invariant, but it is not the owner's answer.
  - The previous rule: 24 hours after the last activity, configurable from 1 hour to 7 days. Replaced by this decision.
- Consequences: WP-1.1 applies this decision to PROTOCOL.md: 7.3 steps 4 and 5, section 7 step 11, 7.5 step 1, and the section 8 rows (timed reconnect window 15 minutes; resume retention 15 minutes of retention time, not configurable; outcome records 7 days). TRANSFER_RELIABILITY.md sections 1 (the I3 bound), 3 (F-N2, F-P3, F-P4, F-P5) and 7 (the "after 24 hours" text) change with it. New reliability vectors cover the expiry boundary. The manual checklist gets the expiry steps. The journal gains the consumed retention time per transfer, and the transfer history holds the outcome records (WP-1.6, WP-1.7).

## D-36 Desktop sleep prevention during transfers

- Status: Accepted (2026-12-13), owner answer Q-19. Amended by D-47 (2026-12-14), which specifies the Windows and Linux mechanisms from research R-5 and records the Modern Standby limit.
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

- Status: Accepted (2026-12-13). Source of every version: VERSION_BASELINE.md (WP-0.2). WP-0.3 result (2026-12-14): AGP 9.5.3 passed the full acceptance, including the API 19 bytecode proof at target 17, and is adopted, so the AGP compatibility pin ends; Gradle 9.8.1 stays pinned. "JDK 17 everywhere" is amended by D-51 (the Gradle daemon runs on JDK 21), and compileSdk by D-52 (37.1).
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

- Status: Accepted (2026-12-13). WP-0.S1 confirms it on the API 19 emulator. The multidex point below is superseded by the single-dex plan of D-55 (2026-12-14).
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

- Status: Accepted (2026-12-13). Source: `docs/research/binding-generator.md` (WP-0.2). Amended by D-49 (2026-12-14): the rule for optional fields over IPC, how the generated file is covered without the style gate (the sentence "needs no style gate exclusion" below is replaced), and the dependency on `wdt-protocol` for the integer limit.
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

- Status: Accepted (2026-12-13). Revised on 2026-12-14 (FU-15): the license policy covers what the project fetches, copies and ships, not operating system libraries that the app only uses at run time; each Linux package format has its own rule. Source: `docs/research/DEVELOPER_PREREQUISITES.md` (licence flag for `libayatana-appindicator`). The AppImage rule waits for the owner (Q-38, proposed default below). The licenses of the AppIndicator libraries and the bundler facts marked (verify) wait for a `wdt-researcher` check. Revised on 2026-12-14 (FU-21): dependencies that only build or test the products get their own allow list, and copyleft programs used for profiling and screen recording fall under the external-program rule. Source: `docs/research/PROFILING_AND_CLOCKS.md` sections 2, 3 and 7. Revised on 2026-12-15 (FU-21, facts from `docs/research/FU-19-tray-crypto-lint.md` sections 1 to 3): the facts marked verify above are settled. The tray uses the `tray-icon` crate with its `ksni` backend, so no package declares, bundles or loads an AppIndicator library. The Unlicense joins the allow list. Q-38 no longer mentions a GPL tray library. Revised on 2026-12-15 (owner answer Q-38, D-63): Linux ships no AppImage. The proposed rule for LGPL libraries inside the AppImage is withdrawn; it never applied. The Arch Linux package follows the deb and rpm rule.
- Decision:
  - TypeScript 6.0.x, the newest patch (6.0.3 on 2026-12-13). Compatibility pin (D-38): `@angular/compiler-cli` 22 requires `>=6.0 <6.1`, so the npm `latest` 7.0.2 cannot install with Angular 22. Exit condition: the first Angular release that accepts TypeScript 7 (Angular 23 is expected in June 2027).
  - Style Dictionary 5.x (5.8.0), the latest stable. The "Style Dictionary 4" in DESIGN_TOKENS.md is outdated and must not become a pin. WP-0.6 checks that 5.x reads `design/tokens.json` (W3C format) as intended and that its outputs carry no generated header comment (D-13). It needs Node 22 or newer; the project uses Node 26 LTS.
  - ktlint is covered by D-40.
  - Licenses of shipped code (APKs, desktop installers, the frontend bundle): permissive licenses such as Apache-2.0, MIT, BSD, ISC, Zlib, CC0, the Unlicense, Unicode and the Bouncy Castle Licence, plus MPL-2.0 for unmodified third-party packages (file-level copyleft). Fonts under SIL OFL 1.1 are bundled unmodified and complete, without subsetting, which keeps the Cyrillic glyphs (D-33) and respects the Reserved Font Name, with the license texts in the third-party notices. The exact allow lists live in the supply chain checks of WP-0.5 (`cargo deny`, the Gradle license report, an npm license check). Any other license needs an architect decision.
  - GPL, LGPL and AGPL code is never linked into the products, bundled or vendored. There is one exception, described below: JMH in benchmark configurations. A second one, LGPL libraries inside an AppImage, was proposed and is withdrawn, because there is no AppImage (Q-38, D-63). `desugar_jdk_libs` (GPL v2 with the Classpath Exception) is not used; shared code avoids `java.time` (ANDROID_PLATFORM_MATRIX.md).
  - Scope (FU-15). The allow list and the copyleft rule above apply to three things:
    1. dependencies that Cargo, Gradle and npm resolve, with the wider list for build and test dependencies below;
    2. code copied or vendored into the repository;
    3. every file inside a release artifact: APK, Windows installer, deb, rpm, the Arch Linux package (D-63) and the frontend bundle.
  - System libraries are outside that scope, whatever their license, when all three of these hold:
    1. the operating system or its package manager provides them;
    2. the app uses them unmodified, through their public interface, by dynamic linking or by loading them at run time;
    3. no WDT artifact contains them.
    On Linux this covers WebKitGTK, GTK, GLib and libsoup (LGPL). The tray loads no system library (Linux tray, below). On Windows it covers the WebView2 runtime and the system DLLs, and on Android the platform. The supply chain checks of WP-0.5 do not scan system libraries. The third-party notices list them as system requirements.
  - A system library under the GPL, not the LGPL, may back only an optional feature. The app starts and works without that library and hides the feature. Since FU-21 no such case exists.
  - Linux tray (FU-21). The facts from FU-19:
    - The code of the AppIndicator library (`libayatana-appindicator`, and Canonical's `libappindicator`) is LGPL-2.1 or LGPL-3. Arch's `GPL-3.0-only` is one label for the whole source tree, which includes GPL-3 build and packaging files. The libraries it depends on, `libayatana-indicator3`, `libayatana-ido3` and `libdbusmenu-gtk3`, contain GPL-3 source files.
    - When Tauri's `tray-icon` feature is on, the Tauri CLI adds the AppIndicator package to deb `Depends`, rpm `Requires` and pacman `depends`, and copies the library into the AppImage, where linuxdeploy adds its dependency chain. A real deb, rpm and AppImage showed this. The `deb.recommends` and `rpm.recommends` fields exist, but they do not remove that dependency. Tauri's `linux-ksni` backend does not change any of this, because the CLI looks only for the `tray-icon` feature. It reads that feature from every `[dependencies]` and `[target.*.dependencies]` section without evaluating the target, and from `app.trayIcon` in `tauri.conf.json` (read from the `tauri-cli` 2.13.1 source).
    - Tauri's default backend opens the library at run time and panics when it is missing; the process exits with code 101. `catch_unwind` around the tray creation keeps the app running.
    Decision:
    1. The tray uses the `tray-icon` crate directly, with `default-features = false` and the feature `ksni`, on Linux and Windows. On Linux this is a StatusNotifierItem over D-Bus (`ksni`, Unlicense), the backend that Tauri's `linux-ksni` also uses, and it loads no library. On Windows the feature changes nothing. No manifest section enables Tauri's `tray-icon` feature, `tauri.conf.json` has no `trayIcon` entry, and the app crate has no Cargo feature named `tray-icon`. So the CLI declares no tray dependency and copies no tray library.
    2. As a result, no WDT package declares or contains an AppIndicator or dbusmenu library, and the build host needs no AppIndicator development package.
    3. The tray is optional on Linux. `src-tauri` creates it inside `catch_unwind`. An error or a panic means "no tray": it is logged once and changes nothing else. Without a tray, every tray action stays available in the window, and launch at sign-in starts with the window minimized instead of hidden. This covers GNOME without the AppIndicator extension, and desktops that offer only the older XEmbed tray, which `ksni` does not serve.
    4. While the tray relies on `catch_unwind`, the release profile keeps `panic = "unwind"`.
    5. A package check fails when deb `Depends` or `Recommends`, rpm `Requires`, or the Arch package's `depends` or `optdepends` names an AppIndicator or dbusmenu package. The first version also checked the files inside the AppImage; that part ended with the AppImage (Q-38, 2026-12-15).
    WP-3.2 verifies three things before it builds the tray on this: the tray appears on KDE Plasma, under X11 and Wayland, and on GNOME with the AppIndicator extension; on GNOME without the extension the app runs without a tray; and on Windows the crate works on Tauri's main-thread event loop. If the Windows part fails, Windows alone uses Tauri's tray through an app crate feature that maps to `tauri/tray-icon` and that only the Windows build command passes with `--features`. A Linux build never enables it, so the CLI never sees it there.
  - deb, rpm and the Arch Linux package (D-63): the packages contain only WDT's own files and declare the system libraries as package dependencies. With the Linux tray above, these are only the WebKitGTK and GTK libraries that the Tauri CLI adds, and their Arch names in the `PKGBUILD`. Allowed without further conditions.
  - AppImage: not shipped (owner answer Q-38, 2026-12-15, D-63). The rule proposed for it is withdrawn without having applied: LGPL libraries allowed inside the AppImage only, unmodified and replaceable, with license texts and source archives, and a CI check of every shared object. The fact behind it stays for any later proposal: an AppImage carries its own libraries by design. The Tauri AppImage bundler copies GTK, WebKitGTK and their dependencies into the artifact (140 shared objects in the FU-19 probe), which is bundling under this policy. A future AppImage therefore needs a new decision.
  - Copyleft tools may run as unmodified external programs that the products do not contain. Renovate (AGPL-3.0-only) runs as the hosted Renovate GitHub app or as the unmodified official container in CI, in dashboard-only mode (D-24). It is never a `package.json` dependency and is never vendored or modified. Its configuration file is the project's own. Confirmed.
  - Build and test dependencies (FU-21). A dependency that Gradle or npm resolves only to build, test or measure the products, and that never reaches a release artifact, may use a wider allow list: the shipped list above, plus EPL-1.0 and EPL-2.0 (JUnit), CC-BY-4.0 for data that a build tool reads (`caniuse-lite`, read by the Angular build), and GPL-2.0-only with the Classpath exception for JMH (`org.openjdk.jmh`) and nothing else. Where the line runs:
    1. Gradle: shipped are the runtime classpaths of the release variants of `app` (`legacyReleaseRuntimeClasspath` and `modernReleaseRuntimeClasspath`), which include every module the app ships. Every other configuration builds or tests: unit and instrumented tests, lint and detekt, the build logic, and the `jmh` configurations.
    2. JMH lives only in `jmh` source sets of the pure Kotlin `core/*` modules, created by the Gradle plugin `me.champeau.jmh` (Apache-2.0). No shipped configuration consumes a `jmh` source set or a JMH artifact. CI uploads benchmark results, never a benchmark JAR. `kotlinx-benchmark` runs JMH underneath and is not used.
    3. npm: shipped is the production tree, the `dependencies` of `desktop/frontend/package.json`, which holds every package that the bundle imports. The `devDependencies` tree builds and tests.
    4. Cargo: one list for the whole workspace, the shipped one. A Rust build or test tool under another license is installed as an external program (next point) and never enters `Cargo.lock`.
    The checks of WP-0.5 enforce this. The Gradle license report scans the shipped runtime classpaths with the shipped list and every other configuration with the wider list. A JMH artifact that leaks into a shipped classpath therefore fails the shipped list. The npm check splits the same way. `cargo deny` keeps its single list.
  - External programs for profiling and recording (FU-21). This extends the external-program rule above. Copyleft programs that the project runs, never contains and never modifies are allowed on developer machines and CI runners. Today these are:
    - `perf` (GPL-2.0);
    - FFmpeg (the Debian build is configured with `--enable-gpl`);
    - Valgrind (GPL-2.0), which `gungraun` starts if WP-1.13 adopts it (PERFORMANCE.md section 8);
    - `cargo flamegraph`, which contains `inferno` (CDDL-1.0).
    They are installed with the system package manager or with `cargo install` into a tool folder. They are never declared in `Cargo.toml`, `package.json` or a Gradle build, so no project lock file names them. If `inferno` ever entered `Cargo.lock`, the `cargo deny` license check would fail it. The performance lab starts them as separate processes. No installer, APK, Linux package or release archive contains them. Their outputs (recordings, traces, flame graphs) are measurement data, not product code.
  - The third-party notices list what ships. No document says that every build or test dependency is permissive.
- Android: the license policy applies to both flavors; nothing differs between API 19 and API 37. JMH and the external programs run on the build machine, not on either API level.
- Alternatives considered: TypeScript 7 with an Angular override (unsupported by Angular 22). Keeping Style Dictionary 4 (an older major without a reason). Banning every copyleft license including MPL-2.0 (would block common Rust packages in the desktop dependency tree). For FU-15:
  - Counting system libraries under the copyleft rule: no Linux desktop app could exist, because WebKitGTK and GTK are LGPL.
  - A Linux tray without the AppIndicator library, as an own D-Bus StatusNotifierItem implementation: it removes the GPL question for the tray, but replaces a component that Tauri provides. Reconsidered if the AppIndicator library turns out to be GPL and the tray cannot use the host's library from inside the AppImage.
  - Shipping the AppImage under GPL-3.0 terms as a whole (the Apache-2.0 code may be combined with GPL-3.0 code): it changes the license of a release artifact against the owner's intent.
  For the FU-21 tray:
  - Tauri's tray with the default backend, with the GPL-3 files of the chain accepted inside the AppImage as separate, replaceable files: GPL code would ship in a release artifact, and the default backend crashes the app when the library is missing.
  - Tauri's tray with `linux-ksni`: one less piece of glue code, but the CLI still declares and bundles the AppIndicator chain, because it looks only for the `tray-icon` feature.
  - No tray in the AppImage only: a second build configuration, and a missing feature for AppImage users, for a problem that the `ksni` backend removes everywhere.
  - Editing the built packages afterwards to remove the dependency and the libraries: fragile, and it changes artifacts after the bundler has produced them.
  - A weak (`Recommends`) dependency on the AppIndicator package: the fields exist, but the CLI still adds the hard dependency.
  - An own StatusNotifierItem implementation (the FU-15 alternative): `ksni` is exactly that, maintained, and the same code that Tauri uses.
  - Keeping the Unlicense off the allow list: `ksni` would then need its own exception. The Unlicense is a public-domain dedication with a permissive fallback, like CC0, which the list already holds.
  For the FU-21 build and test dependencies:
  - The copyleft rule for build and test tools as well: no JMH, so no reliable JVM micro-benchmarks; no `perf` flame graphs on Linux; no FFmpeg recording for the light-frame budget DS5; and JUnit 4 (EPL-1.0) would have to go.
  - The Android microbenchmark library (`androidx.benchmark`, Apache-2.0) instead of JMH: it measures the real Android runtime, but its current version needs minSdk 24 and refuses emulators, so it cannot run in CI. A later work package may add it for the modern flavor on a physical phone.
  - A hand-written timing loop on the JVM: no warm-up control and no protection against dead-code elimination, so the trend checks would measure noise.
  - One allow list for everything, widened by EPL and CC-BY: it would let EPL code into an APK without a decision.
- Consequences: Rows in the VERSION_BASELINE.md "Pins" table for TypeScript. DESIGN_TOKENS.md names Style Dictionary 5. WP-0.5 writes the allow lists. From FU-15: the crate, Gradle and npm license checks stay as they are; the work package that first builds the AppImage (WP-0.5 or WP-8.4) adds the AppImage content check, the notices and the attached source archives, once the owner has answered Q-38; the tray handles a missing AppIndicator library (WP-3.2). From FU-21 (tray): WP-3.2 builds the tray on the `tray-icon` crate with `ksni` and runs the three checks above; the package check of WP-8.4 fails on AppIndicator and dbusmenu dependencies or files; WP-0.5 adds the Unlicense to the `cargo deny` list; the researcher adds rows for `tray-icon` and `ksni` to VERSION_BASELINE.md and removes the AppIndicator development package from `docs/research/DEVELOPER_PREREQUISITES.md`; WP-8.1a keeps `panic = "unwind"`. From Q-38 (2026-12-15): no work package builds an AppImage, so the AppImage content check, the notices for bundled libraries and the attached source archives of FU-15 are not needed; the package check of WP-8.4 covers deb, rpm and the Arch package (D-63). From FU-21: WP-0.5 writes the two allow lists and splits the Gradle and npm license checks between shipped and build or test configurations; this settles JUnit 4 (EPL-1.0) and `caniuse-lite` (CC-BY-4.0). WP-1.13 adds JMH in `jmh` source sets only. WP-0.4e, WP-1.13 and WP-8.1a to WP-8.1c install FFmpeg, `perf`, Valgrind and `cargo flamegraph` as external tools.

## D-45 Distribution after research: Google Play with the modern flavor, F-Droid with the owner's signature

- Status: Accepted (2026-12-14). Amends D-29. Sources: `docs/research/R-1-google-play.md`, `docs/research/R-2-fdroid.md`, `docs/research/R-3-android-storage.md`. Revised on 2026-12-14 (FU-14): Google Play is deferred, so the Play points below are kept as the plan for a later Play release and are not worked on in v2.0 (owner answer Q-32, new point 10). The owner confirmed the modern-only Play listing (Q-33) and chose one shared signing key for when Play starts (Q-32).
- Context: D-29 left eight Google Play and F-Droid points marked (verify). The research answers them, with two surprises: Play documents no way to ship two bundles with different minSdk in one release, and the current F-Droid client needs Android 7.0 (API 24).
- Decision:
  1. Google Play listing: the modern flavor only, as an app bundle with minSdk 24. This replaces "both flavors in one listing" in D-29. Reasons: one bundle per application ID per release is the documented pattern, and the Play Store client on API 19 to 23 is unreliable anyway. A test on the internal testing track runs as early as possible, once the owner's Play Console account exists and both flavors build release artifacts, and no later than the start of WP-8.4. It checks whether one release accepts the modern bundle together with the legacy flavor (a second bundle, or a legacy APK). If Play accepts it and installs the legacy build on an API 19 to 23 device, a new decision adds the legacy flavor to the same listing. A second listing with its own application ID (for example a `.legacy` suffix) is rejected: it breaks the single application ID of D-04, so a phone updated from Android 6 to 7 would not receive the modern build as an update.
  2. Android 4.4 to 6.0 users install from GitHub Releases. The install guide says so. The F-Droid recipe builds both flavors with the version codes of D-04 if `fdroiddata` accepts two builds of one application ID per version (verify with the recipe draft in WP-8.4); otherwise F-Droid carries the modern flavor only. Either way the F-Droid client itself needs API 24 (client 2.0.x), so F-Droid is not a KitKat channel.
  3. `SEND_SMS` and `READ_CALL_LOG`: the Play policy lists "cross-device synchronization or transfer of SMS or calls" as an exception use case for non-default handlers. It needs the Permissions Declaration Form, a statement that no alternative method exists, and approval in review; approval is uncertain. The first Play submission includes the declaration. If Play refuses one or both, the `distributionChannel` flavor dimension of D-29 is added then, and the Play build omits only the refused permission and the feature that needs it: the caller number on API 28 and later for `READ_CALL_LOG`, the SMS reply for `SEND_SMS`. Call state, caller name from contacts, answer and decline stay in the Play build, because `READ_PHONE_STATE`, `READ_CONTACTS` and `ANSWER_PHONE_CALLS` are not in the restricted groups. GitHub Releases and F-Droid keep every feature.
  4. Foreground service: `connectedDevice` stays the only declared type (D-23). Its manifest prerequisite is met by `CHANGE_WIFI_MULTICAST_STATE`, which discovery needs anyway, so no runtime prompt is added. The Play Console declaration gives the description, the user impact of an interruption, the use case, and a video that shows the user pairing with another device inside the app (QR pairing, D-28) and sending a file. If Play does not accept a device on the local network as an external device, the fallback is a new decision about `dataSync` for user-started transfers, with its 6-hour daily limit on API 35 and later.
  5. Battery optimization: no build declares `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` or launches `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`. WDT is not one of the acceptable use cases, and the foreground service keeps the process during transfers. If tests show Doze drops, the app explains and opens `ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS`, which needs no permission. No design depends on an always-reachable idle listener.
  6. Signing (owner answer Q-32: one shared key, applied when Play starts): one release key for every channel. The owner's existing release key is uploaded to Play App Signing as the app signing key (encrypted with Google's PEPK tool), and a separate upload key signs the bundles sent to Play. GitHub Releases and F-Droid ship APKs signed with that release key. Users can then move between channels with an in-place update that keeps the identity and the trusted devices. The cost is that Google holds a copy of the key that signs every channel. The alternative, a key that Play generates, keeps the owner's key private but makes the Play build a different app for Android: moving between Play and the other channels needs a reinstall, a new identity and new pairings. The choice cannot be changed after the first Play upload. In v2.0 the owner's release key signs the GitHub Releases APKs and is the key F-Droid verifies (point 7); nothing is uploaded to Play.
  7. F-Droid publishes the owner-signed build after a reproducible-build check: the recipe names the release APK (`Binaries:`) and the signing certificate (`AllowedAPKSigningKeys:`), F-Droid builds from source, copies the owner's signature onto its own build, and publishes only when the result verifies. The release build therefore must be byte-identical from a clean tagged tree: JDK 17 and the Gradle wrapper pinned (D-39), exact dependency versions, no timestamps, no absolute build paths, signing with `apksigner` from Build-Tools 36.0.0, and APKs without the dependency metadata block (the Play bundle keeps it). The ART baseline profile tasks stay on only if the reproducibility check passes with them; otherwise they are disabled for release builds and the check result is recorded in VERSION_BASELINE.md. A CI job builds the unsigned release APKs of both flavors twice, in two different directories, and fails on any byte difference. F-Droid also expects about three months of public development before inclusion.
  8. No Google Play services module dependency in any manifest, including the `ModuleDependencies` entry that would install the backported photo picker on API 19 to 29. Every build behaves the same with or without Play services; the photo flow on those levels uses the document picker (ANDROID_FILE_SELECTION.md).
  9. targetSdk 37 meets Play's target API rule (API 36 or higher for new apps and updates from 2026-08-31). Confirmed.
  10. Google Play deferred (owner answer Q-32, 2026-12-14). v2.0 ships Android builds through GitHub Releases and F-Droid only; the desktop channels of D-29 are unchanged.
      - Deferred until the owner restarts Play work: the Play Console account and listing, app bundles, the internal testing track test of point 1, the Permissions Declaration Form for `SEND_SMS` and `READ_CALL_LOG` (point 3), the foreground service declaration and its video (point 4), the Data safety form, the upload of the release key to Play App Signing and the upload key (point 6), and Play-specific release notes.
      - Never added in v2.0: the `distributionChannel` flavor dimension. Without a Play review there is no refusal to react to, so every build keeps every feature.
      - Kept, because they are product or platform rules and not Play work: no proprietary SDKs or Play services module entries (F-Droid and point 8), permissions requested in context after an in-app explanation, no `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` (point 5), no `QUERY_ALL_PACKAGES`, the `connectedDevice` foreground service type and its manifest prerequisite (an Android 14 requirement), targetSdk 37, reproducible F-Droid builds (point 7), and the privacy policy page (WP-8.5).
      - Restarting Play later needs no redesign: the deferred items become a new work package, and points 1, 3, 4 and 6 apply as written.
- Android: API 24 to 37 receive the modern build from F-Droid and GitHub Releases, and from Play once Play starts. API 19 to 23 receive the legacy build from GitHub Releases, and from the f-droid.org website if F-Droid builds the legacy flavor. Both flavors target API 37.
- Alternatives considered: two Play listings (rejected in point 1). Requesting the battery exemption (forbidden for this use case). A Play flavor from the start (D-29: twice the variants for a refusal that may not come).
- Consequences: WP-8.4 starts with the F-Droid recipe draft; the internal-track test and the Play declarations (restricted permissions, foreground service with video, Data safety) are deferred with Play (point 10). The reproducible-build CI job belongs to the DevOps lane (WP-8.4, or WP-0.5 if the release workflow exists earlier). ANDROID_PLATFORM_MATRIX.md and CALLS.md carry the resolved constraints. D-37 is unaffected: exports carry public data only, whatever key signs the APK.

## D-46 Desktop window chrome: native mechanisms after research

- Status: Accepted (2026-12-14). Amends D-31. Source: `docs/research/R-4-tauri-frameless-window.md`. Nothing in R-4 was run on Windows or on a Linux desktop; WP-0.S6 proves or corrects every point.
- Context: D-31 required native window behavior with a custom title bar. R-4 found which parts Tauri 2 already provides, and that the Windows 11 snap layouts flyout cannot be triggered from the top-level window alone, because Windows does not send `WM_NCHITTEST` for pointer positions inside the WebView2 area.
- Decision:
  - Windows 11 snap layouts: `wdt-window-chrome` places a small transparent native child window over the rectangle where the Angular title bar draws its maximize button, above the WebView2. This replaces D-31's sentence that the native part answers the hit test for that rectangle from the top-level window. The child window:
    - answers `WM_NCHITTEST` with `HTMAXBUTTON`, using the pure hit-test function of D-31;
    - on a non-client left button release sends maximize or restore (`SC_MAXIMIZE` or `SC_RESTORE`) to the top-level window;
    - reports pointer enter and leave to Angular, which styles the HTML button as hovered, because the overlay takes the pointer from it;
    - follows the button rectangle that Angular reports in CSS pixels, converted with the window's DPI, after every resize, maximize, DPI change and layout change.
    Keyboard focus and screen readers stay on the HTML button; the overlay only takes the pointer. The overlay exists on Windows 11 (build 22000 and later) only.
  - Reference implementation: `tauri-plugin-snap-layout` 1.0.9 (MIT) uses this mechanism. WDT implements it in `wdt-window-chrome`. The plugin becomes the dependency only if the own implementation fails the Windows 11 checks of WP-0.S6. Plugins that draw their own caption buttons (`tauri-plugin-window-controls`, `tauri-plugin-frame`) or run the `dconf` command (`tauri-plugin-decorum`) are not used.
  - Windows, everything else: Tauri's undecorated resizing (a native border window that answers the edge hit tests) and `shadow: true` (a 1 px border on Windows 10, shadow and rounded corners on Windows 11) are used as they are. Moving uses the drag region, which starts the system move loop, so drag-to-top and edge snapping work. Tauri and tao offer no system window menu, so a right click on the title bar shows the window's system menu (`GetSystemMenu`, `TrackPopupMenuEx`) at the pointer and posts the chosen command. Alt+Space stays with the system, because the window keeps its system menu style.
  - Linux, move: Tauri's `startDragging`, which asks the compositor to move the window. tao passes the timestamp 0 instead of the event time; if a Wayland compositor refuses that, `wdt-window-chrome` starts the move from the captured GTK button press with its real time, as Tauri already does for resizing.
  - Linux, resize: the frontend draws resize handles along every edge and corner that show the matching resize cursor and call `startResizeDragging` with the direction. Tauri's own 5 px zones stay, but they show no cursor and are too narrow to aim at.
  - Linux, window menu: a right click on the title bar calls `gdk::Window::show_window_menu` with the real GDK button event, captured by a GTK signal on the WebKit view. On Wayland this becomes `xdg_toplevel.show_window_menu`, which a compositor may ignore; then nothing appears, and WDT draws no menu of its own.
  - Linux, double click: GNOME's `action-double-click-titlebar` is read from the settings portal, where GNOME exposes `org.gnome.desktop.wm.preferences`. `toggle-maximize` toggles, `minimize` minimizes, `menu` opens the window menu, `none` does nothing, and any other value toggles maximize. On KDE and other desktops a double click toggles maximize.
  - Linux, button layout: read `org.freedesktop.appearance` `button-placement` (type `(asas)`) with the portal's `ReadOne` and follow `SettingChanged` (GNOME implements it). If the key is missing or empty and the session is KDE Plasma, read `ButtonsOnLeft` and `ButtonsOnRight` of group `org.kde.kdecoration2` in the user's `kwinrc` at startup, using the letters `I` (minimize), `A` (maximize) and `X` (close) and ignoring every other letter; unset keys mean KWin's defaults, which put minimize, maximize and close on the right. Otherwise minimize, maximize and close sit on the right. Unknown entries are ignored. No `dconf` or `gsettings` command is run. One `zbus` connection serves these reads and the sleep inhibitor of D-47.
  - Minimum window width: 500 effective pixels or less, Microsoft's condition for snapping into the flyout's zones; 330 epx is the target if the layout allows. The same minimum applies on Linux. The design needs a narrow layout for that width.
  - `gdk` is used directly by `wdt-window-chrome` on Linux, at the same version as the `gtk` series that `tauri-runtime-wry` uses (0.19 today), so the app links one copy. `tao` is licensed Apache-2.0 only, which D-44 allows.
- Android: not affected (API 19 and API 37 unchanged).
- Alternatives considered: `tauri-plugin-snap-layout` as the first choice (small single-maintainer project; kept as reference and fallback). A WebView2 fix (the WebView2 team showed no interest). An own drawn window menu on Wayland when the compositor shows none (more code for a menu the desktop chose not to show).
- Consequences: OS_INTEGRATION.md "Desktop window" names the mechanism and the check for every cell; WP-0.S6 fills it. WP-3.1 sets the minimum window size and the resize handles; WP-3.2 implements the overlay, the window menu and the layout readers. DESIGN_INVENTORY.md needs the narrow layout (design gap). The researcher adds `gdk` to VERSION_BASELINE.md.

## D-47 Desktop sleep prevention: mechanisms after research

- Status: Accepted (2026-12-14). Amends D-36. Source: `docs/research/R-5-sleep-inhibit.md`. The Linux flag choice is settled by the manual check in WP-3.9 (below).
- Context: D-36 asked for a mechanism that blocks idle sleep during transfers but never a closed lid or an explicit suspend, and lets the display turn off.
- Decision:
  - Structure: a new crate `wdt-sleep-prevention` holds a pure policy (count of active transfers, the setting, the 5-second release delay of D-36 → hold or release) and one `SleepInhibitor` implementation per operating system. `src-tauri` feeds it the transfer states and the setting. The policy is unit tested without an operating system, and the crate builds without Tauri or WebKitGTK.
  - Windows: `PowerCreateRequest` with a simple reason string in the active language (D-33, "Wireless Data Transmission: transfer in progress" in English), `PowerSetRequest` with `PowerRequestSystemRequired` only, `PowerClearRequest` and `CloseHandle` on release and before the process exits. No display, execution or away-mode request.
  - Windows limits, accepted as documented by Microsoft: on Modern Standby systems running on battery, a system-required request ends 5 minutes after the system sleep timeout expires; on every system, user-initiated sleep (power button, lid, Sleep in the Start menu) ends all requests. A transfer that is interrupted this way resumes after wake (TRANSFER_RELIABILITY.md F-P4). There is no in-app hint in v2.0; the user guide says that on battery Windows may still sleep during a long idle transfer, and the log records whether the request was taken on battery.
  - Linux: the XDG Desktop Portal `org.freedesktop.portal.Inhibit.Inhibit` with an empty window identifier and a `reason` option, released by closing the returned request. Flags: Suspend (4) if that alone stops automatic suspend on GNOME and KDE; otherwise Suspend and Idle (12), as R-5 recommends. Suspend alone is preferred because the Idle flag also holds the screen: R-5 found that GNOME's blank action checks the Idle flag and that KDE maps it to its screen-settings inhibition. With 12 the screen would stay on, and probably unlocked, for as long as a transfer runs, against D-36's rule that the display may turn off. The WP-3.9 manual check decides on GNOME and on KDE: with automatic suspend set to 1 minute, a transfer keeps the machine awake; the screen still blanks and locks on its usual timeout; closing the lid and choosing Suspend still suspend. If only 12 works on a first-class desktop, 12 is used there and the user guide says that the screen stays on during transfers.
  - Linux fallback when no portal answers: a logind `idle` inhibitor in `block` mode on the system bus (`who` "Wireless Data Transmission", `why` the reason), held as an open file descriptor and released by closing it.
  - Never taken: a logind `sleep` lock in `block` mode (it would refuse the user's own suspend), `handle-lid-switch`, and the key-handling locks. No `systemd-inhibit` subprocess.
  - Known limit: an administrator who sets `LidSwitchIgnoreInhibited=no` in `logind.conf` makes the fallback's `idle` lock apply to the lid as well. Documented, not handled.
  - D-Bus through `zbus`, on the connection shared with D-46. `ashpd` is not added.
- Android: not affected. On API 19 and API 37 the partial wake lock and the Wi-Fi lock during transfers stay as in D-36.
- Alternatives considered: `PowerRequestDisplayRequired` on battery to outlast the Modern Standby limit (keeps the screen on and drains the battery, against D-36). `SetThreadExecutionState` (unchanged reasons in D-36). Flags 12 everywhere without a check (keeps screens on and unlocked during long transfers).
- Consequences: ARCHITECTURE.md gains `wdt-sleep-prevention`. WP-3.2 implements it; WP-3.9 runs the GNOME and KDE check above and the ThinkPad check: `powercfg /a` to see Modern Standby or S3, then a long transfer on battery with a 1-minute sleep timeout (expected sleep after about 6 minutes on Modern Standby, none on S3 or on AC power), and `powercfg /requests` showing the reason during the transfer and nothing 5 seconds after it. The flag result is recorded in this decision's status line.

## D-48 Localization tooling after research

- Status: Accepted (2026-12-14). Amends D-33. Source: `docs/research/R-6-localization-tooling.md`. Revised on 2026-12-14 (FU-14): the owner confirmed the installer languages (Q-34). Amended by D-57 (2026-12-14): the effective language reaches the frontend in the start URL instead of through an IPC call.
- Decision:
  - Angular: `@angular/localize` with runtime loading and one build, at the same version as `@angular/core`. Startup order in `main.ts`: ask Rust for the effective language (the setting, or the system language through `sys-locale` and `fluent-langneg` when the setting is System), `import()` the translation file for `ru` or `uk` (none for `en`, the source language), call `loadTranslations`, `registerLocaleData` for that locale, set `lang` on the `html` element (so Inter's Cyrillic localized forms apply), then `bootstrapApplication` with `LOCALE_ID`. Translations apply once per message, so a language change saves the setting and reloads the WebView, as D-33 already says.
  - Accepted risk: runtime loading is described in the API documentation of `loadTranslations`, not in Angular's i18n guide. A frontend test runs the real startup path in Russian and checks a plural (1, 2, 5, 21) and a `select` message; it fails if a future Angular major changes the behavior. The fallback then is Angular's build-time output per locale, chosen by Rust at startup, with no change to application code.
  - Messages: every template message has a custom `@@` identifier and uses a whole-sentence ICU expression, so no message gets a generated numeric identifier. The translation files are the "simple JSON" format of `ng extract-i18n`; `ru.json` and `uk.json` are committed next to the frontend sources. The parity test compares the extracted English identifiers and placeholders with both files and fails on any numeric identifier.
  - Rust strings: `fluent-bundle` 0.16, `unic-langid` 0.9, `fluent-langneg` 0.14 and `sys-locale` 0.3, with `.ftl` files embedded through `include_str!`; no `fluent-templates`. The parity test parses the three files with `fluent-syntax` and compares message identifiers and variables. Fluent's Unicode isolation marks stay on (the default); WP-3.9 checks a notification with a Cyrillic file name on Windows, GNOME and KDE, and turns isolation off only if the marks show as visible characters.
  - Windows installers: the NSIS installer carries English, Russian and Ukrainian in one file (`languages`: English, Russian, Ukrainian, through the translations the Tauri bundler ships) and follows the Windows display language without a selector dialog. The MSI stays English only (`en-US`): the Tauri bundler would build one MSI per language, and the MSI serves silent and managed installs where the installer text is not shown. Confirmed by the owner (Q-34). The installed app is the same and follows its own language setting.
  - Android: `generateLocaleConfig = true` in the `androidResources` block of the `app` module and `unqualifiedResLocale=en-US` in `app/src/main/res/resources.properties`; one setting covers both flavors. WP-0.3, or the first work package that adds strings, inspects the merged manifests of both flavors. The generated locale list must contain exactly `en-US`, `ru` and `uk`. Because the list is computed from the resources of the app and all its libraries, the build restricts packaged resource locales to these three (verify the AGP 9 name of that setting). If the generated list still contains other locales, the generation is turned off and a written `locales_config.xml` is checked by a test against the folders of `android/localization`.
  - Fonts: Inter 4.1 and JetBrains Mono 2.304 contain every Russian and Ukrainian letter, including ґ, є, і, ї, the apostrophe U+02BC, №, « and ». No fallback font is needed.
- Android: the per-app language setting appears from API 33; on API 19 to 32 the `android:localeConfig` attribute has no effect and the app follows the system language. `values-ru` and `values-uk` work on every level from API 19 to API 37.
- Alternatives considered: build-time translation per locale (three copies of the frontend; kept as the fallback). Three MSI files (three more release artifacts for installer text that managed installs do not show). Turning Fluent isolation off up front (untested benefit, and the marks protect the layout of names written right to left).
- Consequences: WP-0.4b or the first frontend UI work package sets up the startup order and the parity test; WP-0.3 verifies the locale configuration; WP-8.4 configures the installers. The researcher adds `@angular/localize` and the Fluent crates to VERSION_BASELINE.md.

## D-49 IPC contract: optional fields, coverage of the generated file, one integer limit

- Status: Accepted (2026-12-14). Amends D-43. Source: the WP-0.4a review. Revised on 2026-12-14 after the WP-0.4d review (3ed35c0): the export shape of `Option` fields was established, and the guards and their limits are recorded. The rule that Rust never sends `null` is unchanged. Amended by D-62 (2026-12-15): every string field that the WebView sends is untrusted; free text is bounded and cleaned on receipt by a newtype in `wdt-ipc-contract`, and fields with a format are validated.
- Context: specta exports an optional field as `field?: T | null`, while the wire rule in CROSS_LANGUAGE_NETWORKING.md is "omitted, never null". The style gate excludes `**/generated/**`, so it never reads `ipc-contract.ts`, although D-43 said the file "needs no style gate exclusion". `wdt-ipc-contract` needs the same 2^53 − 1 limit as the protocol.
- Decision:
  - Optional fields over IPC follow the wire rule: Rust never sends `null`. Every named `Option` field in `wdt-ipc-contract` carries `#[serde(default, skip_serializing_if = "Option::is_none")]`, in one attribute or several. `Option` never encodes three states; a type that needs "cleared" as a value uses an explicit enum.
  - `Option` appears only as the direct type of a named field. Not allowed in `wdt-ipc-contract`:
    - an `Option` in a tuple position (a field of a tuple struct or a tuple variant), because a position cannot be omitted;
    - an `Option` nested in another type, such as `Option<Option<T>>` or `Vec<Option<T>>`, because the inner absent value would be written as `null`;
    - a type alias that contains an `Option`, because it would hide the `Option` from the field check.
  - Export shape: under the unified format of `specta-serde` 0.0.16, every `Option` field exports as `field?: T | null`, whatever its serde attributes. The generated file therefore cannot show whether Rust omits an absent value. Omission is enforced in the Rust sources instead, by `tests/optional_field_guard.rs`: it parses every source file of the crate and fails on a named `Option` field without both serde options, and on every position forbidden above.
  - The generated TypeScript type `field?: T | null` is accepted as generated. Nobody narrows it by hand or with per-field specta attributes. The frontend omits absent fields when it builds a request and never writes `null`; it reads optional fields with `??` and `?.`, which treat `undefined` and `null` alike. Rust's serde reads a stray `null` as absent, so a mistake on either side changes no behavior.
  - Required nullable types: a property or type alias typed `T | null` without the `?` marker comes only from an `f32` or `f64` field or from a type override. `tests/nullable_property_guard.rs` rejects both by failing on any such declaration in the committed and in the freshly regenerated file. IPC types therefore carry no floating-point fields and no type override that exports `null`; rates and sizes are integers (`SafeUnsignedInteger`).
  - Names: every name in the generated file comes from a Rust identifier in `wdt-ipc-contract` (type names, field names through `rename_all` and `rename_all_fields`, variant names), which the style gate checks. So no `rename` attribute of any kind is used on fields, variants or containers: `serde` or `specta` `rename`, `rename` with serialize and deserialize directions, and any of these inside `cfg_attr`. Container-level `rename_all` and `rename_all_fields` are allowed. `tests/rename_attribute_guard.rs` enforces this.
  - Container-level `tag` and `content` values, such as `tag = "type"`, are exempt from the rule that names come from identifiers. They are wire names in string literals that the style gate cannot read; they follow CROSS_LANGUAGE_NETWORKING.md section 3 (the `type` discriminator) and are checked in review.
  - Style gate coverage: the generated file stays excluded through the general `**/generated/**` pattern. This replaces D-43's sentence "The generated file needs no style gate exclusion." Its rules are enforced at their source: no comments by the comment guard in `tests/typescript_bindings.rs`, which also holds the regeneration test, and names by the style gate on `wdt-ipc-contract` together with the rename guard. No gate change is needed.
  - Limit of the guards: they read only the sources of `wdt-ipc-contract`, so they cannot see `Option` fields of types declared in other crates. This is acceptable because D-43 forbids such types from crossing IPC: every IPC type is declared in `wdt-ipc-contract`. The one type it uses from another crate, `SafeJsonInteger`, is an integer without fields.
  - One integer limit: `wdt-ipc-contract` depends on `wdt-protocol` for `SafeJsonInteger`, the range-checked integer whose bound is `ProtocolLimits::MAXIMUM_JSON_INTEGER` (2^53 − 1). The IPC newtype `SafeUnsignedInteger` wraps it and is typed `number` in TypeScript, so IPC and the wire share one limit and one check. The dependency goes one way: `wdt-protocol` never depends on specta or on `wdt-ipc-contract`, and wire types still never cross IPC directly.
  - Each type with an optional field also has a serialization test showing that an absent value is omitted.
  - The regeneration test compares bytes, so the repository's `.gitattributes` keeps the generated file at LF line endings on every runner (WP-0.5).
- Android: not affected (API 19 and API 37 unchanged).
- Alternatives considered: narrowing the TypeScript type to `field?: T` through specta field attributes (noise on every optional field, on a release-candidate API) or by rewriting the generated text (a transform the regeneration test would have to repeat). Removing the generated folder from the gate's exclusions for this one file (a lane E change that repeats checks the sources already get). Detecting omission from the generated file (impossible: the unified format exports every `Option` field the same way).
- Consequences: WP-0.4d added the nullable, optional field and rename guards (3ed35c0). CROSS_LANGUAGE_NETWORKING.md section 3 states that the IPC JSON follows the same rules for names, optionals and numbers. WP-0.4b follows the frontend reading rule. A new IPC field that needs a fraction uses an integer in a smaller unit.

## D-50 Event streams report lag instead of dropping events

- Status: Accepted (2026-12-14). Amends D-11. Source: the WP-0.4a review and `docs/knowledge/LESSONS_LEARNED.md`.
- Context: D-11 built events on tokio `broadcast` and Kotlin `SharedFlow` without saying what happens when a subscriber falls behind. tokio reports `Lagged(n)`; mapping it to the end of the stream or skipping it can make a terminal event vanish silently. The Kotlin `EventStream` of WP-0.3 uses one `MutableSharedFlow` for every event type with the default `SUSPEND` overflow, so one slow collector stalls every publisher of every type; with `DROP_OLDEST` it would drop silently instead.
- Decision, the same in Kotlin and Rust:
  - State and events stay apart as in D-11. State streams (`StateFlow` in Kotlin, `ObservableState` on tokio `watch` in Rust) always deliver the latest value and have no lag.
  - Event streams keep one bounded buffer per concrete event type, 64 events per type by default, set at construction. A burst of one type never evicts events of another type.
  - `publish(event)` never waits and never fails because of a subscriber. It returns the number of subscribers registered for that type at that moment; with none, the event is discarded and the result is 0. In Kotlin `publish` is no longer a `suspend` function.
  - A subscriber receives every event of its type published after it registered, in publish order. When it falls more than the buffer capacity behind, its next item is a lag notice with the exact number of events it missed, followed by the oldest event still buffered. Lag never ends the stream.
  - Rust: `subscribe::<SpecificEvent>()` returns a `Stream` of `Result<Arc<SpecificEvent>, EventStreamLagged>`, with `EventStreamLagged { skipped_event_count: u64 }`. The subscriber is registered when `subscribe` returns.
  - Kotlin: `subscribe<SpecificEvent>()` returns `Flow<EventStreamOutcome<SpecificEvent>>`. `EventStreamOutcome` is a sealed interface with `ReceivedEvent(event)` and `EventStreamLagged(skippedEventCount: Long)`. The subscriber is registered when collection starts. A subscription names a concrete event class; subscribing to an interface, an abstract class or a sealed parent fails immediately. `MutableSharedFlow` alone cannot meet this contract (it either suspends publishers or drops silently), so the implementation numbers the events of each type and lets every subscriber compare the numbers it receives with the one it expects.
  - Consumers handle lag explicitly in their operator chain. A consumer that must not miss an event, such as a terminal transfer event that updates a view or a notification, re-reads the current state from the owning state holder on lag. A consumer for which a lost event is harmless, such as progress ticks, skips the lag item explicitly. A forwarder across a boundary (the Tauri bridge to the frontend, the Android service to the UI) logs the lag with its count and sends the current state. Transfer state, the journal and trust live in state holders and persistence (D-25), so lag can lose a notification but never data.
  - Shared behavior tests, written in both languages: events reach only subscribers of their type; operators chain on the subscribed stream; publishing without subscribers returns 0; with capacity 4, a registered subscriber that does not consume and 6 published events, the first item is a lag notice of 2 followed by events 2 to 5 in order; with capacity 4, a burst of 64 events of one type does not evict a buffered event of another type.
- Android: `core/eventstream` is pure Kotlin on coroutines, with no Android API, so it behaves the same on API 19 and API 37.
- Alternatives considered: unbounded buffers (memory grows without limit behind a stuck subscriber at progress-event rates). Backpressure, where the publisher waits (a slow UI subscriber would stall the transfer engine, against D-25). Dropping silently (terminal events vanish). Ending the stream on lag (every consumer would need resubscribe logic and could still miss the events in between).
- Consequences: the Rust `wdt-eventstream` from WP-0.4a already has this shape. The Kotlin `core/eventstream` changes: `publish` stops suspending, buffers are per type, and lag is reported. This is done in WP-0.3 if it is still open, otherwise in a follow-up of the Android lane. The observer examples in CODING_STYLE.md section 5 need the new shape (proposed to the orchestrator). ARCHITECTURE.md rows for both modules name the contract.

## D-51 Two JDK roles: JDK 21 runs the build, JDK 17 compiles and runs the code

- Status: Accepted (2026-12-14). Amends D-39 ("JDK 17 everywhere"). Source: the WP-0.3 engineer report (`docs/plan/reviews/WP-0.3.md`). The "API 19 guard for `core/*`" point is superseded by D-56 (2026-12-14): the `com.android.lint` plugin does not report `NewApi` in a JVM module, because such a module has no minSdk.
- Context: the Metro Gradle plugin 1.6.1 is compiled to Java 21 bytecode, so a Gradle daemon on JDK 17 cannot load it. Metro moves together with Kotlin (D-39, risk R11), so an older Metro is not an option for Kotlin 2.5.0.
- Decision:
  - Build JVM: JDK 21 runs the Gradle daemon and compiles `build-logic`. It is fixed in `android/gradle/gradle-daemon-jvm.properties` (Gradle's daemon JVM criteria, `toolchainVersion=21`), so every machine runs the same daemon JVM whatever JDK starts the wrapper. Compatibility pin (D-38): the lowest JDK that loads every build plugin, inside Gradle 9.8.1's supported range. Exit condition: a build plugin needs a newer JDK, or AGP names a newer default.
  - Code JVM: JDK 17 stays the toolchain of every module that produces shipped or test code: the Android modules, `core/*`, `core/jvm-peer` and `core/interop-tests`, with Java source and target 17 and Kotlin `jvmTarget` 17, as D-39 decided. Unit tests run on the JDK 17 toolchain launcher, and the interop suite and the transfer lab start `jvm-peer` on JDK 17, so JVM code runs on the class library it was compiled against.
  - CI installs JDK 21 and JDK 17 from one vendor and turns toolchain auto-download off (`org.gradle.java.installations.auto-download=false`), so a missing JDK fails the build instead of fetching another one. Developer machines may let Gradle provision both through the foojay resolver, as WP-0.3 did. The release build and the F-Droid recipe use the same two JDK versions; the reproducible-build check of D-45 covers them.
  - API 19 guard for `core/*`: compiling against the JDK 17 class library lets a plain JVM module call a Java API that Android 4.4 lacks, and tests on JDK 17 do not notice. `wdt.kotlin-jvm-module` therefore applies the `com.android.lint` plugin, so that the app's lint (`checkDependencies = true`) reports `NewApi` in `core/*` against the legacy minSdk 19 (verify in the WP-0.3 review: a deliberate `java.time` call in a `core/*` module must fail `lint`). If lint cannot see `core/*` this way, the architect chooses another check before Phase 1 code lands.
- Android: the bytecode that reaches API 19 and API 37 devices comes from the JDK 17 toolchain at target 17, proven on the API 19 emulator in WP-0.3. The daemon JDK never reaches a device.
- Alternatives considered: JDK 17 for the daemon with an older Metro (breaks the Kotlin and Metro pairing). JDK 21 everywhere with bytecode target 21 (no gain, and it gives up the target proven on API 19). JDK 25 for the daemon (newest LTS, but no build plugin needs it and AGP documents only 17).
- Consequences: VERSION_BASELINE.md splits the JDK row into the daemon (21) and the toolchain (17). WP-0.5 installs both JDKs in CI. The WP-0.3 review checks the lint coverage of `core/*`. The commands in CLAUDE.md do not change, because the wrapper finds the daemon JVM.

## D-52 compileSdk 37.1

- Status: Accepted (2026-12-14). Amends D-39 (compileSdk 37). Source: the WP-0.3 engineer report.
- Context: Compose UI 1.13.1, the latest stable and the modern flavor's UI toolkit, requires compileSdk 37.1, a minor API level of Android 17.
- Decision:
  - compileSdk 37.1 for every Android module of both flavors, set once in the `wdt.android-common` convention plugin as `release(37) { minorApiLevel = 1 }`. One value for both flavors, as D-03 requires.
  - targetSdk stays 37. Behavior changes follow the major level, so nothing in the platform matrix changes.
  - WP-0.3 proved the build with AGP 9.5.3 and Build-Tools 36.0.0.
  - No WDT code calls an API added in 37.1. If one is ever needed, a new decision sets how its availability is checked at runtime.
  - Every build machine, CI and the F-Droid build server need the SDK platform `android-37.1`.
- Android: compileSdk has no effect at runtime. The legacy APK on API 19 and the modern APK on API 37 behave according to their minSdk and targetSdk 37. The legacy pins compile against 37.1 as they did against 37.
- Alternatives considered: an older Compose UI that compiles against 37 (a deviation from the latest stable with no runtime benefit, D-38). A different compileSdk per flavor (against D-03).
- Consequences: VERSION_BASELINE.md updates the compileSdk row. WP-0.5 installs the 37.1 platform. The F-Droid recipe draft in WP-8.4 lists it.

## D-53 Kotlin package base `com.revik.wdt`

- Status: Accepted (2026-12-14). Revised on 2026-12-14 (FU-14): the owner confirmed `com.revik.wdt` as final (Q-35), so no rename follows.
- Context: Kotlin packages were meant to follow the application ID `com.revik_o.wdt` (D-01, D-04). ktlint's `package-name` rule rejects the underscore, and CLAUDE.md forbids disabling a lint rule to make a build pass. Android has allowed the namespace to differ from the application ID since AGP 7.
- Decision:
  - The Kotlin package base is `com.revik.wdt`. Every module uses `com.revik.wdt.<module>`, for example `com.revik.wdt.eventstream` or `com.revik.wdt.app`. Its Android `namespace`, and with it the R class, uses the same package.
  - The application ID stays `com.revik_o.wdt` in both flavors (D-04, owner answer Q-02). Stores, updates, the Android user data folder and the trust identity depend only on the application ID.
  - Package names are fixed from the first public APK on. The system knows the app's components by class name: activities, services, receivers, the Quick Settings tile and shortcut targets. A later package rename would remove a user's added tile and pinned shortcuts.
- Android: identical on API 19 and API 37; the package name appears only in class names and stack traces.
- Alternatives considered: `com.reviko.wdt` (keeps every letter of the application ID and only drops the underscore; equally valid, offered to the owner and not chosen in Q-35). Keeping `com.revik_o.wdt` and switching the ktlint rule off (forbidden by CLAUDE.md). `io.github.<owner>.wdt` (ties the code to the hosting service).
- Consequences: ARCHITECTURE.md section 2 names the package base. The skeleton modules keep their packages; no rename is planned.

## D-54 Name forms that the tools or the platform require

- Status: Accepted (2026-12-14). Clarifies CLAUDE.md rule 2 and CODING_STYLE.md section 3. Source: the WP-0.3 engineer report.
- Context: ktlint 2.0.0 requires SCREAMING_SNAKE_CASE for Kotlin `const val`, and rustc's `non_upper_case_globals` lint does the same for Rust constants. CODING_STYLE.md and CLAUDE.md give `MAX_STREAMS` as a forbidden example, which reads as a ban on the form, while the rule is about full words. Separately, Kotlin test names in backticks contain spaces. DEX files below format 040 (Android 11, API 30) do not allow spaces in method names, and both flavors have a minSdk below 30, so instrumented tests cannot use such names.
- Decision:
  - Constants: Kotlin `const val` and Rust `const` and `static` items are written in SCREAMING_SNAKE_CASE with full words: `MAXIMUM_PARALLEL_STREAMS`, never `MAX_STREAMS`. The style gate splits these names into words and checks each one (`MAX_STREAMS` is reported for `max`). Named constants are preferred over unexplained literals; there is no reason to avoid them. TypeScript constants use camelCase with full words, as Angular's style guide does: `maximumParallelStreams`.
  - Test names: JVM tests (Kotlin `src/test`, including Robolectric tests) keep sentence names in backticks. Instrumented tests (`src/androidTest`, `src/androidTestLegacy`, `src/androidTestModern`) use camelCase sentence names, for example `generatedLocaleConfigurationListsExactlyEnglishRussianAndUkrainian`. The same applies to any Kotlin name compiled into an APK. Rust and TypeScript test names are unchanged.
- Android: the DEX rule applies to both flavors (minSdk 19 and 24), so instrumented tests use the camelCase form on API 19 and on API 37 alike.
- Alternatives considered: turning off ktlint's constant naming rule (forbidden by CLAUDE.md). Avoiding constants (hides values in literals). Backtick names only in modern instrumented tests (minSdk 24 is below 30 too).
- Consequences: wording changes to CODING_STYLE.md section 3 and to CLAUDE.md rule 2, proposed to the orchestrator. No code change: WP-0.3 already follows both rules.

## D-55 Legacy multidex: single dex as the exit before AGP drops it

- Status: Accepted (2026-12-14). Supersedes the multidex point of D-42. Risk recorded for MASTER_PLAN.md (proposed R20). Source: the WP-0.3 engineer report, which measured 44,858 method references in two dex files for the legacy debug APK. Revised on 2026-12-14 (FU-11): the report also said that AGP 9.4 deprecates legacy multidex and that AGP 11 removes it. No primary source confirms either claim. The AGP 9.4 and 9.5 release notes do not mention it, the AGP 9.4 DSL reference does not mark `multiDexEnabled` as deprecated, and AGP 9.5.3 ships the legacy multidex tasks without deprecation text (VERSION_BASELINE.md, multidex note). The plan below is version-neutral and stays unverified as to timing until a release note names the version.
- Context: on API 19 and 20 an app with more than one dex file needs the `androidx.multidex` library (legacy multidex). It is the only path in the build that exists solely for API 19 and 20, so a future AGP version may drop it; no AGP version is known to do so. If one does, the legacy flavor could not build on a current AGP. Both flavors share one Gradle build, so AGP cannot be pinned for the legacy flavor alone.
- Decision:
  - Target: every legacy APK fits into one dex file: release, debug and the instrumented test APK. Releases already shrink with R8.
  - Now: legacy multidex stays while AGP supports it. CI reports the method references of each legacy APK, and fails when the legacy release APK has more than one dex file.
  - Exit, done before adopting an AGP version that drops legacy multidex: legacy debug and test builds also shrink with R8 (no obfuscation, keep rules for what the instrumented tests use) until they fit one dex. Then `multiDexEnabled`, the keep file and `androidx.multidex` are removed from the legacy flavor. BouncyCastle (D-42) is the largest expected addition; R8 keeps only the classes in use.
  - If even shrunk builds do not fit one dex, the project stays on the last AGP that supports legacy multidex. That would hold back the modern flavor too, which no pin kind in D-38 allows, so the owner chooses then between that and raising the legacy minSdk to 21, which drops Android 4.4.
- Android: API 19 and 20 are the only levels that need legacy multidex; API 21 and later load several dex files natively. A single-dex legacy APK runs on API 19 without `MultiDexApplication`. The API 19 instrumented tests run on the shrunk build after the exit.
- Alternatives considered: pinning an older AGP for the legacy flavor alone (impossible in a shared Gradle build without splitting the project). Raising the legacy minSdk to 21 now (drops KitKat, against D-02). Keeping multidex until it breaks (turns a known risk into a blocker at a dependency refresh).
- Consequences: WP-0.5 adds the dex count report and the release check. Each dependency refresh reads the AGP release notes for legacy multidex; the refresh before adopting an AGP version that drops it carries the exit. ANDROID_PLATFORM_MATRIX.md "Build" states the rule. VERSION_BASELINE.md keeps `androidx.multidex` 2.0.1 until the exit.

## D-56 API 19 check for pure Kotlin modules: Animal Sniffer signatures

- Status: Accepted (2026-12-14). Supersedes the "API 19 guard for `core/*`" point of D-51. Source: WP-0.3b findings in `docs/plan/reviews/WP-0.3.md`. Tool and signature versions wait for a `wdt-researcher` check (listed below). Revised on 2026-12-14 (FU-13): the three Kotlin JVM conventions are named, and the dependency rule for unshipped modules is stricter than first written. No shipped module may depend on an unshipped one in any configuration, tests included, rather than only "no Android module may depend on them". The orchestrator and the reviewer accepted the stricter rule, enforced by `wdt.module-boundaries` in WP-0.3b.
- Context: `core/*` and `presentation` are plain Kotlin JVM modules compiled against the JDK 17 class library, and their code runs on Android 4.4. A call to a Java API that API 19 lacks, such as `java.time.Instant.now()`, compiles, passes the JVM tests and fails only on the device. D-51 tried Android lint's `NewApi` through the `com.android.lint` plugin. The engineer proved that it does not work. A deliberate `java.time.Instant.now()` in `core/protocol` passed lint, both alone and through `:app:lintLegacyDebug` with `checkDependencies`, while the same call in the Android library `platform` failed with `NewApi`. A JVM module has no manifest, and the AGP 9.5.3 `Lint` DSL offers no minSdk for it.
- Decision:
  - Tool: the Gradle plugin `ru.vyarus.animalsniffer`, which runs Codehaus Animal Sniffer (`org.codehaus.mojo:animal-sniffer`). It reads the compiled classes of the main source set and reports every reference to a class, method or field that the Android API 19 signature does not contain.
  - Signature: the Android API level 19 platform signature, with no core library desugaring variant, because WDT does not use `desugar_jdk_libs` (D-44). The researcher picks the artifact (candidates below).
  - Scope and conventions: three convention plugins build the Kotlin JVM modules.
    - `wdt.kotlin-jvm-base` holds what every Kotlin JVM module shares (toolchain 17, target 17, test setup, static analysis).
    - `wdt.kotlin-jvm-module` adds this check. It is used by every shipped Kotlin JVM module, which today means `core/*` except the three below, plus `presentation`; each checks its main classes. Test classes are not checked, because they run only on the JVM.
    - `wdt.kotlin-jvm-unshipped-module` adds no check. It is used by the modules that never ship: `core/jvm-peer`, `core/interop-tests` and `core/simulation`.
    Android library modules keep Android lint's `NewApi`, which works there.
  - Module boundary: a module without the `wdt.kotlin-jvm-unshipped-module` convention never depends on a module with it, in any configuration. This includes `testImplementation`, `testFixtures` and the `androidTest` configurations. Unshipped modules may depend on shipped ones. The root build plugin `wdt.module-boundaries` checks every declared project dependency and fails Gradle configuration on a violation. The stricter rule is simpler to check than "no Android module", and it keeps the tests of a shipped module independent of the JVM-only tooling.
  - Consequence for the reliability simulation (WP-1.7, WP-1.11): tests that use `core/simulation` live in an unshipped module, never in a shipped module's `src/test`. They go in `core/simulation`'s own test source set, or in a dedicated unshipped test module once they outgrow it. Shared reliability scenario vectors that drive a state machine through its ports without the simulation may stay in the shipped module's tests. Rust is unaffected: `wdt-simulation` is a dev-dependency, which Cargo never ships.
  - Allowed references outside the signature, and nothing else:
    - classes of the module's own dependencies: the Kotlin standard library, kotlinx libraries, BouncyCastle (D-42) and other WDT modules. This uses the plugin's classpath handling if it has one, otherwise an ignore list of these package prefixes;
    - the `java.lang.invoke` bootstrap references that Kotlin emits for lambdas and string templates at target 17. D8 desugars them for minSdk 19, as the WP-0.3 bytecode proof on the API 19 emulator showed. WP-0.3b lists the exact classes the check reports for the existing proof code.
    The ignore list lives in one place in `build-logic`, and each entry is listed in the WP-0.3b report with its reason.
  - Failure: the plugin's main task (`animalsnifferMain`, verify the name) fails the build on any violation, with failures never ignored. It runs in the Android static checks command, which becomes `./gradlew lint detekt ktlintCheck animalsnifferMain`, and also as part of `check`.
  - The guard is itself tested, so it cannot silently stop working as the lint attempt did. A Gradle TestKit test in `build-logic` builds a throwaway module with `wdt.kotlin-jvm-module` and a `java.time.Instant.now()` call, and expects the check to fail with a message that names `java.time.Instant`. A second run without the call expects success. The test runs with `./gradlew test`.
  - Limit: the check covers WDT's own bytecode, not the inside of dependency JARs. Those remain covered by the API 19 instrumented tests, the legacy platform pins (D-38) and, for BouncyCastle, the class check of D-42.
- Android: the check stands for API 19, the lowest level both flavors run on (legacy minSdk 19). The modern flavor (minSdk 24) runs the same modules, so passing at API 19 covers it. On API 37 nothing changes.
- Alternatives considered:
  - Android lint through `com.android.lint` (D-51): proven not to report `NewApi` in JVM modules.
  - Converting `core/*` and `presentation` to Android libraries: lint would work, but `core/jvm-peer` and `core/interop-tests` run these modules as plain JVM JARs (D-26). Android libraries publish AARs that a JVM application cannot consume, and every core build would need AGP. Rejected.
  - Lint through the app by another mechanism: the app-level run with `checkDependencies` was part of the failed proof, and no documented setting gives a JVM module a minSdk.
  - D8 or R8 with `--min-api 19`: they desugar language features but do not report calls to missing library APIs, because they compile against the compileSdk `android.jar`, which contains `java.time`.
  - Running every core test on the API 19 emulator: slow, needs an emulator on every push, and proves only the paths the tests happen to execute.
  - Compiling `core/*` against the API 19 `android.jar` instead of the JDK class library: it turns violations into compile errors, but it puts `android.*` on the classpath of modules that must never use it, and it is an unusual setup.
- Consequences: WP-0.3b adds the plugin, the signature, the conventions and the TestKit test. Its acceptance: the probe `java.time.Instant.now()` in a `core/*` module, and in `presentation`, fails `animalsnifferMain` with a message that names `java.time.Instant`; the build passes once the probe is removed; the TestKit test passes. The CLAUDE.md static checks command gains `animalsnifferMain` (proposed to the orchestrator). VERSION_BASELINE.md gains rows for the plugin, Animal Sniffer and the signature.

## D-57 Desktop cold start: the splash is drawn inside the main window

- Status: Accepted (2026-12-14), owner request OR-2. Amends D-48: the effective language reaches the frontend in the start URL instead of through an IPC call. Budgets: `docs/architecture/PERFORMANCE.md` section 3 (D-58). Revised on 2026-12-14 (FU-21): the Tauri, WebKitGTK and WebView2 facts come from `docs/research/DESKTOP_STARTUP.md`. Tauri 2.13.1 and WebKitGTK 2.54.3 were measured on Linux under X11. Windows and WebView2 are known from source and documentation only, and native Wayland was not run. Points 2, 4, 5, 6, 7 and 11 changed, and the owner's answer Q-36 sets the splash artwork. WP-0.4c, WP-0.4f and WP-0.4e measure what is still open. Amended on 2026-12-15 after the WP-0.4c reviews: D-59 places the clock of point 11 in `wdt-platform-clock`; D-61 adds who writes the window geometry that point 2 reads, and the monitor check before it is used; D-62 adds the WebView boundary rules (cleaned IPC text, navigation, no development mode in release builds, the single instance hand-over); point 10 is split between WP-0.4c and WP-3.2 (note under point 10).
- Context: The owner wants a faster desktop cold start: "I want the splash screen in the same one window where we will draw the main UI. No small temporary window. We can draw the splash screen and do everything behind until the application is fully ready." Three things make a Tauri window look slow or broken at start. The window shows an empty page while the WebView starts. The default WebView background is white. And the Angular app draws nothing until it has loaded its bundle and its translations (D-48). The window is frameless (D-31), so its title bar, and with it every window control, exists only in HTML.
- Decision:
  1. One window. The main window is the only window at startup, in every build. No separate splash window exists.
  2. Rust work before the window. This is the critical path, and it does only what the first frame needs, in this order:
     1. Parse the command line.
     2. Run the single instance check. A second launch hands its arguments to the running app and exits before any window exists.
     3. Read the settings file once, for the language and the window geometry (position, size, maximized).
     4. Build Tauri with only the plugins that the first frame and the title bar need. Create the main window in code, not from `tauri.conf.json`, with the saved geometry, `decorations: false`, the canvas background color (point 4) and the start URL `index.html?language=<effective language>`. The effective language is the setting, or the system language through `sys-locale` and `fluent-langneg` when the setting is System (D-48). Tauri keeps the query string of an application URL, and its asset handler ignores the query when it looks up the file (measured on Linux; on Windows the same URL join applies, by source). The window is built in the `setup` hook. It is never built in a synchronous command or event handler, because the builder deadlocks there on Windows (documented).
     Nothing on this path waits for the network, D-Bus portals, the OS keyring, the transfer journal or a second file. The `setup` hook returns as soon as it has spawned the node start of point 3, so the event loop runs and the window appears.
  3. Rust work after the window. It runs on the tokio runtime while the WebView loads the page:
     - `wdt-node` composition: identity, trust store, journal scan of unfinished transfers, history;
     - listeners, discovery, the network monitor and sleep prevention;
     - the Fluent bundles and the tray icon;
     - the settings portal reads of D-46 (button layout, double-click action);
     - the file manager integration checks and the launch at sign-in state.
     When the node is ready, the backend readiness changes from `starting` to `ready`, or to `failed` with a stable error code. Commands that need the node wait for readiness instead of failing, so a call made early is only slower.
  4. Window background before the first WebView frame. The canvas color (`theme.dark.background.canvas`, D-34) is set with `WebviewWindowBuilder::background_color`, which sets both layers: the native window and the WebView.
     - Linux, measured on WebKitGTK under X11: the first frame in which the window exists already has the canvas color, and it stays until the page paints. Without the option, the window showed about 130 ms of dark grey and then white.
     - Windows, by source, not yet recorded: tao fills the client area with the color before the WebView2 controller exists, and wry hands the color to WebView2 as its default background, which WebView2 shows before a page renders. It is recorded on Windows 10 and 11 when a Windows machine is available (a Windows runner, or RD-W at H2).
     The color is opaque, because Windows ignores the alpha of the window layer. The code never calls `set_background_color(None)`, which resets the WebView to white. `index.html` declares `<meta name="color-scheme" content="dark">` and sets the same color on `html` and `body`. Two tests keep the copies in step with `design/tokens.json`: a Rust unit test checks the Rust constant, and a frontend test checks the color in `index.html`.
  5. Window visibility. The window is created visible, with its final geometry already set, so it never moves or resizes after it appears. Window creation returns once the WebView and its web process exist, not when the page has loaded (about 105 to 120 ms in a debug build on the agent host). So the window is on screen with the canvas color before any page content.
     - Linux keeps this order: the recorded first frames show only the canvas color.
     - Windows keeps it until a recording shows otherwise. By source, tao shows the window before the WebView2 controller exists, so the color of the window layer is the first thing the user sees.
     Fallback order, for a platform whose recording shows anything in the window area other than the canvas color or the splash (white, black or garbage): create the window hidden, and show it at `PageLoadEvent::Started` or after 1,000 ms, whichever comes first. `Started` means that the page content begins to arrive (WebKitGTK `Committed`, WebView2 `ContentLoading`), not that the navigation began. A page that never answers never sends it, and the timer covers that case. A status note on this decision records the order per platform.
  6. Static splash in `index.html`. The splash is plain HTML inside `index.html`: one inline `<style>` element and inline SVG. Its first frame needs no further request: no font, image or script. It has two parts:
     - A title bar strip with the height and background of the Angular title bar, marked `data-tauri-drag-region="deep"`. From the first frame the window can be moved, and maximized by a double click. Tauri's drag handler is an initialization script that the WebView runs when the document is created, before any page script, so it works on a page without scripts (measured on Linux under X11; WebView2 documents the same order for initialization scripts). The strip is otherwise empty.
     - The splash body: the logo mark and the product name "Wireless Data Transmission", centered on the canvas. The name is not translated (D-27). There is no other text, no progress bar and no animation, so the splash needs no translation and no reduced-motion handling. This is the owner's choice (Q-36): there is no separate splash design, and the design reviewer checks the splash against the title bar lockup.
     The splash is a sibling of `<wdt-application-root>`, not its child, so Angular's bootstrap does not remove it.
     Content security policy. The release build keeps the strict policy without `unsafe-inline`. Tauri's `dangerousDisableAssetCspModification` stays off, so Tauri completes the policy. At build time Tauri puts a nonce placeholder (`__TAURI_STYLE_NONCE__`) on every `<style>` element of an HTML asset. On every response it replaces the placeholder with a random nonce and adds that nonce to `style-src`. It adds the hashes of inline scripts and of script files to `script-src`. It computes no hashes of style contents. Measured consequences:
     - An inline `<style>` element passes, and so does inline SVG with presentation attributes such as `fill`.
     - A `style` attribute is blocked, on HTML and SVG elements alike. `index.html` and the component templates therefore contain no `style` attribute, and a frontend test checks `index.html`.
     - Angular's critical CSS inlining, which is on by default, passes: its inline style gets the nonce and its small inline script a hash.
     - Tauri does not rewrite pages from the Angular development server, so the development build uses a policy without the nonce.
     - Angular's own `autoCsp` option is not used, because a second source of policy would conflict with Tauri's.
     The external stylesheet that the first version of this point kept in reserve is not needed.
     Drag regions and permissions:
     - A bare `data-tauri-drag-region` reacts only to a press directly on that element, not on its children; `deep` covers the whole subtree. Buttons, links, form fields, elements with a `tabindex` other than -1 and elements with an interactive ARIA role stop the drag unless they carry the attribute themselves. So the Angular title bar puts `deep` on its container, and its buttons and search field need nothing extra.
     - The main window's capability grants `core:window:allow-start-dragging`. `core:window:default` does not contain it, and without it a drag does nothing (measured). The double-click maximize of the drag handler needs `core:window:allow-internal-toggle-maximize`, which the default set contains.
     - Tauri's handler always toggles maximize on a double click. During the splash this is accepted, also on GNOME with another `action-double-click-titlebar` value (D-46), because the Angular title bar replaces the strip within the DS3 budget. The Angular title bar runs the D-46 double-click action itself. Its `mousedown` handler takes a press whose `detail` is 2, runs the action and stops the event, so Tauri's handler on `document` does not toggle maximize as well. Single presses still reach Tauri's handler and start the move.
  7. Angular bootstraps behind the splash. `index.html` puts `ngCspNonce="__TAURI_STYLE_NONCE__"` on `<wdt-application-root>`. Tauri replaces the placeholder everywhere in the document with the nonce of that response, and Angular sets it on the `<style>` elements it creates for component styles. Without it the strict policy blocks every component style (measured). `main.ts` reads the language from the start URL. This amends D-48: there is no IPC call before bootstrap, and the browser fallbacks stay for the development build without Tauri. It then loads the translations for `ru` or `uk` and bootstraps. The first thing Angular renders is the real title bar inside the strip: the lockup and the window buttons, with every behavior of D-31 and D-46 (buttons, window menu, the Windows 11 snap layouts overlay). From then on the window can be minimized, maximized and closed, also during a long backend start. The search field and the visibility pill stay hidden until the main UI is ready. Alt+F4 closes the window at every moment, because the system handles it. A language change saves the setting and loads the start URL again with the new language.
  8. Lazy routes. Nearby, the first screen, is in the initial bundle. Transfers, transfer details, Clipboard, Devices and pairing, and Settings are lazy routes (`loadComponent`). They preload only after the main UI is interactive, so preloading does not compete with the startup.
  9. "Fully ready" means all three of these hold:
     - the backend readiness is `ready`;
     - Angular has bootstrapped and finished the initial navigation;
     - the shell and the Nearby screen have rendered with their first snapshots from the backend (own device, devices, transfers), even when those are empty.
     The shell renders only after backend readiness, so feature components never handle an unready backend. After the next render, the frontend removes the splash body with a 150 ms fade, or at once when the user prefers reduced motion. It then reports `mainInterfaceInteractive` to Rust.
  10. Failure and slowness. The splash never stays without a way out.
      - Backend readiness `failed`: Angular replaces the splash body with a localized startup failure view. It shows the reason and the actions "Open log folder", "Restart" (Tauri's app restart) and "Quit".
      - Backend still starting 3 seconds after Angular has bootstrapped: a localized line "Starting…" appears under the product name.
      - Frontend failure: when `main.ts` catches a bootstrap error, it reports the error to Rust. Rust then shows a native message dialog with Fluent strings and the actions "Open log folder" and "Quit". If Rust has received neither the bootstrap report nor a failure 20 seconds after it created the window, it shows the same dialog with a third action, "Wait".
      - Scope split (2026-12-15, WP-0.4c review). No log file exists before WP-3.2, so there is no folder to open. Until then the native dialog has English text from Rust constants and two actions: "Wait", offered only after the 20-second timeout, and "Quit". Closing the dialog without a choice counts as "Wait" where it is offered, otherwise as "Quit". "Quit" ends the process with a non-zero exit status. WP-3.2 adds the log file in Tauri's `app_log_dir` (D-60), the command that opens its folder, "Restart", the "Open log folder" action of the dialog and its Fluent strings. The Angular failure view of WP-0.4f has only its close action until then; its "Open log folder" and "Restart" buttons come with the WP-3.2 commands, in WP-3.3.
  11. Startup marks. The app records named marks on the system monotonic clock: `CLOCK_MONOTONIC` on Linux and `QueryPerformanceCounter` on Windows, read through the platform call. Rust `Instant` is not used here, because its value cannot be compared with a reading in another process. The measuring harness reads the same clock just before it starts the process.
      - Rust records `processEntered`, `settingsRead`, `windowCreated`, `pageLoadStarted` and `nodeReady`. `pageLoadStarted` is `PageLoadEvent::Started`, the moment the page content begins to arrive (point 5).
      - The frontend reports `translationsLoaded`, `applicationBootstrapped`, `titleBarRendered` and `mainInterfaceInteractive` over IPC, and Rust stamps each one on arrival.
      - The frontend also reports its first contentful paint. WebKitGTK 2.54 provides the paint timing entry (measured), and so does WebView2. The entry's time counts from the page's navigation start, not from process start. So the frontend sends two numbers: the entry's `startTime`, and `performance.now()` at the moment of sending. Rust places the paint at its arrival stamp minus the difference. The IPC delay can only make that time later, never earlier.
      - `main.ts` registers a listener for `securitypolicyviolation` before anything else and reports each violation to Rust with its directive and blocked resource. Rust logs it, and writes it to the trace as a `contentSecurityPolicyViolation` entry. A startup measurement whose trace has such an entry fails (PERFORMANCE.md section 3).
      The marks always stay in memory; there are a few dozen of them. They are written as JSON lines only when the environment variable `WDT_STARTUP_TRACE` names a file. The diagnostics bundle includes them. They never leave the device.
- Windows and Linux: the same design on both. The Linux facts were measured under X11. Windows with WebView2, and native Wayland, still need the first-frame recording, the drag check and the policy check. If Windows needs the fallback order of point 5, that is the only difference. The slowest case is WebView2's first start after an OS restart. The native window and its canvas background appear before the WebView is ready, so the user sees the window at once even then.
- Android: not affected; API 19 and API 37 are unchanged. The Android launch window uses the canvas color as its window background (PERFORMANCE.md, AS4).
- Alternatives considered:
  - A small splash window, then the main window: declined by the owner. It would also start a second WebView.
  - A hidden window that is shown only when the Angular app is ready: no flash, but nothing appears until the slowest part is done.
  - A splash drawn natively by Rust before the WebView exists: it cannot share pixels with the HTML splash without a second renderer. The background color gives the same first impression with no extra code.
  - The splash rendered by Angular: it would wait for the bundle and the translations, which are the delay that the splash hides.
  - The whole shell rendered before backend readiness, with a loading state in every component: more states to build and test, and little gain, because the shell shows backend data anyway.
  - Working window buttons in the static splash, driven by a small script: they would work about 200 ms earlier. The cost is a second copy of the window control logic outside Angular, built on Tauri internals. The drag region and Alt+F4 cover those milliseconds.
  - Double clicks left to Tauri's drag handler in the Angular title bar too (FU-21): less code, but it always toggles maximize and so ignores GNOME's double-click setting, against D-46.
- Consequences:
  - WP-0.4c implements the Rust side in the skeleton: points 1 to 5, the readiness state, the watchdog and the Rust marks of point 11, with a stand-in for the node that the skeleton does not have yet. WP-0.4f implements the frontend side: points 6 to 10 and the frontend reports of point 11, with the placeholder screen standing in for Nearby.
  - WP-0.4e (new) adds the measurement.
  - WP-3.1 builds the title bar so it renders before backend readiness.
  - WP-3.2 puts the node start behind the readiness state and adds the failure dialog and the 20-second watchdog.
  - WP-3.3 provides the Nearby first snapshot that ends the splash.
  - ARCHITECTURE.md sections 3 and 9 name the startup order. Windows 10 and 11 and native Wayland are recorded when a machine is available: a Windows runner, or RD-W and RD-L at H2. DESIGN_INVENTORY.md records the splash as decided by Q-36, not as a design gap.

## D-58 Performance budgets and profiling from the first build

- Status: Accepted (2026-12-14), owner request OR-1. The budget numbers in `docs/architecture/PERFORMANCE.md` are initial values, set before any measurement. The first baseline confirms or revises each of them once, by a status note on this decision that cites the measurements: WP-0.4e for desktop startup, WP-1.13 for throughput, WP-2.12 for Android and WP-3.10 for the desktop UI. Revised on 2026-12-14 (FU-21): the tool facts are checked (`docs/research/PROFILING_AND_CLOCKS.md`, `docs/research/DESKTOP_STARTUP.md`). The Android line below changed, because the platform `reportFullyDrawn` crashes an app on API 19. PERFORMANCE.md sections 3, 4, 6 and 8 follow the research.
  Status note (2026-12-15, WP-0.4e): first desktop startup baseline. The warm budgets DS1 to DS4 (200, 400, 700 and 1,000 ms) and DS5 (0 light frames) are confirmed unchanged. Data: `docs/testing/performance/desktop-startup-baseline.md` and `desktop-startup-baseline-recording.md`, release build of the skeleton on the agent host, Xephyr, software rendering, 20 warm runs; medians 114, 211, 242 and 433 ms, 90th percentiles 118, 217, 250 and 444 ms; 0 light frames in 5 recorded runs, largest light share 0.46%. The budgets are not tightened, because the skeleton lacks the work that WP-3.1 to WP-3.3 add to DS3 and DS4; the agent host re-measures after WP-3.3, and that run decides again. The cold budgets stay initial values: no cold run was possible, because dropping the page cache needs root (Q-22). The first cold run in CI or at H2 confirms or revises them. PERFORMANCE.md section 3 and section 10 carry the numbers. API 19 and API 37: not affected, desktop only.
- Context: The owner: "I want to be sure the desktop app and android app work as fast as possible. It's really important." The plan had one performance work package at the very end (WP-8.1), with three throughput targets. A slow design found at the end is expensive to fix, and without numbers "fast" cannot be checked. The KitKat phone is the slowest target (risk R1).
- Decision:
  1. Budgets are requirements. PERFORMANCE.md lists every budget with its start and end event, the tool, the place of measurement and the number. A budget missed on a reference device blocks the checkpoint or gate that measures it, like a failing test, unless a decision accepts the miss and gives its reason. A budget may be tightened at any time. It is loosened only by a status note on this decision, with data.
  2. Two kinds of check:
     - Trend checks run nightly in CI and on the emulators. They compare the median of a fixed number of samples with a committed baseline for the same runner class, and fail on a regression beyond the tolerance in PERFORMANCE.md. Shared runners and emulators are too noisy for absolute numbers, so trend checks never compare with the budgets.
     - Budget checks run on reference devices: the owner's devices at checkpoints H1, H2 and H4, with one command per device that writes a report, and the agent host for desktop numbers between checkpoints.
  3. One harness: `tools/performance-lab/`, written in Python like the transfer lab. It launches, samples, compares and reports for every measurement: desktop startup, throughput, micro-benchmarks, Android startup, frames and memory. Reports are JSON and Markdown. Baselines are committed next to the harness. Checkpoint and gate reports go to `docs/testing/performance/`.
  4. Each run takes its samples once. A failing performance check is investigated with its saved samples and is never rerun until it passes (CLAUDE.md). A baseline changes only in a commit that names the reason.
  5. Measurement starts early:
     - desktop startup marks in WP-0.4c (D-57) and their measurement in WP-0.4e;
     - the harness with throughput and micro-benchmarks in WP-1.13;
     - Android startup, frame and lock tracking in WP-2.12;
     - desktop UI tracking in WP-3.10.
     The final profiling and optimisation work packages, WP-8.1a to WP-8.1g, end with Gate P. They come before the soak, the final security review and the packaging, so those cover the optimised code.
  6. Design rules that keep the budgets reachable. Review enforces them, and tests do where one exists:
     - Progress for a UI is coalesced where it is produced: at most 10 updates per second per transfer over the desktop IPC and to Android screens, and at most 1 per second for Android notifications.
     - Android: no disk, network or IPC work on the main thread, and nothing in `Application.onCreate` beyond creating the dependency graph. StrictMode reports violations in debug builds of both flavors.
     - Payload buffers are reused: the transfer path allocates no buffer per chunk in either language. A test proves it: an allocation count on the JVM, and a counting allocator in the Rust tests.
     - Lists without a size limit are virtualized on every UI: devices, transfer entries, history and file manager folders.
     - The desktop frontend runs no timer and no animation while the window is hidden or minimized.
  7. Optimisations never weaken a guarantee. Every optimisation keeps the reliability suites green and the security properties intact, and changes no wire behavior. A change that would need any of that goes through a decision first, and through the security reviewer when it touches cryptography.
  8. Measurements stay local. No telemetry: every number is measured on the device and reported only in files that the owner or CI keeps.
- Android: where the hardware differs, API 19 and API 37 have separate budgets; the KitKat phone sets the legacy numbers. Where possible the measurement uses tools that exist on both levels: `am start -W`, `dumpsys gfxinfo`, `dumpsys meminfo` and `dumpsys batterystats`, whose API 19 output has less detail (PERFORMANCE.md section 6). Time to full display ends at the app's own startup marker, a fixed log line, on both flavors. The platform `Activity.reportFullyDrawn()` throws `SecurityException` on API 19, so the app calls only the guarded `ComponentActivity.reportFullyDrawn()` of `androidx.activity`. Macrobenchmark needs minSdk 24 and refuses emulators, so it measures the modern flavor on physical phones only. Perfetto system tracing needs API 28. The launch window uses the canvas color as its background in both flavors.
- Alternatives considered:
  - Optimisation only at the end (the previous WP-8.1): cheapest to plan, most expensive to fix.
  - Absolute budgets in CI: runner noise would fail them at random, and the reruns that follow are forbidden.
  - One harness per platform: sampling, statistics and reports written twice.
  - Hosted performance monitoring: forbidden, because WDT makes no network calls outside the local network.
- Consequences:
  - New document `docs/architecture/PERFORMANCE.md`.
  - New work packages WP-0.4e, WP-1.13, WP-2.12, WP-3.10 and WP-8.1a to WP-8.1g, plus Gate P. They replace WP-8.1.
  - Checkpoints H1, H2 and H4 gain a performance device report.
  - `tools/performance-lab/` needs an agent lane, which only the owner can add.
  - `wdt-cli` and `jvm-peer` gain a test-only raw TCP reference command.

## D-59 Platform clock calls: `wdt-platform-clock`, the only crate allowed `unsafe`

- Status: Accepted (2026-12-15). Amends D-35 point 2 (where the Rust uptime clock calls live, and which binding crates they use) and D-57 point 11 (where the startup mark clock lives). Source: the WP-0.4c engineer report and both round 1 reviews (`docs/plan/reviews/WP-0.4c.md`); the security reviewer found the WP-0.4c `unsafe` blocks sound. Revised on 2026-12-15 (WP-0.4c review round 2): the Linux test rule of point 7 is corrected, see the status note there.
- Context: The desktop workspace sets `unsafe_code = "forbid"` for every crate. D-57 point 11 reads `QueryPerformanceCounter` for the startup marks, and D-35 point 2 reads `QueryUnbiasedInterruptTime` for retention time. Every Win32 function in `windows` and `windows-sys` is an `unsafe fn`, so each call needs an `unsafe` block. On Linux, `rustix::time::clock_gettime(ClockId::Monotonic)` is a safe function. `forbid` cannot be lifted by an attribute, and Cargo 1.100.1 rejects a member that sets `[lints] workspace = true` and overrides one lint ("cannot override `workspace.lints` in `lints`", checked on the agent host on 2026-12-15). WP-0.4c therefore put the calls into a nested crate `desktop/src-tauri/monotonic-clock` with its own lint table. More Windows code will need `unsafe` later: the snap layouts overlay and the system menu of D-46, and the power request of D-47.
- Decision:
  1. Crate. `desktop/crates/wdt-platform-clock` (package `wdt-platform-clock`) reads the operating system clocks and does nothing else. It serves D-57 and D-35:
     - `SystemMonotonicClock`: `clock_gettime(CLOCK_MONOTONIC)` on Linux; `QueryPerformanceCounter` scaled by `QueryPerformanceFrequency` on Windows. The startup marks of D-57 point 11 use it. It is the clock the measuring harness reads in its own process.
     - `SystemUptimeClock`: `clock_gettime(CLOCK_MONOTONIC)` on Linux; `QueryUnbiasedInterruptTime` times 100 ns on Windows. Retention time of D-35 uses it. The work package that implements retention time adds it; WP-0.4c does not.
     - `ClockReadingError` for a failed or out-of-range reading.
     Both clocks have one method, `now_nanoseconds(&self) -> Result<u64, ClockReadingError>`: nanoseconds since the clock's unspecified origin, the unit carried by the name.
     The crate exports no trait and no test double. Each consumer owns its port and its doubles. `src-tauri` owns the clock trait of the startup marks and its manual clock for tests, and implements the trait for `SystemMonotonicClock`. `wdt-transfer` owns the `UptimeClock` trait of D-35 and implements it for `SystemUptimeClock`; `wdt-simulation` drives `UptimeClock` with virtual time. So the crate with relaxed lints holds no more code than the calls need.
  2. Bindings. Linux: `rustix` with feature `time`. Windows: `windows-sys` with the features of the calls (`Win32_System_Performance` now, `Win32_System_WindowsProgramming` for the uptime clock), not `windows`. `windows-sys` 0.101.0 is already in the lock file through other dependencies; `windows` 0.101.0 would add a second major version of `windows` beside the 0.62 that Tauri uses. Rule for later crates: plain Win32 functions through `windows-sys`; `windows` only where a crate needs COM or WinRT interfaces.
  3. Lint policy. The workspace keeps `unsafe_code = "forbid"`, and every other member keeps `[lints] workspace = true`. `wdt-platform-clock` has its own `[lints]` tables: the workspace tables copied unchanged, except `unsafe_code = "deny"`, plus `clippy::allow_attributes = "deny"` and `clippy::multiple_unsafe_ops_per_block = "deny"`. Each private function that contains an `unsafe` block carries `#[expect(unsafe_code)]`: never `allow`, never on a module or on the crate. An `expect` that no longer matches an `unsafe` block produces a warning, which the workspace clippy command with `-D warnings` turns into a failure (checked on the agent host).
  4. Guard tests in the crate's `tests/` folder, run by `cargo test --workspace`, keep the exception from drifting or spreading:
     - the crate's lint tables equal `[workspace.lints]` except for the three entries of point 3;
     - every other member listed in the workspace `members` has `[lints] workspace = true` and nothing else under `[lints]`.
     They parse the manifests with `toml`, a dev-dependency only, already in the lock file through Tauri.
  5. Review rule for `unsafe`:
     - Allowed: an `unsafe` block that holds exactly one call to a `windows-sys` function, whose pointer arguments point to locals of the same function, and whose return value is checked, inside a private function of a `cfg(target_os = "windows")` module.
     - Not allowed: `unsafe fn`, `unsafe impl`, `unsafe trait`, `extern` blocks, `static mut`, `transmute`, pointer arithmetic, and unsafe attributes such as `unsafe(no_mangle)`.
     - A safety argument cannot be a comment (CLAUDE.md rule 1), so `clippy::undocumented_unsafe_blocks` stays off. Instead each `unsafe` block has one row in the "Unsafe code" table of ARCHITECTURE.md section 3: crate, file and function, the call, its documented preconditions, and why they hold.
     - A work package that adds, changes or removes an `unsafe` block is tagged `security`. The security reviewer checks every row against the code.
  6. Further crates join the exception only through a status note on this decision that names the crate and its reason, together with the change to the guard test's list. Expected: `wdt-window-chrome` for the overlay window and the system menu (D-46; WP-0.S6, WP-3.2) and `wdt-sleep-prevention` for the power request (D-47; WP-3.2). Each keeps its own platform calls; there is no shared FFI crate.
  7. Tests:
     - Linux, in `cargo test --workspace`, for each clock: consecutive readings never decrease; across a 200 ms sleep the clock advances by at least 150 ms and less than 10 s; the reading, in seconds, is never more than one second above the first field of `/proc/uptime` read right after it. That last check is an upper bound only (status note below).
     - Windows, on the Windows runner of WP-0.5: consecutive readings never decrease; across a 200 ms sleep each clock advances by at least 150 ms and less than 10 s.
     - Until that runner exists, the Windows module is checked on the Linux host with `cargo clippy -p wdt-platform-clock --target x86_64-pc-windows-msvc --all-targets -- -D warnings`, where the target can be installed.
     Status note (2026-12-15, WP-0.4c review round 2): the first version of this point required the Linux reading to agree with `/proc/uptime` within one second. That fails on every machine that has been suspended since boot. `/proc/uptime` reads `CLOCK_BOOTTIME` (`ktime_get_boottime_ts64` in `fs/proc/uptime.c`), which counts suspend, while `CLOCK_MONOTONIC` does not, so the monotonic reading falls below it by the total suspend time. Only the upper bound holds on every machine: `CLOCK_BOOTTIME` is `CLOCK_MONOTONIC` plus the suspend time, and the file is read after the clock. The one second covers the file's truncation to hundredths. The upper bound catches a clock with another origin (`CLOCK_REALTIME`, `CLOCK_TAI`) and a reading scaled too high; the 200 ms check catches a scale error in either direction. `/proc/uptime` is preferred over a second `clock_gettime(CLOCK_BOOTTIME)` call in the test: it checks the same bound without a clock ID that the product never reads. D-35's choice stands: `CLOCK_MONOTONIC` on Linux, `CLOCK_BOOTTIME` not used. Whether `CLOCK_MONOTONIC` stops in `s2idle` is still settled by the L4 sleep test of D-35, not by this unit test.
- Windows and Linux: Linux has no `unsafe`, because `rustix` exposes a safe call. Windows has the two calls of D-57 now and the call of D-35 later. The sleep states that no source covers (Modern Standby, `s2idle`) are still settled by the L4 sleep test of D-35.
- Android: not affected. Kotlin has no `unsafe`; the Android uptime clock stays `SystemClock.uptimeMillis()` in `platform` (D-35), the same on API 19 and API 37.
- Alternatives considered:
  - The nested crate `desktop/src-tauri/monotonic-clock` (WP-0.4c default): it works, but it hides a lint exception inside the app folder, and `wdt-transfer` would depend on a crate inside the Tauri app.
  - `unsafe_code = "deny"` for the whole workspace, allowed per function anywhere: every crate could opt in with one attribute, and only review would notice.
  - One `wdt-platform-ffi` crate for every Win32 call (clocks, window chrome, power requests): unrelated reasons to change in one crate, the grab-bag that CLAUDE.md rule 4 forbids.
  - One crate per clock: duplicates the lint tables, the guard tests and the Linux call, which both clocks share.
  - Rust `std::time::Instant`: ruled out by D-35 (suspend behavior unspecified, `QueryPerformanceCounter` on Windows) and D-57 (its raw value cannot be compared with another process).
  - `windows` instead of `windows-sys`: `Result` return types, but a second major version of `windows` in the Windows build for three calls.
- Consequences: WP-0.4c moves and narrows the crate. ARCHITECTURE.md gains the crate row, the "Unsafe code" table and a module list change; the `wdt-transfer` and `src-tauri` rows change. VERSION_BASELINE.md gains rows for `rustix`, `windows-sys` and `toml` (researcher). WP-0.5 adds the Windows check and runs the Windows clock tests. The work package that implements D-35 adds `SystemUptimeClock` and its row in the "Unsafe code" table.

## D-60 Desktop application identifier `com.revik.wdt`

- Status: Accepted (2026-12-15). Extends the owner's answer Q-35 (D-53) to the desktop; the Android application ID of D-04 is unchanged. Source: the WP-0.4c open question and the code review. Confirmed by the owner on 2026-12-15 (Q-39): `com.revik.wdt` is kept, and it stays fixed from the first public desktop build.
- Context: Tauri's `identifier` "must contain only alphanumeric characters (A-Z, a-z, and 0-9), hyphens (-), and periods (.)" (configuration reference in `tauri-utils` 2.11.1), so the Android application ID `com.revik_o.wdt` cannot be used. WP-0.4c used `com.revik.wdt`. In the source of Tauri 2.13.1 and `tauri-plugin-single-instance` 2.5.5, the identifier names:
  - the folders of `app_config_dir`, `app_data_dir`, `app_local_data_dir`, `app_cache_dir` and `app_log_dir`, each the platform folder followed by the identifier (the log folder adds `logs`): on Linux under `~/.config`, `~/.local/share` and `~/.cache`; on Windows under `%APPDATA%` and `%LOCALAPPDATA%`. Tauri's documentation adds the WebView data folder;
  - the single instance check: the session bus name `com.revik.wdt.SingleInstance` on Linux; the mutex and the message window names `com.revik.wdt-sim`, `com.revik.wdt-sic` and `com.revik.wdt-siw` on Windows.
- Decision:
  - The desktop application identifier is `com.revik.wdt` on Windows and Linux, the same string as the Kotlin package base (D-53).
  - It is fixed from the first public desktop build. A later change would move every folder above: whatever WDT stores there (settings, trust store, history, journal and partial files, and the file fallback of the identity keys) would stay behind unless a migration copied it, and an old and a new version would not recognise each other as the same instance.
  - The Android application ID stays `com.revik_o.wdt` (D-04). The two never meet: nothing on the wire carries an application identifier, and devices know each other by key fingerprint (D-06).
  - Where a system needs an identifier of its own, the work package derives it from this one where the tool allows, verifies the result, and records any exception here: the Linux desktop entry file name (packaging, WP-8.4), the Windows notification sender identity (WP-3.2), the installer product and upgrade codes (WP-8.4).
- Android: not affected; API 19 and API 37 keep `com.revik_o.wdt`.
- Alternatives considered:
  - `com.revik-o.wdt`: allowed by Tauri and closest to the application ID, but a third spelling, and the D-Bus specification discourages hyphens in bus names, while the Linux single instance bus name is built from the identifier.
  - `com.reviko.wdt`: offered for the package base in Q-35 and not chosen by the owner.
  - `com.revik_o.wdt`: rejected by Tauri.
- Consequences: `tauri.conf.json` keeps `com.revik.wdt`; WP-0.4c changes nothing for it. The settings file of D-61 and the log folder of WP-3.2 live in the folders above. The user guide and the diagnostics text name them. The owner is informed, because after the first public desktop build the identifier cannot change without a data migration.

## D-61 Desktop startup settings file and window geometry

- Status: Accepted (2026-12-15). Amends D-57 point 2, which reads the window geometry before the window exists but does not say who writes it. Source: the WP-0.4c engineer report (saving on close was added beyond the brief) and both round 1 reviews.
- Context: A geometry that is read but never written is always the default. The WP-0.4c saver writes on close, but it writes back the language read at startup, so a language changed during the session would be lost. It restores a saved position without checking that a monitor still shows it, and a frameless window that opens off screen has no title bar to drag back. It also saves a minimized window. The plan lists "window state" under WP-3.2.
- Decision:
  1. File and owner. `settings.json` in Tauri's `app_config_dir` (D-60) holds only what the first frame needs: the language preference and the window geometry. Every other setting lives in `wdt-storage`. One owner in `src-tauri` reads and writes the file; nothing else opens it.
  2. Reading (D-57 point 2). A missing, unreadable or corrupt file, a file larger than 64 KiB, or a path that is not a regular file gives the defaults and a warning in the log. An implausible size falls back to the default size.
  3. Writing. Each write reads the current file, changes only its own part (the language or the window geometry), and replaces the file atomically: a temporary file in the same folder, created new so that an existing file or link at that name is never followed, written, flushed to disk with `sync_all`, then renamed over the old file. No code writes back values it has held since startup.
  4. When the geometry is saved: on the main window's close request, and on every other path that ends the process normally after the window exists (tray "Quit", "Restart", "Quit" in the startup dialog). WP-0.4c handles the close request; WP-3.2 routes the other paths through the same saver. The geometry is not saved on each move or resize; after a crash the previously saved geometry stays.
  5. What is saved:
     - a normal window: its size and position in logical pixels, and `isMaximized` false;
     - a maximized window: `isMaximized` true, and the size and position saved before stay;
     - a minimized window: nothing changes;
     - a position that the platform does not report is saved as absent; the size and the maximized flag are still saved.
  6. Restoring the position. In `setup`, before the window is built, the app lists the available monitors. The saved position is used only when the top edge of the saved window lies inside one monitor's bounds over at least 100 logical pixels of its width. Otherwise, or when the monitors cannot be listed, the window opens centered with the saved size. The check is a pure function with unit tests: a window left of, right of, above and below every monitor, a removed second monitor, a monitor with negative coordinates left of the primary, and a window that overlaps two monitors. Listing monitors reads the windowing system's state, not a file or the network, so it stays within D-57 point 2.
  7. Placement in the plan. The saver stays in WP-0.4c under these rules, because the startup read needs a writer to mean anything. WP-3.2's "window state" is the routing of point 4.
- Windows and Linux: the same rules. On Wayland the compositor places top-level windows. If no position is reported there, none is saved (point 5), and a saved position that the compositor ignores does no harm. The native Wayland run that D-57 already requires (RD-L at H2) records what tao reports.
- Android: not affected (API 19 and API 37); the system restores Android window state.
- Alternatives considered:
  - `tauri-plugin-window-state`: it applies the saved state to a window after Tauri has created it and keeps its own file, so the window could move after it appears (against D-57 point 5), and the start would read a second file (against point 2).
  - Saving on every move and resize: many writes for little gain.
  - All saving in WP-3.2: the startup read would return the defaults until then.
- Consequences: WP-0.4c changes the saver and adds the monitor check. WP-3.2 routes the other quit paths through the saver. WP-3.7 writes the language through the same owner.

## D-62 Desktop WebView and process boundary rules

- Status: Accepted (2026-12-15). Amends D-49 (free text over IPC) and D-57 (the startup report commands, the development policy, the single instance check, the startup trace). Source: the security review of WP-0.4c, round 1, and its threat model notes (`docs/plan/reviews/WP-0.4c.md`). Revised on 2026-12-15 (WP-0.4c reviews, round 2): status notes on points 2, 4 and 5. Revised on 2026-12-15 (FU-36): the point 4 status note names the constant's new home after WP-0.5a-fix.
- Context: The WebView is the least trusted part of the desktop app. It will render text from peers (device names, file names, clipboard items) and it runs a large dependency tree, so every IPC command is a trust boundary. The review of WP-0.4c found:
  - a frontend error text logged as the tracing `message` field, which `tracing-subscriber` writes without escaping, so a newline forged log lines (reproduced);
  - the same text in the native GTK dialog, where a NUL made rfd panic;
  - a startup trace buffer and file that grow with every report call;
  - a plain `cargo build --release` leaves Tauri's `custom-protocol` feature off, so the binary runs in development mode: it loads `http://localhost:4200`, applies `devCsp`, and treats that origin as the app with every command;
  - no restriction on navigation or new windows;
  - two process entry points: the single instance hand-over, and `RUST_LOG`, which release builds honour.
- Decision:
  1. Text from the WebView. Every string field of an IPC command argument is untrusted.
     - Free text (error messages, policy directives, blocked resources, and later search text and similar) uses a newtype in `wdt-ipc-contract` whose deserializer bounds and cleans it, so no command handler ever sees the raw string. On receipt it replaces every control character (Unicode category Cc, which includes NUL, tab, carriage return and line feed) and every bidirectional formatting character (U+202A to U+202E, U+2066 to U+2069) with U+FFFD. It then cuts the text at a character boundary at the maximum length, counted in UTF-8 bytes. Diagnostic text from the frontend reports has a maximum of 1,024 bytes. A field that needs another limit gets its own newtype, with the limit as a named constant. The TypeScript type stays `string`.
     - Fields with a format (identifiers, language codes, paths, enumerations) are checked against that format and rejected with a stable error code when they do not match. They are never cleaned into shape. Limits for values that reach the wire come from PROTOCOL.md.
     - Such text is logged only as a named field other than `message`, after cleaning, and never inside the format string. It reaches a native dialog only after cleaning.
     - Tests for each newtype: a line feed, a NUL, a bidirectional override, a text over the limit, and a multi-byte character across the limit.
  2. Bounded growth. No IPC call can grow memory or a file without bound. Every collection or file that IPC calls feed has a fixed maximum; the startup trace keeps at most 256 entries. Entries beyond the maximum are dropped and counted, and the first drop is logged once.
     Status note (2026-12-15): log output that IPC calls can trigger is growth of this kind. Examples are a rejected field, a frontend failure or CSP report, and a denied navigation. Once a log file exists (WP-3.2), every such record is either written once per kind and process or rate limited per kind, with the number of suppressed records written when the limit lifts. The log file itself also has a fixed maximum size.
  3. Shipped binaries come only from `cargo tauri build`. The app crate fails to compile in development mode without debug assertions: a `compile_error!` under `cfg(all(dev, not(debug_assertions)))`, where `dev` is the configuration alias that `tauri-build` 2.8.1 defines when the app is built without `custom-protocol`. A plain `cargo build --release` stops with that error, while `cargo tauri dev`, `cargo tauri build`, `cargo tauri build --debug`, `cargo test` and `cargo clippy` still build. The release job of WP-0.5 uses `cargo tauri build` only.
  4. Navigation. The main WebView navigates only within the origin from which Tauri serves the app on that platform, plus the development server origin under `cfg(dev)`. The check (`on_navigation`) compares scheme, host and port. Requests for a new window (`window.open`, `target="_blank"`) are denied (`on_new_window`). A link that the user opens, such as a link in a clipboard item (D-15), goes to the system browser through an explicit command, never through navigation of the WebView.
     Status note (2026-12-15, WP-0.4c reviews, round 2): the first version took the app origin from Tauri rather than from a fixed string. Tauri 2.13.1 keeps `get_app_url` and `tauri_protocol_url` crate-private, so that cannot be done. Accepted instead:
     - The app origin is a fixed string per platform, chosen by `cfg!(windows)`: `tauri://localhost` on Linux, `http://tauri.localhost` on Windows. Since WP-0.5a-fix (2026-12-15, FU-36) it is one constant, `PROTOCOL_ORIGIN_URL` in `desktop/src-tauri/src/application_origin.rs`. Two places use it: `navigation_policy.rs`, which parses it into the allowed app origin, and the IPC tests in `application_state.rs`, which send their requests from it, so that those tests run against the right origin on each platform. No other copy of the string may exist; a new user of the origin imports the constant.
     - A unit test pins it: the start URL that Tauri gives a window built with `WebviewUrl::App` must pass the policy. The test has no platform condition, so each runner checks its own platform's value.
     - A wrong string fails closed: the window stays blank, and no other origin gains access.
     - The Windows value needs CI. The Windows runner of WP-0.5 runs `cargo test -p wdt-desktop` and starts the real app once, built by `cargo tauri build` (point 3) and run with `WDT_STARTUP_TRACE` set. It passes when the trace holds the frontend's first contentful paint mark (D-57), which only a page loaded from the app origin can report. The mock runtime of the unit test does not exercise WebView2.
     - `use_https_scheme` (Windows `https://tauri.localhost`) and any custom app origin stay off. Turning one on requires changing the fixed origin and its test in the same change, and the code reviewer checks it. If the main window factory ever sets a scheme option, the pinning test builds its window through that factory.
     - Exit condition: when Tauri makes the protocol URL public, the policy reads it from Tauri and the test stays.
     The intent of this point is unchanged: exactly one app origin, compared by scheme, host and port.
  5. Process entry points.
     - Single instance hand-over: any process of the same user session can use it. On Linux it is the method behind the session bus name `com.revik.wdt.SingleInstance` (D-60); on Windows it is the plugin's message window. The arguments and the working folder it delivers are untrusted: the same parser as a first launch reads them, their count and length are bounded, and every path is canonicalized and checked to exist and to be readable. No hand-over starts a transfer, changes trust or settings, or shows data without a user action in the window: `send <paths>` opens the send flow with the items selected and waits for the user (WP-3.2).
     - `WDT_STARTUP_TRACE` creates a new file, or opens an existing regular file, without following a symbolic link at that path. Anything else is refused with a warning.
     Status note (2026-12-15, WP-0.4c security review round 2): checking the path first and then opening it leaves a race. Between the check and the open, the path can be replaced by a link, and the open would then follow it, so the truncation would hit the link target. The rule is to open without following links and then check the opened file:
     - Linux: open with `O_NOFOLLOW`, which fails on a link, and `O_NONBLOCK`, so a FIFO at the path cannot block the start (no effect on regular files). Use `rustix::fs::open` with `OFlags`, or `std::os::unix::fs::OpenOptionsExt::custom_flags`.
     - Windows: open with `FILE_FLAG_OPEN_REPARSE_POINT` through `std::os::windows::fs::OpenOptionsExt::custom_flags`, with the constant from `windows-sys`. A link or junction is then opened itself, not its target.
     - Then read the metadata of the opened handle (`File::metadata`). It must be a regular file and not a link. Only then truncate and write. Creating a new file uses `create_new`, which never follows a link.
     None of this needs `unsafe` (D-59). The same open-then-check order applies wherever another decision requires a regular file at a path, such as the settings file read of D-61 point 2.
  6. Logging. Release builds honour `RUST_LOG`, so whoever starts the process chooses the level. No log record at any level may therefore contain a secret: private or session keys, pairing tokens, the QR code payload, clipboard content or file content. A type that holds a secret implements `Debug` with the value redacted, so a `?value` field cannot print it. Full paths of received files stay out of info level and above (ARCHITECTURE.md section 6).
- Windows and Linux: the same rules. Only the single instance transport (session bus on Linux, message window on Windows), the app origin (point 4 and its status note) and the flags that open a file without following links (point 5) differ.
- Android: the app has no WebView boundary of this kind. Point 6 applies to Android too, through the logger interface of ARCHITECTURE.md section 6, on API 19 and API 37: a Kotlin type that holds a secret overrides `toString` with the value redacted.
- Alternatives considered:
  - Cleaning in each command handler: easy to forget for the next field; with the newtype the raw string is unreachable.
  - Rejecting text that contains control characters: a failure report would be lost exactly when it matters.
  - Ignoring `RUST_LOG` in release builds: field diagnostics would need a special build; the rule against logging secrets protects every level instead.
  - A feature check in `build.rs`: `tauri-build` already provides the `dev` alias, so one attribute in the source is enough.
- Consequences: WP-0.4c applies points 1 to 5 to its commands, the startup trace, the app crate and the window factory. WP-0.4f checks `freezePrototype: true` with the real Angular build and keeps it if every test passes. WP-3.2 implements point 5 with `send <paths>`. ARCHITECTURE.md section 6 states the logging rule for both platforms. The code and security reviewers check every new IPC field against point 1.

## D-63 Linux packages: deb, rpm and a PKGBUILD for Arch Linux, no AppImage

- Status: Accepted (2026-12-15), owner answer Q-38. Amends D-29 (Linux channel) and D-44 (the AppImage rule is withdrawn). Source: `docs/plan/DECISIONS_NEEDED.md` Q-38, `docs/research/FU-19-tray-crypto-lint.md` section 2. Revised on 2026-12-15 (point 5 research, `docs/research/ARCH_PACKAGING.md`): status notes on points 4 and 5. The hand-written `PKGBUILD` over the deb stays; the context's statement about a hardcoded `optdepends` is corrected there.
- Context: Q-38 asked whether LGPL libraries may ship inside an AppImage. The owner answered: "Linux ships deb and rpm and installation script for arch linux". The owner's workstation runs Arch Linux (checkpoint H2), and pacman installs neither deb nor rpm. FU-19 read a `pacman.rs` module in `tauri-bundler` 2.11.1. The CLI fills its `depends` with `webkit2gtk-4.1` and `gtk3`, and the bundler hardcodes `libappindicator-gtk3` in `optdepends`. Whether `cargo tauri build --bundles` offers it as a target, and what it produces, is not established (researcher check below).
- Decision:
  1. Linux release artifacts: deb and rpm from `cargo tauri build` (D-62 point 3), and a `PKGBUILD` for Arch Linux. No AppImage, Flatpak or Snap.
  2. The installation script for Arch Linux is a `PKGBUILD`, the file that `makepkg` turns into a pacman package. It is attached to each GitHub release with its checksum. The user downloads it into an empty folder and runs `makepkg -si`; `pacman -R` removes the package. It:
     - takes the deb of the same release as its only source, pinned by version and SHA-256 sum, which the release workflow writes into it;
     - unpacks the deb's data archive and packages exactly those files: binary, desktop entry, icons and file manager actions;
     - declares `depends` on the Arch names of the libraries that the deb declares, today `webkit2gtk-4.1` and `gtk3`, and nothing for the tray (D-44);
     - compiles nothing. One build per artifact type serves every channel (D-29), so Arch runs the binary that the deb ships.
     The package name is the deb's package name unless that name is taken in the Arch repositories or the AUR; then the work package proposes one and records it here. The file lives in `desktop/packaging/arch/` and follows CODING_STYLE.md: no comments, so no `# Maintainer:` line.
  3. The license rule of D-44 for deb and rpm covers the Arch package, which holds only WDT's own files. The D-44 package check reads its `depends` and `optdepends`.
  4. Tests, in an `archlinux` container on the Linux runner, with the deb of the same workflow run as a local source:
     - `makepkg` builds the package, and `namcap` reports no error on it;
     - `pacman -U` installs it, and `ldd` on the binary shows no missing library;
     - `pacman -R` removes it and leaves no file of the package behind.
     The owner's install on the Arch workstation at each checkpoint is the manual test.
     Status note (2026-12-15, `docs/research/ARCH_PACKAGING.md` section c): how the container test runs.
     - It is a job container (`jobs.<id>.container`) with the `archlinux` image on the Ubuntu runner, unprivileged, the GitHub default. Every `run` step sets `shell: bash`, because the default shell inside a job container is `sh`.
     - The image ships without a pacman keyring, so the job first runs `pacman-key --init`, then `pacman-key --populate archlinux`, then `pacman -Syu --noconfirm base-devel namcap sudo`. Versions on 2026-12-15: pacman 7.1.0, which contains `makepkg`, and namcap 3.6.0.
     - `makepkg` exits when it runs as root, and a job container runs as root. The job creates an unprivileged user, gives it passwordless `sudo` for `pacman` only, because `makepkg -s` and `-i` call `pacman` through `sudo`, and runs `makepkg` as that user. `namcap`, `pacman -U`, `ldd` and `pacman -R` run as root.
     - The deb of the same workflow run is placed next to the `PKGBUILD` under the file name of its `source` entry. `makepkg` then uses that file without a download and still checks it against the SHA-256 sum, so the test covers the release `PKGBUILD` unchanged apart from the sum.
     - Not established: whether `fakeroot` and the rest of `base-devel` work in an unprivileged container on the hosted runner. The first CI run of WP-0.5 settles it. If they do not, the engineer reports it; the job does not switch to `--privileged` without a status note here.
  5. Research before the work package starts (`wdt-researcher`): whether `tauri-cli` 2.13.1 exposes a pacman bundle target and what it writes, and the current `makepkg` and `namcap` behaviour in the `archlinux` image. If Tauri's target can produce this `PKGBUILD` without the AppIndicator `optdepends`, the work package uses it instead of a hand-written file, and this point records that.
     Status note (2026-12-15, `docs/research/ARCH_PACKAGING.md` sections a and b, "Conflicts with D-63"): the research is done. The hand-written `PKGBUILD` of point 2 stays, and WP-0.5 does not use Tauri's pacman target.
     - Correction to the context and to the second alternative: `tauri-bundler` 2.11.1, which `tauri-cli` 2.13.1 pins exactly, does not hardcode `libappindicator-gtk3` in `optdepends`. That string occurs only in a unit test of `pacman.rs`. `optdepends` is empty unless `bundle.linux.pacman.optdepends` sets it. `tauri-cli` adds a tray library to `depends` only with Tauri's own `tray-icon` feature, which WDT does not use (D-44: the `tray-icon` crate with `ksni`). FU-19 most likely read the test fixture.
     - What the target is: `cargo tauri build --bundles pacman` is valid. It writes a `.tar.gz` of the deb's data tree, a `PKGBUILD` with `sha512sums` of that tarball and `package() { cp -a ... }`, and a `.SRCINFO`. It compiles nothing.
     - Why it is not used: point 5 asked whether the target produces "this `PKGBUILD`", the file that point 2 describes. It does not, so the condition is not met and point 2 stands as the owner accepted it:
       1. Its source is a tarball that the bundler makes, not the release deb. The deb is the artifact that CI builds and checks (WP-0.5, the D-44 package check) and that the point 4 test unpacks. With the hand-written file the Arch package holds exactly the deb's bytes, pinned by SHA-256, so a fault found on Arch is a fault of the deb and the other way round. The tarball would be a second repack of the build tree that only Arch users download and that no deb check covers. Both ways satisfy D-62 point 3, because both package the binary of `cargo tauri build`.
       2. The tarball is one more release artifact with its own checksum, and the generated `source` is a local file name until `bundle.linux.pacman.source` is set to a release URL. The hand-written file adds no artifact: the release workflow writes the deb's URL and SHA-256 sum into it.
       3. The generated file writes a `# Maintainer:` comment when a maintainer or Cargo `authors` are set, and it is generated outside the reviewed tree. The hand-written file lives in `desktop/packaging/arch/` and passes the style gate.
       4. The saving is small: the hand-written file has about fifteen lines, and its `package()` is one `bsdtar` pipeline. The deb's data archive can be `data.tar.gz`, `.xz` or `.zst`, depending on the bundler's deb compression setting, so `package()` extracts `data.tar.*` by pattern and does not name the compression.
     - Confirmed for point 2: the deb declares `libwebkit2gtk-4.1-0` and `libgtk-3-0`, and the Arch names are `webkit2gtk-4.1` and `gtk3`. WP-0.5 reads the deb control file that its own `tauri.conf.json` produces and corrects the `depends` if the list differs. `--bundles` in the release build names `deb` and `rpm`, not `pacman`.
     - Revisit when the deb is no longer a release artifact, or when the deb's file layout and the Arch layout must diverge. Either case needs a new status note here.
     - Windows and Android: not affected.
- Windows and Linux: Windows is unchanged (NSIS, MSI, winget). On Linux, the deb, rpm and Arch package carry the same binary and run as normal processes on the session bus, so the PipeWire telephony service (CALLS.md) and the file manager actions work the same in all three.
- Android: not affected. The legacy APK (API 19 and later) and the modern APK (API 24 to 37) ship as before.
- Alternatives considered:
  - AppImage with the LGPL libraries inside (the Q-38 proposed default): declined by the owner.
  - Tauri's pacman output as it stands: it lists the AppIndicator library in `optdepends`, which the D-44 package check forbids. Reconsidered by point 5.
  - A `PKGBUILD` that compiles from source: it needs Rust, Node.js and the frontend toolchain on the user's machine, takes long, and yields a binary that no CI run tested.
  - A shell script that copies files into `/usr`: pacman would not know them, so updates and removal leave files behind.
  - Publishing in the AUR: it needs an AUR account held by the owner and an upload for each release. The same `PKGBUILD` can go there later without change.
- Consequences: D-29 and D-44 are revised (status notes of 2026-12-15). The work package that builds the Linux bundles (WP-0.5) writes the `PKGBUILD` and its container test, so the owner can install on Arch at every checkpoint that includes the desktop app. WP-8.4 attaches the filled-in `PKGBUILD` and its checksum to each release and runs the D-44 package check on it. MANUAL_TEST_CHECKLIST.md step 2.1 drops "or AppImage". `desktop/packaging/` needs an agent lane, which only the owner can add.

## D-64 Transfer streams, acknowledgement batches and hashing after spike S3

- Status: Accepted (2026-12-15), FU-37. Amends D-07 (stream count, acknowledgement batch) and D-26 (stream worker). Sources: `spikes/S3/desktop/README.md` (WP-0.S3a), `spikes/S3/android/README.md` (WP-0.S3b), their reviews in `docs/plan/reviews/`, and the summary in `docs/research/spike-S3-throughput.md`. Experiments E2 and E3 and checkpoint H1 confirm or change the values marked proposed in PROTOCOL.md section 8, each with a status note here.
- Context:
  - Rust to Rust on localhost: two streams with a flush per batch reach about 830 MiB/s. Four streams add 0 to 20 percent for 1.7 to 1.9 times the receiver CPU. 4 and 8 MiB chunks are equal within noise, and 1 MiB is slower with flushing. A flush per batch beats a flush per chunk on one and two streams and makes fewer sync calls. On four streams with 64 MiB batches, neither policy wins.
  - Kotlin is bound by Bouncy Castle ChaCha20-Poly1305 everywhere: about 5 MiB/s per stream on the API 19 emulator, 33 on API 37 and 220 on the JVM. Streams scale with free cores. Chunk size and flush policy make no difference on the emulators, whose storage is the host page cache. On the API 19 emulator, BLAKE3 costs about 90 ms per MiB against 185 for decryption.
  - The spike hashed each output file as a whole after the transfer, because chunks arrive out of order across streams and Bouncy Castle `Blake3Digest` cannot combine subtrees.
  - PROTOCOL.md sent acknowledgements "every 250 ms or every 32 chunks". With 8 MiB chunks, one batch could hold 256 MiB, as much as the whole unacknowledged limit of a transfer. D-07 said "up to four data connections", while PROTOCOL.md counts four streams including the control session.
- Decision:
  1. Chunk size: 8 MiB (8,388,608 bytes), unchanged.
  2. Streams: at most four per transfer. The control session is stream 0, so a transfer has at most three `transferData` sessions. The sender starts with two streams and grows by the rule of PROTOCOL.md 7.10:
     - after a settled 4-second window, it opens one more stream;
     - it keeps that stream only when the rate rises by at least 15 percent;
     - otherwise it closes that stream after the stream's last acknowledgement and stops growing until the next reconnect.
     Both sides advertise `maximumParallelStreams` 4. The rule finds the useful count from measured rates, so no side reads its processor count. The window and the threshold are proposed; E2 sets them.
  3. Acknowledgement batch, defined in bytes. Each stream has one open batch. It closes at the first of: 16 MiB of chunk data, 32 chunks, 250 ms after its first verified chunk, the end or failure of the stream, or a pause or cancel of the transfer. Closing it means one flush per `.wdtpart` file, then one journal commit, then one `chunkAcknowledgementBatch` on that stream's session, in the D-25 order.
     - The sender keeps at most 32 MiB and 64 chunks unacknowledged per stream, twice the batch, so a stream keeps sending while its previous batch is flushed.
     - A receiver crash loses at most 16 MiB per stream, 64 MiB with four streams.
     - Data re-sent after any fault is at most 32 MiB per stream, 128 MiB with four streams. The old limit was 256 MiB per transfer.
     - 16 MiB is proposed. E3 on eMMC and SD cards at H1 confirms it or moves it, and the window stays twice the batch.
  4. Hashing off the cipher thread. On each stream that carries chunks, the reader and the writer only frame, decrypt and encrypt. A stream worker per stream hashes the segments and reads or writes the file. The connection's bounded queues link it to the reader and writer (CROSS_LANGUAGE_NETWORKING.md section 4).
     - Kotlin: a third coroutine on `Dispatchers.IO`.
     - Rust: a blocking worker through `spawn_blocking`.
     - No separate hashing thread. On API 19, hashing takes about half the cipher's time, so one worker keeps pace with one cipher thread while a core is free. When every core is busy, a further thread gains nothing.
     - This is the provisional answer to E6. H1 confirms it on the Xperia M2.
  5. Digests with chunks out of order. No side hashes a file as one sequence.
     - A stream carries one chunk at a time, with its segments in order (PROTOCOL.md 7 item 5), so each chunk is hashed on its stream as it arrives.
     - The entry digest is BLAKE3 over the chunk digests in chunk index order (PROTOCOL.md 7.2). It is computed from the stored chunk digests when the entry's last chunk is done.
     - Nothing is buffered for reordering and no tree combination is needed, so Bouncy Castle `Blake3Digest` is enough.
     - This is the hash list that PROTOCOL.md 7.2 already defined, so the wire format does not change. The spike's whole-file pass was a shortcut of the spike contract.
  6. Sockets: D-26 stands, with blocking `java.net` and coroutines on Android and tokio on the desktop.
- Android: the same rules on API 19 and API 37.
  - API 19, legacy flavor, Dalvik: about 5 MiB/s per stream on the emulator, so the stream worker and the second stream matter most there. The flush is `FileChannel.force(false)`, or `FileDescriptor.sync()` for descriptors from the storage abstraction (PROTOCOL.md 7.1).
  - API 37, modern flavor, ART: about 33 MiB/s per stream on the emulator, so the growth rule matters for the T3 budget.
  - A real KitKat phone may be slower than the emulator. This is risk R1, and the owner question filed from FU-37 covers it. H1 measures the items in `docs/research/spike-S3-throughput.md` section 7.
- Windows and Linux: the same rules. The flush is `sync_data`, which is `fdatasync` on Linux and `FlushFileBuffers` on Windows. The spike ran on Linux only. WP-1.13 measures the flush on the Windows runner, and H2 on the owner's ThinkPad.
- Alternatives considered:
  - Flush per chunk: as fast on four desktop streams, but more sync calls and slower on one and two streams. Phone flash makes sync calls dearer.
  - A batch counted only in chunks (32, as before): up to 256 MiB at risk per stream with 8 MiB chunks.
  - A 64 MiB batch per stream (the S3a setting): four times the crash loss, for no measured gain.
  - Always four streams: 1.7 to 1.9 times the receiver CPU for 0 to 20 percent more on desktop, and no gain on a phone whose cores are already busy.
  - Stream count from the processor count: it says nothing about the link. On old Android kernels, the number of online cores may also change with load (not verified; a `wdt-researcher` task if this option returns).
  - Ordered whole-file BLAKE3 with a bounded reorder buffer: it needs memory up to the windows of all streams and stalls whenever one stream lags, for a digest that the protocol does not need.
  - BLAKE3 tree combination of per-chunk chaining values, which would give the standard whole-file hash: Bouncy Castle has no subtree API, so the combine step would be our own Kotlin code.
  - `java.nio` channels: no gain, because the sockets are not the limit.
- Consequences:
  - PROTOCOL.md was updated on 2026-12-15 with no change to any record layout or message field: section 6 (acknowledgements and rejections travel on the stream's session), 7 items 2 and 5, 7.1, 7.2 step 1, the new 7.10, section 8 and the vector list in section 11.
  - CROSS_LANGUAGE_NETWORKING.md gains the stream worker row and pitfall 15.
  - WP-1.1 writes the batch, the window and the growth rule into the transfer state machine contract. It also checks the legacy engine memory budget (24 MiB, TRANSFER_RELIABILITY.md section 8) against four streams with queues of 64 records of 64 KiB.
  - WP-1.2 adds the vectors of PROTOCOL.md section 11, items 3 and 12.
  - WP-1.13 measures the "combined encryption and hashing rate" of PERFORMANCE.md T4 with the threading of point 4: a cipher thread and a stream worker per stream, not one thread doing both.
  - The owner of TRANSFER_RELIABILITY.md updates its re-sent data bound and its experiment rows (FU-37 report).
