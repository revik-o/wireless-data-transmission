# Version baseline

Owner: `wdt-researcher`. Completed in WP-0.2 on 2026-12-13, extended in FU-5 on 2026-12-13 (pins table, decisions D-38 to D-44, research files R-1 to R-6), then kept current by a dependency refresh work package at each phase exit. Renovate runs in dashboard-only mode and opens no branches or pull requests (D-24); its dashboard issue lists the available updates.

Rules for reading this file:

- Every row was checked on 2026-12-13 (the "Checked" column repeats it). A source key such as `[S1]` points to the Sources section at the end, which holds the URL.
- "Latest stable" means no alpha, beta, rc or milestone tag. Release dates for Maven artifacts are the `Last-Modified` header of the published POM; for crates and npm packages they are the registry publish time.
- A minSdk value for an AndroidX artifact was read from the `AndroidManifest.xml` inside the AAR of that exact version, not inferred. The scan covered every stable version of the artifact. Where an artifact is a plain JAR (no manifest), the row says so and the API 19 claim is limited to what was checked.
- Rows or cells marked "unverified" say why. They are repeated in the report to the orchestrator.

## Pins

Every deviation from the latest stable version, under D-38. The kinds are: platform pin (an old OS needs an older version), compatibility pin (a vendor or peer range ends below the latest stable) and pre-release exception (no stable release meets a hard requirement; exact version; build or test tool, or code that never runs in the shipped apps). Latest-stable dates are those of the checks in this file. The dependency refresh work package re-examines every row at each phase exit.

| Artifact | Pinned to | Kind | Reason | Exit condition | Decision | Source |
|---|---|---|---|---|---|---|
| androidx.core (core, core-ktx) | 1.13.1 (latest stable 1.19.1) | Platform, legacy flavor only | Newest version with manifest minSdk 19; 1.15.0 and later need 21 or higher | Legacy flavor raises minSdk or is dropped | D-03 | [S17] |
| androidx.activity | 1.9.3 (latest 1.13.0) | Platform, legacy only | Newest with minSdk 19; 1.10.0 needs 21 | Same | D-03 | [S17] |
| androidx.appcompat | 1.6.1 (latest 1.8.0) | Platform, legacy only | Newest with minSdk 19; 1.7.0 needs 21 | Same | D-03 | [S17] |
| com.google.android.material | 1.12.0 (latest 1.14.0) | Platform, legacy only | Newest with minSdk 19; 1.13.0 needs 21 | Same | D-03 | [S17] |
| androidx.constraintlayout | 2.1.4 (latest 2.2.2) | Platform, legacy only | Newest with minSdk 14; 2.2.0 needs 21 | Same | D-03 | [S17] |
| androidx.recyclerview | 1.3.2 (latest 1.4.0) | Platform, legacy only | Newest with minSdk 14; 1.4.0 needs 21 | Same | D-03 | [S17] |
| androidx.fragment | 1.7.1 (latest 1.9.1) | Platform, legacy only | Newest with minSdk 19; 1.8.0 needs 21 | Same | D-03 | [S17] |
| androidx.lifecycle (runtime, viewmodel) | 2.8.7 (latest 2.11.1) | Platform, legacy only | Newest with minSdk 19; 2.9.0 needs 21 | Same | D-03 | [S17] |
| androidx.multidex | 2.0.1 (latest 2.0.1) | none | Not a pin: it is the latest stable; listed because only the legacy flavor uses it | n/a | D-03 | [S17] |
| Android Gradle Plugin | 9.4.1 (latest stable 9.5.3) | Compatibility | Kotlin Gradle plugin 2.5.0 documents AGP 8.8.2 to 9.4.1 | WP-0.3 adopts 9.5.3 when the full acceptance passes with it (D-39); otherwise a Kotlin release that documents AGP 9.5 | D-39 | [S4], [S5], [S6] |
| Gradle | 9.8.1 (latest 9.9.4) | Compatibility | Kotlin Gradle plugin 2.5.0 documents Gradle 8.14 to 9.8.1; AGP 9.4 needs 9.6.0 or newer | Tried at a dependency refresh, after the AGP step | D-39 | [S6], [S7] |
| JDK (Gradle, toolchain, CI, `jvm-peer`) | 17 (JDK 21 and 25 are inside Gradle's range) | Compatibility | AGP 9.4 and 9.5 name 17 as minimum and default, the only JDK with a vendor statement; one JDK keeps the F-Droid reproducible build simple | AGP release notes that name a newer default, or a refresh that proves the full build on a newer LTS | D-39 | [S4], [S5], [S8] |
| Android SDK Build-Tools | 36.0.0 | Compatibility | AGP 9.4 and 9.5 minimum and default. Whether a newer Build-Tools release exists was not checked | AGP release notes that raise the minimum | D-39 | [S4], [S5] |
| typescript (npm) | 6.0.3, newest 6.0.x patch (npm `latest` is 7.0.2) | Compatibility | `@angular/compiler-cli` 22.3.3 requires `>=6.0 <6.1` | First Angular release that accepts TypeScript 7 (Angular 23, expected June 2027) | D-44 | [S15], [S28] |
| detekt (`dev.detekt`) | 2.0.0-alpha.8 exact (newest stable 1.23.8 embeds Kotlin 2.0.21) | Pre-release exception, build tool | The stable line analyses with a Kotlin 2.0 front end, five minor versions behind the Kotlin 2.5 code; alpha.8 is built on Kotlin 2.5.0 | detekt 2.0.0 stable | D-40 | [S12], [S23] |
| specta | `=2.0.0-rc.29` | Pre-release exception, code that never runs in the app (derives only describe types for the export test) | No stable generator writes TypeScript without comments by an option; the newest stable specta (1.0.5, 2023) does not support this API | specta 2.0.0 stable, all three crates moved together | D-43 | binding-generator.md |
| specta-serde | `=0.0.16` | Pre-release exception | Same | Same | D-43 | binding-generator.md |
| specta-typescript | `=0.0.16` | Pre-release exception | Same | Same | D-43 | binding-generator.md |

Not pins: `bcprov-jdk15to18` 1.87 is the same version and classes as `bcprov-jdk18on` 1.87 (D-42); ktlint 2.0.0 and the other rows are the latest stable.

## Compatible toolchain set

This is the sourced fallback set: WP-0.3 first tries the AGP 9.5.3 candidate below and falls back to this set if that build fails. Every version in it lies inside the ranges the vendors document for each other, and each claim has its own source. It was not built on the research host (no Android SDK); WP-0.3 proves it by building the empty skeleton.

| Component | Version | Why this version | Source |
|---|---|---|---|
| Kotlin and Kotlin Gradle plugin | 2.5.0 (2026-12-02) | Latest stable. KGP 2.5.0 is documented for Gradle 8.14 to 9.8.1 and AGP 8.8.2 to 9.4.1. Declaring the plugin (through the serialization or Compose compiler plugin at 2.5.0) makes Gradle align KGP to it, because AGP only requires KGP 2.2.10 or higher | [S1], [S3], [S6] |
| Metro | 1.6.1 (2026-12-02) | Compatibility table: Kotlin 2.5.0 is supported from Metro 1.6.0 | [S2] |
| Android Gradle Plugin | 9.4.1 (2026-09-18) | Inside the AGP range documented for KGP 2.5.0 (up to 9.4.1). AGP 9.4 supports API level 37 as its maximum, so compileSdk and targetSdk 37 are allowed | [S5], [S6], [S9] |
| Gradle | 9.8.1 (2026-10-07) | AGP 9.4 needs Gradle 9.6.0 or newer; KGP 2.5.0 documents Gradle up to 9.8.1. 9.8.1 is the highest version that satisfies both documents | [S5], [S6], [S7] |
| JDK to run the build | 17 | AGP 9.4 minimum and default. Gradle 9.8 runs on JDK 17 | [S5], [S8] |
| SDK Build-Tools | 36.0.0 | AGP 9.4 minimum and default | [S5] |

### Latest-stable candidate (tried first by WP-0.3, dropped if the build fails)

| Component | Version | Status |
|---|---|---|
| Android Gradle Plugin | 9.5.3 (2026-11-25; 9.6.0 exists only as alpha) | Latest stable AGP. Supports API 37, needs Gradle 9.6.0 or newer, JDK 17, Build-Tools 36.0.0 [S4]. Not listed in the KGP 2.5.0 compatibility table (its AGP maximum is 9.4.1) [S6], so there is no source saying it works with Kotlin 2.5.0 |
| Gradle | 9.8.2 (2026-10-19) | Needed only if a patch fix is wanted. It is above the documented KGP maximum of 9.8.1 [S6], and no source gives a reason to prefer it over 9.8.1 for this project. The newest Gradle is 9.9.4 (2026-12-10), also outside the documented range [S7] |

Rule 7 (latest stable) favors this candidate. WP-0.3 builds the skeleton with AGP 9.5.3 and Gradle 9.8.1 first. If that build succeeds, the baseline moves to 9.5.3. If it fails, the sourced set above stays and the failure is recorded here. Trying Gradle 9.8.2 or 9.9.4 is a separate step after that. JDK 21 or 25 are inside Gradle's range [S8] but no source says AGP 9.4 or 9.5 was tested on them, so JDK 17 stays until a build proves otherwise. Open question OQ-1 is closed: JDK 17 everywhere (D-39).

## Toolchain

| Tool | Version | Date released | Checked | Source | Notes |
|---|---|---|---|---|---|
| Kotlin | 2.5.0 | 2026-12-02 | 2026-12-13 | [S1] | 2.4.21 (2026-10-08) is the last 2.4 patch. Support for 2.5 ends 2028-06-02 |
| Android Gradle Plugin | 9.4.1 in the compatible set; 9.5.3 is the latest stable and the candidate | 9.4.1: 2026-09-18, 9.5.3: 2026-11-25 (POM Last-Modified) | 2026-12-13 | [S4], [S5], [S10] | 9.5.0 was October 2026. The earlier planning value 9.5.0 is superseded. compileSdk 37 is the "maximum API level supported" by 9.4 and 9.5 |
| Gradle | 9.8.1 in the compatible set; 9.8.2 and 9.9.4 (newest) outside the documented Kotlin range | 9.8.1: 2026-10-07, 9.8.2: 2026-10-19, 9.9.4: 2026-12-10 | 2026-12-13 | [S7] | See the compatible set above |
| JDK for builds | 17 | n/a | 2026-12-13 | [S4], [S5], [S8] | AGP 9.4 and 9.5 minimum and default is 17 |
| compileSdk and targetSdk | 37 | n/a | 2026-12-13 | [S4], [S5] | AGP 9.4 and 9.5 both state "maximum API level supported is 37". The local network permission applies when targeting 37 (PLANNING_RESEARCH.md) |
| Android SDK Build-Tools | 36.0.0 | n/a | 2026-12-13 | [S4] | |
| Rust | 1.100.1 (stable channel) | 2026-11-27 (channel manifest date; the version string carries the build date 2026-11-25) | 2026-12-13 | [S13] | Edition 2024. The highest minimum Rust version among the crates below is 1.95 (specta-typescript, cargo-deny), so 1.100.1 satisfies all of them |
| Tauri (crate `tauri`) | 2.13.1 | 2026-12-12 | 2026-12-13 | [S14] | The earlier planning value 2.12.x is superseded. Minimum Rust 1.92. `@tauri-apps/cli` 2.13.1 and `@tauri-apps/api` 2.13.0 |
| Angular | 22.3.3 | 2026-12-09 (22.0.0 on 2026-06-03) | 2026-12-13 | [S15] | v23 expected June 2027. `@angular/cli` 22.3.1. Angular 22 requires TypeScript `>=6.0 <6.1` (see Frontend table) |
| Node.js | 26.15.0 "Lithium", Active LTS since 2026-10-28 | 2026-12-07 | 2026-12-13 | [S16] | Node 24 "Krypton" is in Maintenance since 2026-10-20 (end of life 2028-04-30). Angular 22 accepts Node `^22.22.3 \|\| ^24.15.0 \|\| >=26.0.0` [S15] |

## Android libraries

"Modern" is the latest stable and must have minSdk of 24 or lower (the modern flavor is minSdk 24, compileSdk 37). "Legacy pin" is the newest stable version whose manifest minSdk is at most 19. All AndroidX rows: license Apache-2.0, source [S17] for the scan method and the Google Maven URLs in the Sources section.

| Library | Modern version (minSdk) | Date | Legacy pin (minSdk 19) | Date | minSdk history from the manifest scan | Checked |
|---|---|---|---|---|---|---|
| androidx.core (core, core-ktx) | 1.19.1 (23) | 2026-09-23 | 1.13.1 (19) | 2024-05-01 | 14 until 1.12; 19 from 1.13.0; 21 from 1.15.0; 23 from 1.18.0 | 2026-12-13 |
| androidx.activity (activity, activity-ktx) | 1.13.0 (23) | 2026-03-11 | 1.9.3 (19) | 2024-10-16 | 19 from 1.9.0; 21 from 1.10.0; 23 from 1.12.0 | 2026-12-13 |
| androidx.appcompat | not used in modern (Compose) | n/a | 1.6.1 (19) | 2023-02-08 | 21 from 1.7.0; 23 from 1.8.0 (latest 1.8.0, 2026-08-12) | 2026-12-13 |
| com.google.android.material | not used in modern | n/a | 1.12.0 (19) | 2024-05-02 | 21 from 1.13.0; 23 from 1.14.0 (latest 1.14.0, 2026-05-13) | 2026-12-13 |
| androidx.constraintlayout | not used in modern | n/a | 2.1.4 (14) | 2022-05-19 | 21 from 2.2.0 (latest 2.2.2, 2026-07-29) | 2026-12-13 |
| androidx.recyclerview | not used in modern | n/a | 1.3.2 (14) | 2023-10-18 | 21 from 1.4.0 (latest 1.4.0, 2025-01-15) | 2026-12-13 |
| androidx.fragment (pulled in by activity or appcompat) | 1.9.1 (23) | 2026-09-23 | 1.7.1 (19) | 2024-05-14 | 19 from 1.7.0; 21 from 1.8.0; 23 from 1.9.0 | 2026-12-13 |
| androidx.lifecycle (runtime, viewmodel) | 2.11.1 (23) | 2026-11-19 | 2.8.7 (19) | 2024-10-30 | 19 from 2.7.0; 21 from 2.9.0; 23 from 2.10.0 | 2026-12-13 |
| androidx.lifecycle:lifecycle-runtime-compose | 2.11.1 (23) | 2026-11-19 | none (Compose is modern only) | n/a | 21 from 2.6.0; 23 from 2.10.0 | 2026-12-13 |
| Compose UI and foundation | 1.13.1 (24) | 2026-12-02 | none | n/a | 21 until 1.9; 23 from 1.10.0; 24 from 1.13.0. The 1.13 line is the first that equals the modern flavor minSdk of 24 | 2026-12-13 |
| Compose Material 3 | 1.5.0 (24) | 2026-11-19 | none | n/a | 21 until 1.4; 24 from 1.5.0 | 2026-12-13 |
| Compose Material 3 adaptive | 1.3.0 (23) | 2026-08-12 | none | n/a | 21 until 1.1; 23 from 1.2.0 | 2026-12-13 |
| androidx.navigation:navigation-compose (not used, D-41) | 2.10.2 (24) | 2026-09-23 | none | n/a | 21 until 2.9; 24 from 2.10.0 | 2026-12-13 |
| androidx.navigation3:navigation3-runtime (Navigation 3, decided in D-41) | 1.2.2 (24) | 2026-11-19 | none | n/a | 23 in 1.0 and 1.1; 24 from 1.2.0 | 2026-12-13 |
| androidx.navigation3:navigation3-ui (`NavDisplay`, D-41) | 1.2.2 (24) | 2026-11-19 | none | n/a | Manifest of 1.2.2 read; 1.3.0 exists only as alpha | 2026-12-13 |
| androidx.compose.material3.adaptive:adaptive-navigation3 (tablet scenes, D-41) | 1.3.0 (23) | 2026-08-12 | none | n/a | 1.4.0 exists only as alpha | 2026-12-13 |
| androidx.camera (camera-core, camera2, lifecycle, view) | 1.7.0 (24) | 2026-11-18 | none: use Camera API 1 on legacy. The newest CameraX with a manifest minSdk of at most 19 is 1.3.4 (2024-06-12), but CameraX documents API 21 as its floor, so it is not used | n/a | Manifests read 14 for 1.1 to 1.3 (declared lower than the library actually works on), 21 from 1.4.0, 23 from 1.5.0, 24 from 1.7.0 | 2026-12-13 |
| androidx.multidex | not needed (minSdk 24) | n/a | 2.0.1 (4) | 2019-09-21 | unchanged since 2.0.0 | 2026-12-13 |

Navigation is decided (D-41): the modern flavor renders the `presentation` back stack with Navigation 3 (`navigation3-ui` `NavDisplay`) and uses the Material 3 adaptive Navigation 3 artifact for tablet two-pane scenes. `navigation-compose` is not used. Artifact names, versions and minSdk were read from the AARs and POMs on 2026-12-13: `androidx.navigation3:navigation3-ui` 1.2.2 (minSdk 24, 2026-11-19), `androidx.navigation3:navigation3-runtime` 1.2.2 (minSdk 24), and `androidx.compose.material3.adaptive:adaptive-navigation3` 1.3.0 (minSdk 23, 2026-08-12). The POM of `adaptive-navigation3` 1.3.0 declares `navigation3-ui` 1.0.0 as a runtime dependency; declaring `navigation3-ui` 1.2.2 directly lets Gradle resolve the higher version (no source states that the pair was tested together, WP-2.5 proves it). All three satisfy the modern minSdk of 24 or lower.

Notes on the legacy flavor:

- Pinning only the direct dependency is not enough. Gradle raises a transitive dependency when another library asks for a higher version. The manifest merger fails the build when any library's minSdk is above 19, which is the guard; WP-0.3 should additionally use `strictly` constraints in `legacyLibs` for core, activity, fragment and lifecycle.
- AppCompat 1.6.1 was compiled against older compileSdk values; building with compileSdk 37 is allowed.
- Roborazzi and Robolectric run on the JVM (they do not run on an API 19 device), so their own minSdk does not bind the legacy flavor.

## Other Android and JVM libraries

| Library | Version | Date | License | Works on API 19 (legacy) | Works on API 24+ (modern) | Checked | Source | Notes |
|---|---|---|---|---|---|---|---|---|
| Metro (`dev.zacsweers.metro` compiler plugin and runtime) | 1.6.1 | 2026-12-02 | Apache-2.0 | Yes in principle: compile-time, no runtime reflection. Not run on a device by this research | Yes | 2026-12-13 | [S2], [S18] | Supports Kotlin 2.5.0 from 1.6.0 |
| kotlinx.coroutines (core, android) | 1.11.0 | 2026-05-07 | Apache-2.0 | Unverified from a primary source: no manifest and no stated API floor. Checked facts: class files are Java 8 (major 52) and reference no `java.util.function` or `java.util.stream`, so D8 desugaring suffices. A run on an API 19 emulator is needed (WP-0.S1) | Yes | 2026-12-13 | [S18], [S19] | Built on Kotlin 2.2.20 per its change log |
| kotlinx.serialization (json) | 1.13.0 | 2026-11-11 | Apache-2.0 | Same status as coroutines: class files major 52, no `java.util.function` or `stream` references; emulator run still needed | Yes | 2026-12-13 | [S18], [S20] | Built on Kotlin 2.4.10 per its change log |
| BouncyCastle `bcprov-jdk18on` | 1.87 | 2026-11-11 | Bouncy Castle Licence (MIT-style) | Fallback only (D-42): tried if `bcprov-jdk15to18` fails on the API 19 emulator | Yes | 2026-12-13 | [S18], [S21] | Contains `Blake3Digest`, `ChaCha20Poly1305`, X25519 (checked in the JAR) |
| BouncyCastle `bcprov-jdk15to18` (recommended, D-42) | 1.87 | 2026-11-12 | Bouncy Castle Licence (MIT-style) | Class files are Java 5 (major 49); safest bytecode for API 19. WP-0.S1 runs it on the API 19 emulator | Yes (same artifact in the shared `core/crypto` module) | 2026-12-13 | [S18], [S21] | Same 1.87 version, same classes as `bcprov-jdk18on`, so not a rule 7 deviation |
| BLAKE3 for Kotlin | `bcprov` 1.87 `org.bouncycastle.crypto.digests.Blake3Digest` (present in both JARs) | 2026-11-11 | Bouncy Castle Licence | Present; throughput on API 19 is for WP-0.S1 | Present | 2026-12-13 | [S21] | No separate artifact needed |
| ZXing core (`com.google.zxing:core`) | 3.5.4 | 2025-11-11 | Apache-2.0 | Class files major 52 and no `StandardCharsets`, `function` or `stream` references; pure Java, no Android manifest | Yes | 2026-12-13 | [S18] | Newest tag on Maven Central is 3.5.4 |
| Roborazzi (`io.github.takahirom.roborazzi`) | 1.82.0 | 2026-12-13 (published the day of the check) | Apache-2.0 | JVM tests only | JVM tests only | 2026-12-13 | [S18], [S22] | 1.81.0 was 2026-12-02; consider waiting for 1.82.1 |
| Robolectric | 4.18.1 | 2026-11-18 | MIT | JVM tests only | JVM tests only | 2026-12-13 | [S18], [S22] | 4.19-beta-1 exists, not stable |
| detekt | 2.0.0-alpha.8 exact (2026-12-11, coordinates `dev.detekt`, built with Kotlin 2.5.0). Newest stable 1.23.8 (2025-02-21) is built with Kotlin 2.0.21 | see left | Apache-2.0 | Build tool | Build tool | 2026-12-13 | [S12], [S23] | Pre-release exception in the Pins table (D-40) |
| ktlint (`io.github.ktlint.core:ktlint-cli`, group changed from `com.pinterest.ktlint`) | 2.0.0 | 2026-12-07 | MIT | Build tool | Build tool | 2026-12-13 | [S24] | Built on Kotlin 2.5.0. The last release under the old group is 1.8.0 (2025-11-14). Java 8 and 11 dropped |
| ktlint Gradle plugin (`org.jlleitschuh.gradle.ktlint`) | 15.0.1 | 2026-12-10 | MIT (`LICENSE.txt` in the repository at tag v15.0.1, "Copyright (c) 2023 Jonathan Leitschuh"; GitHub licence API reports MIT; the POM has no license element) | Build tool | Build tool | 2026-12-13 | [S25], [S35] | The `ktlintCheck` task in CLAUDE.md comes from this plugin. It supports ktlint 2.x: `Configurations.kt` in the 15.0.1 sources JAR picks the group `io.github.ktlint.core` for every major version above 1, and the change log of 15.0.0 lists "Ktlint 2.x support" and "target final release of ktlint 2.0.0". The plugin's default is ktlint 1.8.0 (`KtlintExtension.kt`, property `version`), so the build must set `ktlint { version.set("2.0.0") }`. The plugin needs Gradle 8.5 or newer, Kotlin 1.9.25 or newer and a daemon on JDK 17 or newer, which matches D-39 |
| desugar_jdk_libs (`com.android.tools:desugar_jdk_libs`) | 2.1.5 | 2025-02-25 | GNU GPL v2 with the Classpath Exception (read from the POM) | Needed only if `java.time` or other Java 8 APIs are used on API 19 | Not needed | 2026-12-13 | [S17] | Not named by the plan. Listed as an option; flagged because the license is not Apache-2.0 or MIT |

### BouncyCastle artifact decision for API 19

Decided in D-42: `org.bouncycastle:bcprov-jdk15to18` 1.87 in `core/crypto`, for both flavors and for `jvm-peer`, using only the lightweight `org.bouncycastle.crypto.*` API. This replaces the WP-0.2 recommendation of `bcprov-jdk18on`.

Both artifacts are published at 1.87 with the same classes (BLAKE3, ChaCha20-Poly1305, X25519 confirmed in both JARs). The difference found in the JARs: `jdk18on` is Java 8 bytecode and is multi-release (`Multi-Release: true`, 235 entries under `META-INF/versions`); `jdk15to18` is Java 5 bytecode with execution environment J2SE-1.5 and no versioned entries. Neither references `java.util.function` or `java.util.stream`. WP-0.S1 runs the vectors on the API 19 emulator and checks that the classes come from the app and not from a copy inside the platform; if `jdk15to18` fails there, `bcprov-jdk18on` is tried and D-42 is superseded. BouncyCastle's own statement about Android support could not be read (the bouncycastle.org download page timed out), so the choice rests on JAR inspection and the emulator test, not on a vendor statement.

## Android resource locales (D-48)

The AGP 9 setting that limits the packaged resource locales is `androidResources.localeFilters`, a `MutableSet<String>` on `ApplicationAndroidResources`, added in AGP 8.8.0 and present in the AGP 9.4 DSL reference. Its description: "Specifies a list of locales that resources will be kept for ... Any resources for locales not specified are not included in the build." It replaces `resourceConfigurations` (`defaultConfig`, `BaseFlavor`; "Deprecated in 8.8.0": "Support for resource configurations will be removed. For language resource configurations in applications, use androidResources.localeFilters") and `resConfig` and `resConfigs` (deprecated since 7.0.0). Example from the reference: `android { androidResources { localeFilters += listOf("en-rGB", "fr") } }`. Locale format: a two-letter ISO 639-1 code with an optional region as `-rUS`, or a BCP-47 tag such as `b+sr+Latn+RS`. For WDT the set is `en`, `ru` and `uk` (WP-0.3 chooses between `en` and `en-rUS` by inspecting the generated list). `generateLocaleConfig` sits on the same object (added 8.1.0). Both settings are in the `app` module and cover both flavors.

Unverified: whether `localeFilters` alone limits the list that `generateLocaleConfig` writes (the reference does not say; D-48 already has a fallback if the generated list contains other locales), and that the setting is unchanged in AGP 9.5.3 (the 9.5 DSL reference page was not available; the 9.0 and 9.4 references contain it).

## Rust crates

All crate rows were read from the crates.io API (newest non-yanked, non-prerelease version, its publish date, its license field, its `rust-version`). Source [S26] unless noted. Checked 2026-12-13.

| Crate | Version | Released | License | Minimum Rust | Notes |
|---|---|---|---|---|---|
| tokio | 1.54.2 | 2026-12-11 | MIT | 1.85 | |
| tokio-stream | 0.1.19 | 2026-07-22 | MIT | 1.71 | |
| futures | 0.3.34 | 2026-08-11 | MIT OR Apache-2.0 | 1.71 | |
| snow | 0.10.3 | 2026-12-01 | Apache-2.0 OR MIT | 1.87 | Noise XX |
| blake3 | 1.8.9 | 2026-12-01 | CC0-1.0 OR Apache-2.0 OR Apache-2.0 WITH LLVM-exception | none stated | CC0 is public-domain dedication, acceptable |
| bon | 3.10.3 | 2026-10-23 | MIT OR Apache-2.0 | 1.88 | Builders |
| syn | 3.0.10 | from the lock file (WP-0.4d) | MIT OR Apache-2.0 | | Dev-dependency of `wdt-ipc-contract` only, features `full` and `visit`, for the contract guard tests; already locked through `bon-macros`, latest per `cargo search` on 2026-12-14 |
| proc-macro2 | 1.0.107 | from the lock file (WP-0.4d) | MIT OR Apache-2.0 | | Dev-dependency of `wdt-ipc-contract` only, feature `span-locations` for line numbers in guard messages; never reaches shipped builds |
| thiserror | 2.0.21 | 2026-09-23 | MIT OR Apache-2.0 | 1.77 | |
| serde | 1.0.230 | 2026-12-08 | MIT OR Apache-2.0 | 1.71 | |
| serde_json | 1.0.157 | 2026-12-07 | MIT OR Apache-2.0 | 1.71 | |
| rusqlite | 0.44.0 | 2026-12-10 | MIT | 1.89 | Use the `bundled` feature (D: rusqlite). The bundled SQLite is public domain. sqlx is not chosen by the decisions |
| tracing | 0.1.44 | 2025-12-18 | MIT | 1.65 | |
| tracing-subscriber | 0.3.23 | 2026-03-13 | MIT | 1.65 | |
| socket2 | 0.6.7 | 2026-12-11 | MIT OR Apache-2.0 | 1.70 | Named in CROSS_LANGUAGE_NETWORKING.md |
| zbus | 6.6.0 | 2026-11-30 | MIT | 1.89 | Linux D-Bus |
| windows | 0.101.0 | 2026-11-30 | MIT OR Apache-2.0 | 1.85 | Win32 and WinRT |
| keyring | 4.2.0 | 2026-08-29 | MIT OR Apache-2.0 | 1.88 | OS keychain |
| tauri | 2.13.1 | 2026-12-12 | Apache-2.0 OR MIT | 1.92 | |
| tauri-build | 2.8.1 | 2026-12-12 | Apache-2.0 OR MIT | 1.92 | |
| tauri-plugin-single-instance | 2.5.5 | 2026-10-28 | Apache-2.0 OR MIT | 1.90 | No npm package (Rust only) |
| tauri-plugin-autostart | 2.7.0 | 2026-10-01 | Apache-2.0 OR MIT | 1.90 | |
| tauri-plugin-notification | 2.8.1 | 2026-11-10 | Apache-2.0 OR MIT | 1.90 | |
| tauri-plugin-global-shortcut | 2.4.1 | 2026-10-10 | Apache-2.0 OR MIT | 1.90 | |
| tauri-plugin-dialog | 2.9.0 | 2026-11-30 | Apache-2.0 OR MIT | 1.94 | |
| tauri-plugin-deep-link | 2.6.3 | 2026-10-28 | Apache-2.0 OR MIT | 1.90 | |
| tauri-plugin-window-state | 2.5.1 | 2026-11-30 | Apache-2.0 OR MIT | 1.94 | |
| turmoil | 0.7.2 | 2026-04-24 | MIT | none stated | Candidate for the simulation layer (WP-0.7 decides). Newest release is 8 months old |
| proptest | 1.12.0 | 2026-10-10 | MIT OR Apache-2.0 | 1.88 | Property tests |
| criterion | 0.8.2 | 2026-02-04 | Apache-2.0 OR MIT | 1.86 | Not named in an agent file; the agent files only say "throughput benchmarks". Listed as the usual benchmark crate |
| clap | 4.6.10 | 2026-11-24 | MIT OR Apache-2.0 | 1.85 | For `wdt-cli`; not named by the plan, listed for completeness |
| specta | 2.0.0-rc.29 exact (pre-release exception, Pins table, D-43; no stable 2.x; the newest stable on crates.io is 1.0.5 from 2023-07-17) | 2026-12-08 | MIT | 1.95 | See binding-generator.md. Derives live in `wdt-ipc-contract` |
| specta-typescript | 0.0.16 exact (Pins table) | 2026-12-08 | MIT | 1.95 | Chosen generator, pre-1.0 |
| specta-serde | 0.0.16 exact (Pins table) | 2026-12-08 | MIT | 1.95 | Serde-aware formatter |
| ts-rs | 12.0.1 | 2026-01-31 | MIT | 1.78 | Rejected, see binding-generator.md |
| tauri-specta | 2.0.0-rc.30 (stable 1.0.2 is for Tauri 1, 2023-05-18) | 2026-12-09 | MIT | none stated | Rejected, see binding-generator.md |

The rows for bon, blake3, clap, futures, rusqlite (feature `bundled`), serde (feature `derive`), serde_json, snow, thiserror, tokio, tokio-stream and the three specta crates match the dependency versions that WP-0.4a wrote into `desktop/Cargo.toml`; on 2026-12-13 each was still the newest stable release (the exact pins for the specta crates are in the Pins table).

Command-line tools for Rust (not crates linked into the product; cargo-deny is in the test infrastructure table below):

| Tool | Version | Released | License | Source | Checked |
|---|---|---|---|---|---|
| tauri-driver (WebDriver server for Tauri smoke tests, TEST_STRATEGY.md line 16) | 2.2.0 | 2026-11-28 | Apache-2.0 OR MIT | [S26] | 2026-12-13 |
| cargo-tauri CLI (`@tauri-apps/cli`) | 2.13.1 | 2026-12-12 | Apache-2.0 OR MIT | [S28] | 2026-12-13 |

## Dependencies from the research files R-4, R-5 and R-6

Status column: adopted means a decision names it (D-46, D-47, D-48); the other rows are not adopted.

Versions and licenses read from the crates.io API and the npm registry on 2026-12-13 ([S26], [S28]). Details and the reasons are in `docs/research/R-4-tauri-frameless-window.md`, `R-5-sleep-inhibit.md` and `R-6-localization-tooling.md`.

| Item | Version | Released | License | Used for | Notes |
|---|---|---|---|---|---|
| @angular/localize | 22.3.3 | 2026-12-09 | MIT | Adopted (D-48): runtime translation loading, same version as `@angular/core` | Same version as the other `@angular/*` packages |
| fluent-bundle | 0.16.0 | 2025-05-22 | Apache-2.0 OR MIT | Adopted (D-48): backend strings | |
| fluent-langneg | 0.14.2 | 2025-10-23 | Apache-2.0 OR MIT | Adopted (D-48): locale negotiation | 0.13.1 (2025-10-24) is a backport release; 0.14.2 is the newest stable by version |
| unic-langid | 0.9.6 | 2025-05-09 | MIT OR Apache-2.0 | Adopted (D-48): language identifiers | |
| fluent-syntax | 0.12.0 | 2025-05-22 | Apache-2.0 OR MIT | Adopted (D-48): parity test that parses the `.ftl` files | |
| sys-locale | 0.3.2 | 2024-11-01 | MIT OR Apache-2.0 | Adopted (D-48): system language on desktop | Newest release is 2 years old |
| tauri-bundler | 2.11.1 | 2026-12-12 | Apache-2.0 OR MIT | NSIS installer languages (D-48; MSI stays English) | Reached through the Tauri CLI |
| tauri-runtime-wry | 2.14.0 | 2026-12-12 | Apache-2.0 OR MIT | Window drag, resize and shadow behavior (D-46) | Transitive of `tauri` |
| tao | 0.38.0 | 2026-11-24 | Apache-2.0 only | Window handling, transitive of `tauri` | Apache-2.0 only, not dual-licensed (crates.io license field); allowed by D-44 and stated in D-46. Do not label it "MIT OR Apache-2.0" in notices |
| wry | 0.58.2 | 2026-11-26 | Apache-2.0 OR MIT | WebView | Transitive of `tauri` |
| gdk (gtk3-rs) | 0.19.0 | 2026-09-08 | MIT | Adopted as a direct dependency of `wdt-window-chrome` on Linux (D-46): `gdk::Window::show_window_menu` | Must stay on the same series as the `gtk` that `tauri-runtime-wry` uses (0.19 today), so the app links one copy; move it together with `tauri` |
| gtk (gtk3-rs) | 0.19.0 | 2026-09-08 | MIT | Transitive of `tao` and `wry` | Not a direct dependency |
| webkit2gtk | 3.1.0 | 2026-12-02 | MIT | Linux WebView | Transitive |
| ashpd | 0.14.3 | 2026-11-21 | MIT | Not adopted (D-47: "`ashpd` is not added") | D-47 and D-46 use the XDG portal (Inhibit, Settings) through `zbus` 6.6.0 (2026-11-30, MIT, already listed), on one shared connection. The fallback when no portal answers is a logind `idle` inhibitor in `block` mode on the system bus, held as an open file descriptor |
| tauri-plugin-snap-layout | 1.0.9 | 2026-06-14 | MIT | Reference implementation; becomes the dependency only if the own implementation fails the Windows 11 checks of WP-0.S6 (D-46) | Single maintainer |
| tauri-plugin-frame | 1.1.8 | 2026-05-17 | MIT | Not used (D-46) | Draws its own caption buttons |
| tauri-plugin-window-controls | 0.2.1 | 2026-09-02 | MIT | Not used (D-46) | Draws its own caption buttons |
| tauri-plugin-decorum | 1.1.1 | 2024-09-22 | MIT | Not used (D-46) | Runs the `dconf` command; last release 2024 |
| window-vibrancy | 0.8.1 | 2026-09-22 | Apache-2.0 OR MIT | Not needed | Listed to record the decision |

## Frontend packages

All rows read from the npm registry. Source [S28]. Checked 2026-12-13.

| Package | Version | Released | License | Engines or peers | Notes |
|---|---|---|---|---|---|
| @angular/core, common, compiler and the rest of `@angular/*` | 22.3.3 | 2026-12-09 | MIT | Node `^22.22.3 \|\| ^24.15.0 \|\| >=26.0.0` | |
| @angular/cdk | 22.3.3 | 2026-12-10 | MIT | `@angular/core`, `common`, `forms`, `platform-browser` `^22.0.0 \|\| ^23.0.0`; rxjs `^6.5.3 \|\| ^7.4.0` | |
| @angular/cli, @angular/build | 22.3.1 | 2026-12-09 | MIT | Node `^22.22.3 \|\| ^24.15.0 \|\| >=26.0.0`; `@angular/build` accepts vitest `^4.0.8 \|\| ^5.0.0` | |
| typescript | 6.0.3 for Angular 22 (npm `latest` is 7.0.2, 2026-07-08) | 2026-04-16 for 6.0.3 | Apache-2.0 | `@angular/compiler-cli` 22.3.3 requires `>=6.0 <6.1` | Compatibility pin (Pins table, D-44): Angular 22 rejects TypeScript 7 |
| rxjs | 7.8.2 | 2025-02-22 | Apache-2.0 | none declared | `latest` tag is 7.8.2; 9.0.0-beta.1 is only on `next`. Observer style (rule 5) uses 7.8.2 |
| @tauri-apps/api | 2.13.0 | 2026-11-28 | Apache-2.0 OR MIT | none declared | The Rust crate is 2.13.1; keep the same minor |
| @tauri-apps/plugin-autostart | 2.7.0 | 2026-10-01 | MIT OR Apache-2.0 | none declared | Same version as the crate |
| @tauri-apps/plugin-notification | 2.8.1 | 2026-11-10 | MIT OR Apache-2.0 | none declared | |
| @tauri-apps/plugin-global-shortcut | 2.4.1 | 2026-10-10 | MIT OR Apache-2.0 | none declared | |
| @tauri-apps/plugin-dialog | 2.9.0 | 2026-11-30 | MIT OR Apache-2.0 | none declared | |
| @tauri-apps/plugin-deep-link | 2.6.3 | 2026-10-28 | MIT OR Apache-2.0 | none declared | |
| @tauri-apps/plugin-window-state | 2.5.1 | 2026-11-30 | MIT OR Apache-2.0 | none declared | |
| vitest | 5.1.2 | 2026-11-25 | MIT | Node `^22.12.0 \|\| ^24.0.0 \|\| >=26.0.0` | Accepted by `@angular/build` |
| @playwright/test | 1.66.0 | 2026-12-10 | Apache-2.0 | Node 20 or newer | |
| jsdom | 31.3.0 | 2026-12-13 | MIT | Node `^22.22.2 \|\| ^24.15.0 \|\| >=26.0.0`; optional peer `@napi-rs/canvas` `^1.0.13` | Only if vitest needs it; not named by the plan |
| tslib | 2.9.1 | from WP-0.4b lock file | 0BSD | none declared | Angular runtime helper; added by the orchestrator from WP-0.4b, release date to be re-checked at the next refresh |
| eslint | 10.17.0 | from WP-0.4b lock file | MIT | | Lint; release date to be re-checked at the next refresh |
| @eslint/js | 10.0.1 | from WP-0.4b lock file | MIT | | Listed explicitly next to eslint |
| typescript-eslint | 8.75.0 | from WP-0.4b lock file | MIT | | |
| angular-eslint | 22.8.0 | from WP-0.4b lock file | MIT | | |
| prettier | 3.10.2 | from WP-0.4b lock file | MIT | | `htmlWhitespaceSensitivity: strict` keeps i18n messages intact (WP-0.4b) |
| @types/node | 26.6.12 | from WP-0.4b lock file | MIT | | |
| caniuse-lite | transitive (lock file) | | CC-BY-4.0 | | Build-time browser data through the Angular build, not bundled; not on the D-44 license list, WP-0.5 allow list must decide |
| style-dictionary | 5.8.0 | 2026-11-03 | Apache-2.0 | Node 22 or newer | DESIGN_TOKENS.md says "Style Dictionary 4": the latest is 5.x (D-44). Header comment: the file option `showFileHeader: false` removes it. Tested with 5.8.0 on 2026-12-13 (`css/variables`, `json/nested`, `javascript/es6`, `typescript/es6-declarations`, W3C `$type` and `$value` tokens): all four outputs had no `//` or `/*`; without the option `css/variables` starts with `/** Do not edit directly, this file was auto-generated. */`. Source: `lib/common/formatHelpers/fileHeader.js` ("showFileHeader is true by default"). Reading of the real `design/tokens.json` is for WP-0.6 |
| lucide (core, `lucide` 1.91.0, ISC) and `@lucide/angular` 1.91.0 (peer `@angular/core >=17`) | not used | 2026-12-12 | ISC | | DESIGN_TOKENS.md section 4 says icons come from the owner's Figma set in `design/icons/`, not from lucide. The old `lucide-angular` 1.0.0 only lists Angular 13 to 21 as peers. No row needed unless the owner confirms lucide |

## Fonts and test infrastructure

| Item | Version | Released | License | Source | Checked | Notes |
|---|---|---|---|---|---|---|
| Inter | 4.1 | 2024-11-16 | SIL OFL 1.1 | [S29] | 2026-12-13 | Reserved Font Name "Inter". Bundled in the apps; cannot be sold on its own. Not Apache or MIT, flagged below |
| JetBrains Mono | 2.304 | 2023-01-14 | SIL OFL 1.1 | [S30] | 2026-12-13 | No newer release since 2023 |
| Toxiproxy (server and CLI) | 2.13.0 | 2026-10-14 | MIT | [S31] | 2026-12-13 | Faults named in PLANNING_RESEARCH.md are in 2.x |
| cargo-deny | 0.22.3 | 2026-12-03 | MIT OR Apache-2.0 | [S27] | 2026-12-13 | |
| actionlint (CI workflow linter, wdt-devops-engineer.md) | 1.7.12 | 2026-03-30 | MIT | [S33] | 2026-12-13 | Release is 8 months old; no newer release found |
| winapp CLI (`@microsoft/winappcli`, Windows package identity for Tauri, wdt-devops-engineer.md) | 0.8.0 | 2026-11-07 | MIT | [S34] | 2026-12-13 | Pre-1.0. Microsoft's Tauri guide is cited in PLANNING_RESEARCH.md |
| Renovate (`renovate` on npm) | 45.32.2 | 2026-12-13 | AGPL-3.0-only (npm package license field) | [S28], [S32] | 2026-12-13 | Dashboard-only mode (D-24). Run it as the hosted app or a CI tool; do not vendor or link its code |

## Generated lock file header

`desktop/Cargo.lock` begins with Cargo's own two lines, `# This file is automatically @generated by Cargo.` and `# It is not intended for manual editing.`. Cargo writes them on every run and offers no option to turn them off. The style gate does not scan `Cargo.lock`, so rule 1 is not violated by project code; this note records the exception (CODING_STYLE.md section 2 asks for it). Checked in `desktop/Cargo.lock` on 2026-12-13.

## License flags

| Item | License | Why it matters | Recommendation |
|---|---|---|---|
| Renovate | AGPL-3.0-only | The npm package declares AGPL-3.0-only. WDT does not link or ship Renovate, it only runs it as a tool that reads the repository, so the product stays Apache-2.0 or MIT. The risk is operational: a copy of the Renovate code placed in the repository or modified and served would trigger AGPL duties | Run it as the hosted Renovate GitHub app or as an unmodified container in CI. Keep it out of `package.json` dependencies. The architect or owner should confirm this reading |
| Inter, JetBrains Mono | SIL OFL 1.1 | Not Apache-2.0 or MIT. Allows bundling and redistribution inside software; forbids selling the font alone and reuse of the Reserved Font Name for modified versions | Acceptable for bundling unmodified. Include the OFL text in the third-party notices. Do not rename or subset-and-rename without checking the Reserved Font Name clause |
| desugar_jdk_libs | GPL v2 with the Classpath Exception (POM) | Only needed if Java 8 library APIs are used on API 19 | Not planned. If it is ever needed, the architect decides; the Classpath Exception normally allows linking, but this is a copyleft family license |
| BouncyCastle | Bouncy Castle Licence (MIT-style) | Permissive | None |
| blake3 | CC0 OR Apache-2.0 OR Apache-2.0 with LLVM exception | Permissive | None |
| specta, specta-typescript, tauri-specta, ts-rs, rusqlite, tokio, zbus, turmoil, ktlint Gradle plugin, gtk and gdk, webkit2gtk, ashpd (not adopted) | MIT | Permissive | None |
| tao | Apache-2.0 only | Permissive; not dual-licensed | None. Record the license correctly in third-party notices |
| GPL or LGPL in any other row | none found | | rquickshare (GPL-3.0) stays out, as decided in D-18 |

## Sources

All pages and endpoints below were fetched on 2026-12-13.

- [S1] Kotlin releases: https://kotlinlang.org/docs/releases.html
- [S2] Metro Kotlin compatibility table: https://raw.githubusercontent.com/ZacSweers/metro/main/docs/compatibility.md (site: https://zacsweers.github.io/metro/); change log with 1.6.1 dated 2026-12-02: https://raw.githubusercontent.com/ZacSweers/metro/main/CHANGELOG.md
- [S3] Built-in Kotlin and KGP version rules: https://developer.android.com/build/migrate-to-built-in-kotlin
- [S4] AGP 9.5 release notes (compatibility table: Gradle 9.6.0, Build-Tools 36.0.0, JDK 17, API 37): https://developer.android.com/build/releases/gradle-plugin
- [S5] AGP 9.4 release notes (same table): https://developer.android.com/build/releases/past-releases/agp-9-4-0-release-notes
- [S6] Kotlin Gradle plugin compatibility table (Kotlin 2.5.0: Gradle 8.14 to 9.8.1, AGP 8.8.2 to 9.4.1): https://kotlinlang.org/docs/gradle-configure-project.html
- [S7] Gradle release list (9.9.4, 9.8.2, 9.8.1, 9.6.x with build times): https://services.gradle.org/versions/all and https://services.gradle.org/versions/current
- [S8] Gradle Java compatibility and embedded Kotlin: https://docs.gradle.org/current/userguide/compatibility.html
- [S9] AGP versions on Google Maven: https://dl.google.com/android/maven2/com/android/tools/build/gradle/maven-metadata.xml
- [S10] Same file as [S9]: 9.5.3 is the newest 9.5, 9.6.0-alpha09 the newest overall.
- [S11] Kotlin 2.5.0 artifacts on Maven Central: https://repo1.maven.org/maven2/org/jetbrains/kotlin/kotlin-gradle-plugin/maven-metadata.xml
- [S12] detekt compatibility table (alpha.8 built with Kotlin 2.5.0, 1.23.8 with 2.0.21): https://detekt.dev/docs/introduction/compatibility
- [S13] Rust stable channel manifest (1.100.1, manifest 2026-11-27, build date 2026-11-25): https://static.rust-lang.org/dist/channel-rust-stable.toml
- [S14] crates.io API for `tauri`: https://crates.io/api/v1/crates/tauri
- [S15] npm registry for Angular: https://registry.npmjs.org/@angular/core, https://registry.npmjs.org/@angular/compiler-cli/latest, https://registry.npmjs.org/@angular/build/latest
- [S16] Node.js release schedule: https://raw.githubusercontent.com/nodejs/Release/main/schedule.json and https://nodejs.org/dist/index.json
- [S17] Google Maven metadata and AARs, read per artifact as `https://dl.google.com/android/maven2/<group path>/<artifact>/maven-metadata.xml` and `.../<version>/<artifact>-<version>.aar` (manifest) and `.pom` (Last-Modified date). Artifacts: androidx/core/core, androidx/activity/activity, androidx/appcompat/appcompat, com/google/android/material/material, androidx/constraintlayout/constraintlayout, androidx/recyclerview/recyclerview, androidx/fragment/fragment, androidx/lifecycle/lifecycle-runtime, lifecycle-viewmodel, lifecycle-runtime-compose, androidx/compose/ui/ui, androidx/compose/foundation/foundation, androidx/compose/material3/material3, androidx/compose/material3/adaptive/adaptive, androidx/navigation/navigation-compose, androidx/navigation3/navigation3-runtime, androidx/camera/camera-core, camera-camera2, camera-lifecycle, camera-view, androidx/multidex/multidex, com/android/tools/desugar_jdk_libs. Background: https://developer.android.com/jetpack/androidx/versions
- [S18] Maven Central metadata and POMs: https://repo1.maven.org/maven2/ (kotlinx-coroutines, kotlinx-serialization-json, dev/zacsweers/metro, org/bouncycastle, com/google/zxing/core, io/github/takahirom/roborazzi, org/robolectric, dev/detekt, io/github/ktlint/core)
- [S19] kotlinx.coroutines change log: https://raw.githubusercontent.com/Kotlin/kotlinx.coroutines/master/CHANGES.md
- [S20] kotlinx.serialization change log: https://raw.githubusercontent.com/Kotlin/kotlinx.serialization/master/CHANGELOG.md
- [S21] Bouncy Castle JARs inspected locally: https://repo1.maven.org/maven2/org/bouncycastle/bcprov-jdk18on/1.87/ and https://repo1.maven.org/maven2/org/bouncycastle/bcprov-jdk15to18/1.87/
- [S22] Release pages: https://github.com/takahirom/roborazzi/releases/tag/1.82.0 and https://github.com/robolectric/robolectric/releases/tag/robolectric-4.18.1
- [S23] detekt release: https://github.com/detekt/detekt/releases/tag/v1.23.8; Maven metadata for `dev.detekt`: https://repo1.maven.org/maven2/dev/detekt/detekt-cli/maven-metadata.xml
- [S24] ktlint 2.0.0 release: https://github.com/ktlint/ktlint/releases/tag/2.0.0; POM: https://repo1.maven.org/maven2/io/github/ktlint/core/ktlint-cli/2.0.0/ktlint-cli-2.0.0.pom
- [S25] ktlint Gradle plugin metadata: https://plugins.gradle.org/m2/org/jlleitschuh/gradle/ktlint-gradle/maven-metadata.xml
- [S26] crates.io API, one request per crate: https://crates.io/api/v1/crates/<name>
- [S27] cargo-deny release: https://github.com/EmbarkStudios/cargo-deny/releases/tag/0.22.3
- [S28] npm registry, one request per package: https://registry.npmjs.org/<name>
- [S29] Inter: https://github.com/rsms/inter/releases/tag/v4.1
- [S30] JetBrains Mono: https://github.com/JetBrains/JetBrainsMono/releases/tag/v2.304
- [S31] Toxiproxy: https://github.com/Shopify/toxiproxy/releases/tag/v2.13.0
- [S32] Renovate release: https://github.com/renovatebot/renovate/releases/tag/45.32.2
- [S33] actionlint release: https://github.com/rhysd/actionlint/releases/tag/v1.7.12
- [S35] ktlint Gradle plugin 15.0.1: sources JAR https://plugins.gradle.org/m2/org/jlleitschuh/gradle/ktlint-gradle/15.0.1/ktlint-gradle-15.0.1-sources.jar (`Configurations.kt`, `KtLintCompatibility.kt`, `KtlintExtension.kt`), change log https://raw.githubusercontent.com/JLLeitschuh/ktlint-gradle/main/CHANGELOG.md, license https://raw.githubusercontent.com/JLLeitschuh/ktlint-gradle/v15.0.1/LICENSE.txt
- [S37] AGP DSL reference, `ApplicationAndroidResources` and `BaseFlavor` (9.4): https://developer.android.com/reference/tools/gradle-api/9.4/com/android/build/api/dsl/ApplicationAndroidResources and https://developer.android.com/reference/tools/gradle-api/9.4/com/android/build/api/dsl/BaseFlavor (fetched 2026-12-14)
- [S36] Style Dictionary 5.8.0 package and test: https://registry.npmjs.org/style-dictionary/-/style-dictionary-5.8.0.tgz (`lib/common/formatHelpers/fileHeader.js`)
- [S34] winapp CLI release: https://github.com/microsoft/winappCli/releases/tag/v0.8.0 and https://registry.npmjs.org/@microsoft/winappcli

## Open items inside this file

- OQ-1 is closed: JDK 17 everywhere (D-39).
- Items that could not be checked from a primary source: kotlinx.coroutines and kotlinx.serialization API 19 support (bytecode checks only), BouncyCastle's Android statement, whether a newer Android SDK Build-Tools than 36.0.0 exists, and whether `adaptive-navigation3` 1.3.0 works with `navigation3-ui` 1.2.2 (its POM asks for 1.0.0; WP-2.5 proves the pair).
