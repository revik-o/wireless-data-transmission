# Version baseline

Owner: `wdt-researcher`. Completed in WP-0.2, then kept current by a dependency refresh work package at each phase exit. Renovate runs in dashboard-only mode and opens no branches or pull requests (D-24); its dashboard issue lists the available updates. Every row needs a source and the date checked. Rows marked SEED come from planning research on 2026-12-13 and must be re-verified in WP-0.2.

## Toolchain

| Tool | Version | Checked | Source | Notes |
|---|---|---|---|---|
| Kotlin | 2.5.0 (SEED) | 2026-12-13 | kotlinlang.org releases | Must match a Metro-supported Kotlin version |
| Android Gradle Plugin | 9.5.0 (SEED) | 2026-12-13 | AGP release notes | 9.1.1+ needed for compileSdk 37 |
| Gradle | latest 9.x supported by AGP (verify) | | | |
| JDK for builds | 17 or newer as required by AGP (verify) | | | |
| compileSdk and targetSdk | 37 | 2026-12-13 | Android 17 docs | Local network permission applies when targeting 37 |
| Rust | latest stable (verify) | | | Edition 2024 |
| Tauri | 2.12.x (SEED) | 2026-12-13 | Tauri blog | |
| Angular | 22.x latest minor (SEED) | 2026-12-13 | Angular release schedule | v23 expected June 2027 |
| Node.js | current Active LTS (verify) | | | |

## Android libraries

| Library | Modern (`libs`) | Legacy pin (`legacyLibs`, minSdk 19) | License | Source | Notes |
|---|---|---|---|---|---|
| androidx.core | 1.19.1 (SEED) | candidate 1.13.1 (verify) | Apache-2.0 | AndroidX versions page | |
| androidx.activity | 1.13.0 (SEED) | candidate 1.9.3 (verify) | Apache-2.0 | | |
| androidx.appcompat | not used (Compose) | candidate 1.6.1 (verify) | Apache-2.0 | | |
| com.google.android.material | not used | candidate 1.12.0 (verify) | Apache-2.0 | | |
| androidx.constraintlayout | not used | candidate 2.1.4 (verify) | Apache-2.0 | | |
| androidx.recyclerview | not used | verify | Apache-2.0 | | |
| androidx.lifecycle | 2.11.1 (SEED) | verify | Apache-2.0 | | |
| Compose UI and foundation | 1.13.1 (SEED) | none | Apache-2.0 | | |
| Compose Material 3 | 1.5.0 (SEED) | none | Apache-2.0 | | Adaptive layouts: verify artifact versions |
| androidx.navigation | 2.10.2 (SEED), or Navigation 3 (verify) | none | Apache-2.0 | | |
| androidx.camera | 1.7.0 (SEED) | none (Camera API 1) | Apache-2.0 | | |
| androidx.multidex | not needed | 2.0.1 | Apache-2.0 | | |
| kotlinx.coroutines | verify | same | Apache-2.0 | | Works on API 19 (verify current) |
| kotlinx.serialization | verify | same | Apache-2.0 | | |
| Metro | latest 1.x (verify) | same | Apache-2.0 | Metro docs | Compiler plugin, tied to the Kotlin version |
| BouncyCastle (`bcprov`) | verify artifact (`jdk18on` or `jdk15to18`) | same | MIT-style (Bouncy Castle license) | | Must run on API 19 |
| BLAKE3 for Kotlin | verify (BouncyCastle `Blake3Digest` or another) | same | | | Throughput measured in WP-0.S1 |
| ZXing core | verify | same | Apache-2.0 | | |
| Roborazzi, Robolectric | verify | same | Apache-2.0 | | |

## Rust crates

| Crate | Version | License | Notes |
|---|---|---|---|
| tokio, tokio-stream, futures | verify | MIT | |
| snow | verify | Apache-2.0 or MIT | Noise XX |
| blake3 | verify | CC0 or Apache-2.0 | |
| bon | verify | Apache-2.0 or MIT | Builders |
| thiserror, serde, serde_json | verify | MIT or Apache-2.0 | |
| rusqlite (bundled) | verify | MIT | |
| tracing | verify | MIT | |
| zbus | verify | MIT | Linux D-Bus |
| windows | verify | MIT or Apache-2.0 | Win32 and WinRT |
| keyring | verify | MIT or Apache-2.0 | OS keychain |
| tauri plugins: single-instance, autostart, notification, global-shortcut, dialog, deep-link, window-state | verify | MIT or Apache-2.0 | |
| TypeScript bindings generator (tauri-specta or ts-rs) | decide in WP-0.2 | | Output must be comment-free or excluded |

## Frontend packages

| Package | Version | License | Notes |
|---|---|---|---|
| @angular/* | 22.x (verify) | MIT | |
| @angular/cdk | 22.x (verify) | MIT | |
| @tauri-apps/api | verify | MIT or Apache-2.0 | |
| rxjs | verify | Apache-2.0 | |
| vitest, @playwright/test | verify | MIT, Apache-2.0 | |
| lucide icons (if confirmed) | verify | ISC | |
| Style Dictionary | verify | Apache-2.0 | Token generator |
