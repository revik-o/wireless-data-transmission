# Test strategy

Owner: `wdt-test-engineer`. Rule: agents prove everything automation can prove. The owner checks only what needs real hardware, at checkpoints H1 to H4.

Transfer reliability has its own document with invariants, the failure catalog, the lab and service levels: `TRANSFER_RELIABILITY.md`. How the Kotlin and Rust networking code is verified against each other: `docs/architecture/CROSS_LANGUAGE_NETWORKING.md`.

## 1. Layers

| Layer | Android (Kotlin) | Desktop (Rust and Angular) | Runs |
|---|---|---|---|
| Unit | `kotlin.test` on the JVM for `core/*` and `presentation`; Robolectric for Android modules | `cargo test`; Vitest for Angular | every push |
| Conformance | Shared vectors in `docs/protocol/vectors/` | Same vectors | every push |
| Interop | `jvm-peer` against `wdt-cli` over `127.0.0.1`, all four pairings | `wdt-cli` against the Tauri backend | every push |
| Reliability simulation (L1) | Seeded simulation of the transfer engine, 1,000 seeds | Same, 1,000 seeds | every push; 10,000 seeds nightly |
| Fault injection (L2) | `jvm-peer` in the Linux lab | `wdt-cli` in the Linux lab | `ci` scenarios on every push; full suite on pull requests into `main` and nightly |
| Instrumented | Emulators API 19 (x86) and API 37 (x86_64), host at `10.0.2.2` | tauri-driver smoke tests on Linux (Xvfb) and Windows | nightly, and on pull requests into `main` |
| Platform reliability (L3) | adb scenarios on API 19 and API 37 | Windows and Linux edge suites | nightly, and on pull requests into `main` |
| Screenshot | Roborazzi baselines for both UIs at reference sizes | Playwright `toHaveScreenshot` at 1280x800, light and dark | every push that touches UI |
| End-to-end | Emulator app against `wdt-cli` (send, receive, pairing, resume after kill) | Playwright flows with mocked IPC; the real app against `wdt-cli` | nightly |
| Fuzzing | Property tests for decoders | libFuzzer targets in `desktop/fuzz`, built with the pinned stable toolchain (section 1.1) | by hand, 10 minutes per target; nightly once a CI job exists (none yet) |
| Performance | Throughput benchmark on the JVM | Localhost throughput benchmark | nightly, fails on a regression of more than 20% |
| Soak (L5) | Mixed transfers with random faults | Same | 5 hours nightly; 12 hours on the owner's workstation before each promotion |

### 1.1 Fuzz targets (Rust)

The engine is libFuzzer through the `libfuzzer-sys` crate. It builds with the stable toolchain pinned in `desktop/rust-toolchain.toml`; neither nightly Rust nor the `cargo fuzz` command is used. AddressSanitizer needs nightly, so it is off. The targets look for panics, integer overflow, hangs and broken round trips. The crate `desktop/fuzz` is its own workspace, so `cargo test --workspace` and `cargo deny` do not see it. How to run it: `desktop/fuzz/README.md`; for the acceptance run, `python3 desktop/fuzz/fuzz_campaign.py --seconds-per-target 600`.

| Input | Target | State |
|---|---|---|
| Record | `record_decoder` | exists (WP-1.3d) |
| Control message | `control_message_decoder` | exists (WP-1.3d) |
| Connection intent | `connection_intent_decoder` | exists (WP-1.3d) |
| Discovery datagram | `discovery_datagram_decoder` | exists (WP-1.3d) |
| QR code text | `qr_pairing_code_parser` | exists (WP-1.3d) |
| Preamble | none | remains; read before authentication |
| Frame lengths and bodies (`FrameReader`) | none | remains; read before authentication |
| Noise handshake messages | none | remains; read before authentication |
| Path rules (PROTOCOL.md 7.8) | none | remains; waits for the code |
| Name mapping (PROTOCOL.md 7.9) | none | remains; waits for the code |
| Order of messages on a stream | none | remains |

The three targets for input read before authentication come first, because any device on the network can send it. Path rules and name mapping get their targets in the WP that writes that code.

## 2. Interop scenarios (all four pairings)

1. Pairing with matching SAS, and refusal on a mismatch.
2. QR pairing with a valid token, and with an expired or reused token.
3. One small file, one 2 GiB sparse file, one 5 GiB sparse file (offsets above 32 bits), a folder with 10,000 small files, a nested folder with unicode names.
4. Streaming manifest: sending starts before the folder walk finishes.
5. Resume after killing the sender, and after killing the receiver.
6. Pause and resume; cancel from either side; `.wdtpart` files cleaned up.
7. A digest mismatch is detected and the chunk is sent again.
8. Path rule violations are rejected with `pathRejected`; names invalid on the destination are mapped.
9. Limits: oversized control message, too many entries, a flood of offers from an unknown device.
10. Clipboard items both ways; sensitive items never sent.
11. Presence session stays up for 30 minutes with keepalive.
12. Call events from a simulated phone (`wdt-cli call simulate`) and the commands back.

The failure scenarios are listed in `TRANSFER_RELIABILITY.md`, section 3.

## 3. Android emulator specifics

- Simulated calls: `adb emu gsm call <number>`, `adb emu gsm accept <number>`, `adb emu gsm cancel <number>`.
- Local network permission on API 37: run with the permission denied and granted.
- Clipboard: API 28 automatic sync, API 37 one-tap flows.
- Multicast between emulator and host does not work, because the emulator network is NATed. Discovery on Android is covered by unit tests with a fake datagram channel, and by the owner at H1. Emulator tests connect by address.

## 4. What only the owner can test

- Real Wi-Fi: multicast through the home router, 2.4 and 5 GHz, speeds, roaming between access points, walking out of range during a transfer.
- The Xperia M2 (KitKat): performance, battery, background behavior, its SD card.
- OEM battery restrictions on the owner's phones.
- Bluetooth hands-free calls on Linux; call handling with a real SIM.
- Windows Explorer and Linux file manager integrations on real desktops, GNOME and KDE.
- Laptop lid close and wake during a transfer, router restarts, VPN on a phone.
- First-run experience and overall feel.

These are written down as steps in `MANUAL_TEST_CHECKLIST.md`, and `tools/transfer-lab/device_campaign.py` guides the reliability steps and collects the traces.

## 5. Rules

- Deterministic tests only. Wait for events or state with timeouts, never fixed sleeps.
- A flaky test is a bug. A flaky transfer or interop test is a reliability bug: keep the seed and the traces, open a WP, and never rerun it until it passes. Other flaky tests may be quarantined with an entry in DECISIONS_NEEDED.md and fixed within the next WP of the same area.
- Changing a screenshot baseline requires design reviewer approval in the same work package.
- Test data lives next to the tests. Large files are generated sparse, not committed.
