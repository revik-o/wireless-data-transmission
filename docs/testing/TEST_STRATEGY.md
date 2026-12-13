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
| Fuzzing | Property tests for decoders | `cargo fuzz` targets for record decoder, control parser, path rules and name mapping | nightly, 10 minutes each |
| Performance | Throughput benchmark on the JVM | Localhost throughput benchmark | nightly, fails on a regression of more than 20% |
| Soak (L5) | Mixed transfers with random faults | Same | 5 hours nightly; 12 hours on the owner's workstation before each promotion |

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
