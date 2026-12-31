# Version baseline

Owner: `wdt-researcher`. Completed in WP-0.2 on 2026-12-13, extended in FU-5 on 2026-12-13 (pins table, decisions D-38 to D-44, research files R-1 to R-6) and in FU-10 on 2026-12-14 (WP-0.3 build, decisions D-39, D-51, D-52 and D-55), then kept current by a dependency refresh work package at each phase exit. Renovate runs in dashboard-only mode and opens no branches or pull requests (D-24); its dashboard issue lists the available updates.

Rules for reading this file:

- Every row was checked on 2026-12-13, and re-checked against the registries on 2026-12-22 (the "Checked" column or the date cell repeats it where a row changed; see the refresh section below). A source key such as `[S1]` points to the Sources section at the end, which holds the URL.
- "Latest stable" means no alpha, beta, rc or milestone tag. Release dates for Maven artifacts are the `Last-Modified` header of the published POM; for crates and npm packages they are the registry publish time.
- A minSdk value for an AndroidX artifact was read from the `AndroidManifest.xml` inside the AAR of that exact version, not inferred. The scan covered every stable version of the artifact. Where an artifact is a plain JAR (no manifest), the row says so and the API 19 claim is limited to what was checked.
- Rows or cells marked "unverified" say why. They are repeated in the report to the orchestrator.

## Refresh checked 2026-12-22 (Phase 0 exit, FU-43)

Every row of this file and every dependency declared in `android/gradle/libs.versions.toml`, `android/gradle/legacyLibs.versions.toml`, `android/build-logic`, `desktop/Cargo.toml` (workspace; the crate manifests only use `workspace = true`), `desktop/Cargo.lock`, `desktop/frontend/package.json` and `tools/design-tokens/package.json` was compared on 2026-12-22 with Maven Central, Google Maven, the Gradle plugin portal, crates.io, npm, the Rust channel manifest, nodejs.org and the GitHub releases API. Rows that changed carry 2026-12-22 in their date or Checked cell. Rows that are not mentioned here were still the newest stable release. WP-0.8e applied every update below on 2026-12-22 and closed the Gradle pin; see "Applied by WP-0.8e" after the table.

Updates found by the scan (the "In build file" column is the value before WP-0.8e):

| Dependency | In build file | Latest stable | Released | Ecosystem | Notes |
|---|---|---|---|---|---|
| androidx.core (modern) | 1.19.1 | 1.20.0 | 2026-12-16 | Google Maven | AAR manifest minSdk 24, equal to the modern flavor |
| androidx.activity, activity-compose (modern) | 1.13.0 | 1.13.1 | 2026-12-18 | Google Maven | minSdk 23 |
| androidx.fragment (modern, transitive) | 1.9.1 | 1.9.2 | 2026-12-16 | Google Maven | minSdk 23 |
| animal-sniffer engine | 1.29.2 | 1.30.0 | 2026-12-14 | Maven Central | Set through `toolVersion` |
| tokio | 1.54.2 | 1.55.0 | 2026-12-20 | crates.io | Minor |
| bon | 3.10.3 | 3.11.0 | 2026-12-17 | crates.io | Minor |
| rustix | 1.1.6 | 1.1.7 | 2026-12-22 | crates.io | Patch |
| @angular/* (core, common, compiler, localize, platform-browser, router, compiler-cli) | ^22.3.3 | 22.3.4 | 2026-12-17 | npm | Patch |
| @angular/cli, @angular/build | ^22.3.1 | 22.3.2 | 2026-12-16 | npm | Patch |
| @playwright/test | ^1.66.0 | 1.66.1 | 2026-12-17 | npm | Patch |
| prettier | ^3.10.2 | 3.10.3 | 2026-12-14 | npm | Patch |
| typescript-eslint | ^8.75.0 | 8.77.0 | 2026-12-21 | npm | Minor |
| Node.js (CI `setup-node` input) | 26.15.0 | 26.15.1 | 2026-12-17 | nodejs.org | Patch |
| npm (`packageManager` in both package.json files) | 11.21.3 | 12.2.3 (11.21.3 is the `next-11` tag) | 2026-11-18 | npm | Major; engines `^22.22.2 \|\| ^24.15.0 \|\| >=26.0.0` fit the repo. Adopted by WP-0.8e |

Applied by WP-0.8e (2026-12-22):

- Every row of the table above is in the build files. `androidx.fragment` 1.9.2 is transitive and not declared in `libs.versions.toml`, so no edit; the legacy `fragment` pin stays. The rustix requirement in `desktop/Cargo.toml` moved to 1.1.7 with the lock file. `Cargo.lock` also moved `libc` 0.2.191 to 0.2.192 (transitive of rustix and tokio).
- npm 12.2.3: `packageManager` in both `package.json` files. `npm ci --ignore-scripts`, lint, unit tests, e2e tests and every supply-chain script of the frontend and the token generator pass on npm 12.2.3 with Node 26.15.0. No pin. `npm install` refused the Angular patch update (ERESOLVE: the 22.3.3 lock entries of `@angular/*` hold exact peer versions of each other); the lock entries of the seven `@angular/*` packages declared in `package.json` were removed and `npm install` resolved them again, which npm 11.21.3 also needed. The lock diff holds only the updated versions.
- Gradle 9.9.4: wrapper URL and `distributionSha256Sum` (b2e9488498a2495d12f499d55c9a16fc48b1961ef051d384e13276e333de9f9b, from `gradle-9.9.4-bin.zip.sha256` on services.gradle.org). `assembleLegacyDebug assembleModernDebug test lint detektMain detektTest ktlintCheck animalsnifferMain checkLicenses` passed, the build-logic TestKit tests ran and passed, the configuration cache is stored and reused for `assembleModernDebug`, and `checkLicenses` works. The 137 configuration cache problems of the license report tasks are the same as on 9.8.1 (the plugin cannot serialize `Project`; Gradle discards the entry for that invocation). Kotlin Gradle plugin 2.5.0 documents Gradle only up to 9.8.1, but nothing failed and no warning appeared, so the Compatibility pin is closed. The next Kotlin release is the one to check against the table again.
- `tauri` and `tauri-build` in `desktop/Cargo.toml` and `style-dictionary` in `tools/design-tokens/package.json` were exact (`=2.13.1`, `=2.8.1`, `5.8.1`) without a pin reason: they were at the latest stable version, so no D-38 deviation, and `Cargo.lock`, `package-lock.json`, `cargo ... --locked` and `npm ci` already fix the resolved version. They are normal requirements now (`2.13.1`, `2.8.1`, `^5.8.1`). `@tauri-apps/api` stays on the same minor as the `tauri` crate and the Tauri CLI (the `version` input default of `.github/actions/tauri-cli-setup/action.yml`, since WP-0.8b); the dependency refresh moves them together.

- `Cargo.lock` edge moves from the update: `windows-sys` 0.61.2 for `anstyle-query`, `anstyle-wincon`, `ctor`, `errno`, `event-listener`, `rustix` and `winapi-util`; `cssparser-macros` on `syn` 2.0.119; `tokio` on `windows-link`.

Not declared in a build file yet, so no build change: zbus 6.8.0 (2026-12-19), ZXing 3.6.0 (2026-12-19; see the caveat in its row), winapp CLI 0.9.0, Renovate 45.47.3.

Pins re-examined (all exit conditions are still unmet):

- Legacy platform pins (core 1.13.1, activity 1.9.3, appcompat 1.6.1, material 1.12.0, constraintlayout 2.1.4, recyclerview 1.3.2, fragment 1.7.1, lifecycle 2.8.7, tracing 1.2.0, test runner 1.6.2, test core 1.6.1, test ext junit 1.2.1): the legacy flavor is still minSdk 19. The newer releases need 21 or higher. No newer release of any of them has a lower minSdk.
- Gradle 9.8.1: a compatibility pin whose exit is "tried at a dependency refresh". Gradle 9.9.4 (2026-12-10) is the newest; Kotlin 2.5.0 is still the newest Kotlin, so its documented Gradle range (up to 9.8.1) cannot have changed. The condition is met in the sense that the refresh WP may try 9.9.4 and keep 9.8.1 if the suite fails.
- JDK 21 daemon and JDK 17 toolchain: AGP 9.5.3 is still the newest stable (9.6 and 9.7 are alpha); unmet.
- Android SDK Build-Tools 36.0.0: 36.1.0 and 37.0.0 now exist in the SDK repository. AGP 9.5.3 still names 36.0.0, so the exit (AGP raises the minimum) is unmet.
- typescript 6.0.3: npm `latest` is 7.1.2, `@angular/compiler-cli` 22.3.4 still requires `>=6.0 <6.1`; unmet.
- detekt 2.0.0-alpha.8: no `dev.detekt` stable or newer alpha exists on Maven Central or the plugin portal; unmet.
- specta 2.0.0-rc.29, specta-serde 0.0.16, specta-typescript 0.0.16: newest stable specta is still 1.0.5 (2023); unmet.

Declared in a build file but missing from the baseline before this refresh: the `ktlint` Gradle plugin and `foojay-resolver-convention` plugin were listed; the gaps were the npm `packageManager` value (npm 11.21.3, row added in the Frontend table) and the Rust `edition` and `rust-version = 1.95` workspace settings (Rust 1.100.1 satisfies them). The dependencies `kotlin-test`, `kotlin-test-junit`, `androidx.lifecycle:lifecycle-runtime-ktx` and `lifecycle-viewmodel` are covered by the Kotlin and lifecycle rows. Every other crate in `desktop/Cargo.toml` has a row.

## Pins

Every deviation from the latest stable version, under D-38. The kinds are: platform pin (an old OS needs an older version), compatibility pin (a vendor or peer range ends below the latest stable) and pre-release exception (no stable release meets a hard requirement; exact version; build or test tool, or code that never runs in the shipped apps). Latest-stable dates are those of the checks in this file. The dependency refresh work package re-examines every row at each phase exit.

| Artifact | Pinned to | Kind | Reason | Exit condition | Decision | Source |
|---|---|---|---|---|---|---|
| androidx.core (core, core-ktx) | 1.13.1 (latest stable 1.20.0) | Platform, legacy flavor only | Newest version with manifest minSdk 19; 1.15.0 and later need 21 or higher | Legacy flavor raises minSdk or is dropped | D-03 | [S17] |
| androidx.activity | 1.9.3 (latest 1.13.1) | Platform, legacy only | Newest with minSdk 19; 1.10.0 needs 21 | Same | D-03 | [S17] |
| androidx.appcompat | 1.6.1 (latest 1.8.0) | Platform, legacy only | Newest with minSdk 19; 1.7.0 needs 21 | Same | D-03 | [S17] |
| com.google.android.material | 1.12.0 (latest 1.14.0) | Platform, legacy only | Newest with minSdk 19; 1.13.0 needs 21 | Same | D-03 | [S17] |
| androidx.constraintlayout | 2.1.4 (latest 2.2.2) | Platform, legacy only | Newest with minSdk 14; 2.2.0 needs 21 | Same | D-03 | [S17] |
| androidx.recyclerview | 1.3.2 (latest 1.4.0) | Platform, legacy only | Newest with minSdk 14; 1.4.0 needs 21 | Same | D-03 | [S17] |
| androidx.fragment | 1.7.1 (latest 1.9.2) | Platform, legacy only | Newest with minSdk 19; 1.8.0 needs 21 | Same | D-03 | [S17] |
| androidx.lifecycle (runtime, viewmodel) | 2.8.7 (latest 2.11.1) | Platform, legacy only | Newest with minSdk 19; 2.9.0 needs 21 | Same | D-03 | [S17] |
| androidx.multidex | 2.0.1 (latest 2.0.1) | none | Not a pin: it is the latest stable; only the legacy flavor uses it, and only while AGP supports legacy multidex. Exit plan D-55: single dex through R8, then remove `multiDexEnabled`, the keep file and the library | Single dex through R8 for every legacy build (D-55) | D-03, D-55 | [S17] |
| JDK for the Gradle daemon and `build-logic` | 21 (fixed in `android/gradle/gradle-daemon-jvm.properties`) | Compatibility | The Metro Gradle plugin 1.6.1 is compiled to Java 21 bytecode, so a daemon on JDK 17 cannot load it; Metro moves with Kotlin (D-39, R11). 21 is the lowest JDK that loads every build plugin and lies inside Gradle 9.8.1's range | A build plugin needs a newer JDK, or AGP names a newer default | D-51 | [S8]; Metro class files per the WP-0.3 review |
| JDK toolchain for all modules, unit tests and `jvm-peer` | 17 (Java source and target 17, Kotlin `jvmTarget` 17) | Compatibility | AGP 9.4 and 9.5 name 17 as minimum and default, the only JDK with a vendor statement; target 17 is proven on the API 19 emulator (WP-0.3) | AGP names a newer default, or a refresh proves the full build on a newer LTS | D-39, D-51 | [S4], [S5] |
| androidx.tracing:tracing | 1.2.0 `strictly` (latest stable 2.0.5; 1.3.0 is the newest 1.x) | Platform, legacy flavor only | Manifest minSdk is 14 for 1.2.0, 21 for 1.3.0 and 23 for 2.0.0 and later; on API 19 the test runner crashed without the pin (WP-0.3) | Legacy minSdk above 19 | D-03, D-38 | [S17] |
| androidx.test:runner | 1.6.2 `strictly` for legacy instrumented tests (latest 1.7.0) | Platform, legacy flavor only | Newest with manifest minSdk 19; 1.7.0 needs 21 | Legacy minSdk above 19 | D-03 | [S17] |
| androidx.test:core | 1.6.1 `strictly` (latest 1.7.0) | Platform, legacy flavor only | Newest with minSdk 19; 1.7.0 needs 21 | Same | D-03 | [S17] |
| androidx.test.ext:junit | 1.2.1 `strictly` (latest 1.3.0) | Platform, legacy flavor only | Newest with minSdk 19; 1.3.0 needs 21 | Same | D-03 | [S17] |
| Android SDK Build-Tools | 36.0.0 | Compatibility | AGP 9.4 and 9.5 minimum and default. Whether a newer Build-Tools release exists was not checked | AGP release notes that raise the minimum | D-39 | [S4], [S5] |
| typescript (npm) | 6.0.3, newest 6.0.x patch (npm `latest` is 7.1.2) | Compatibility | `@angular/compiler-cli` 22.3.4 requires `>=6.0 <6.1` | First Angular release that accepts TypeScript 7 (Angular 23, expected June 2027) | D-44 | [S15], [S28] |
| detekt (`dev.detekt`) | 2.0.0-alpha.8 exact (newest stable 1.23.8 embeds Kotlin 2.0.21) | Pre-release exception, build tool | The stable line analyses with a Kotlin 2.0 front end, five minor versions behind the Kotlin 2.5 code; alpha.8 is built on Kotlin 2.5.0 | detekt 2.0.0 stable | D-40 | [S12], [S23] |
| specta | `=2.0.0-rc.29` | Pre-release exception, code that never runs in the app (derives only describe types for the export test) | No stable generator writes TypeScript without comments by an option; the newest stable specta (1.0.5, 2023) does not support this API | specta 2.0.0 stable, all three crates moved together | D-43 | binding-generator.md |
| specta-serde | `=0.0.16` | Pre-release exception | Same | Same | D-43 | binding-generator.md |
| specta-typescript | `=0.0.16` | Pre-release exception | Same | Same | D-43 | binding-generator.md |

Ended pin: the Android Gradle Plugin was a compatibility pin at 9.4.1 until WP-0.3 passed the full acceptance with AGP 9.5.3 (both flavors build, unit tests, lint, detekt and ktlint pass, instrumented smoke tests pass on API 19 and API 37, target 17 proven on API 19); 9.5.3 is adopted (D-39) although the Kotlin Gradle plugin 2.5.0 table lists AGP only up to 9.4.1. Under D-38 a version outside a documented range is adopted after the full suite passes, and this is that record. AGP 9.5 documents "maximum API level supported is 37" and the build still passes with compileSdk 37.1 and Build-Tools 36.0.0 (D-52).

Not pins: `bcprov-jdk15to18` 1.87 is the same version and classes as `bcprov-jdk18on` 1.87 (D-42); ktlint 2.0.0 and the other rows are the latest stable.

## Compatible toolchain set

This was the sourced fallback set before WP-0.3. WP-0.3 passed with the AGP 9.5.3 candidate below, so AGP 9.5.3 is adopted and this set is kept only as the fallback if a later refresh breaks (the AGP row here is 9.4.1; the JDK row is superseded by D-51). Every version in it lies inside the ranges the vendors document for each other, and each claim has its own source. It was not built on the research host (no Android SDK); WP-0.3 proves it by building the empty skeleton.

| Component | Version | Why this version | Source |
|---|---|---|---|
| Kotlin and Kotlin Gradle plugin | 2.5.0 (2026-12-02) | Latest stable. KGP 2.5.0 is documented for Gradle 8.14 to 9.8.1 and AGP 8.8.2 to 9.4.1. Declaring the plugin (through the serialization or Compose compiler plugin at 2.5.0) makes Gradle align KGP to it, because AGP only requires KGP 2.2.10 or higher | [S1], [S3], [S6] |
| Metro | 1.6.1 (2026-12-02) | Compatibility table: Kotlin 2.5.0 is supported from Metro 1.6.0 | [S2] |
| Android Gradle Plugin | 9.4.1 (2026-09-18) | Inside the AGP range documented for KGP 2.5.0 (up to 9.4.1). AGP 9.4 supports API level 37 as its maximum, so compileSdk and targetSdk 37 are allowed | [S5], [S6], [S9] |
| Gradle | 9.9.4 (2026-12-10) | Latest stable. AGP 9.5 needs Gradle 9.6.0 or newer; KGP 2.5.0 documents Gradle up to 9.8.1, and the full local suite passed on 9.9.4 (WP-0.8e). Adopted (D-38 kind 2): the API 19 and API 37 emulator suites passed on 9.9.4 in CI run 50957511364 (commit b3227ee, 2026-12-22). The `Android emulator` workflow runs on the push of WP-0.8e because its push filter now includes `android/gradle/**`; the orchestrator records the run id and result here after the push. If it is red, WP-0.8e reverts to 9.8.1 and the Compatibility pin returns | [S5], [S6], [S7] |
| JDK to run the build | 17 | AGP 9.4 minimum and default. Gradle 9.8 runs on JDK 17 | [S5], [S8] |
| SDK Build-Tools | 36.0.0 | AGP 9.4 minimum and default | [S5] |

### Latest-stable candidate: adopted after WP-0.3 (D-39)

| Component | Version | Status |
|---|---|---|
| Android Gradle Plugin | 9.5.3 (2026-11-25; 9.6.0 exists only as alpha) | Latest stable AGP. Supports API 37, needs Gradle 9.6.0 or newer, JDK 17, Build-Tools 36.0.0 [S4]. Adopted: WP-0.3 passed the full acceptance with it (D-39). It is not listed in the KGP 2.5.0 compatibility table (its AGP maximum is 9.4.1) [S6]; the proof is the WP-0.3 build, not a vendor statement |
| Gradle | 9.8.2 (2026-10-19) | Superseded: the wrapper uses 9.9.4 (2026-12-10) since WP-0.8e [S7] |

WP-0.3 built the skeleton with AGP 9.5.3 and Gradle 9.8.1 and it passed, so the baseline was AGP 9.5.3 with Gradle 9.8.1. WP-0.8e moved the wrapper to Gradle 9.9.4 and the same suite passed. JDK roles (D-51): 21 runs the Gradle daemon and `build-logic`, 17 is the toolchain of every module; AGP names only 17, JDK 25 is inside Gradle's range [S8] but needed by nothing. Open question OQ-1 is closed (D-39), and its answer is amended by D-51.

## Toolchain

| Tool | Version | Date released | Checked | Source | Notes |
|---|---|---|---|---|---|
| Kotlin | 2.5.0 | 2026-12-02 | 2026-12-13 | [S1] | 2.4.21 (2026-10-08) is the last 2.4 patch. Support for 2.5 ends 2028-06-02 |
| Android Gradle Plugin | 9.5.3 (adopted, D-39; no longer a pin). 9.4.1 was the compatible-set value | 9.4.1: 2026-09-18, 9.5.3: 2026-11-25 (POM Last-Modified) | 2026-12-13 | [S4], [S5], [S10] | 9.5.0 was October 2026. The earlier planning value 9.5.0 is superseded. AGP 9.4 and 9.5 document "maximum API level supported is 37"; compileSdk 37.1 builds with 9.5.3 (D-52) |
| Gradle | 9.9.4 (newest; the wrapper since WP-0.8e); 9.8.1 is the highest version inside the documented Kotlin range | 9.8.1: 2026-10-07, 9.8.2: 2026-10-19, 9.9.4: 2026-12-10 | 2026-12-13 | [S7] | See the compatible set above |
| JDK for builds | Gradle daemon and `build-logic`: 21; toolchain of all modules, tests and `jvm-peer`: 17 (D-51) | n/a | 2026-12-14 | [S4], [S5], [S8] | AGP 9.4 and 9.5 minimum and default is 17; Metro 1.6.1 needs a JDK 21 daemon. CI installs both and turns toolchain auto-download off |
| compileSdk and targetSdk | compileSdk 37.1 (`release(37) { minorApiLevel = 1 }` in `wdt.android-common`), targetSdk 37 (D-52) | n/a | 2026-12-14 | [S4], [S5] | Compose UI 1.13.1 requires compileSdk 37.1; AGP 9.5.3 with Build-Tools 36.0.0 builds it (WP-0.3). Every build machine, CI and the F-Droid build server need the SDK platform `android-37.1`. The local network permission applies when targeting 37 (PLANNING_RESEARCH.md) |
| Android SDK Build-Tools | 36.0.0 | n/a | 2026-12-13 | [S4] | |
| Rust | 1.100.1 (stable channel) | 2026-11-27 (channel manifest date; the version string carries the build date 2026-11-25) | 2026-12-22 | [S13] | Edition 2024. The highest minimum Rust version among the crates below is 1.95 (specta-typescript, cargo-deny), so 1.100.1 satisfies all of them |
| Tauri (crate `tauri`) | 2.13.1 | 2026-12-12 | 2026-12-13 | [S14] | The earlier planning value 2.12.x is superseded. Minimum Rust 1.92. `@tauri-apps/cli` 2.13.1 and `@tauri-apps/api` 2.13.0 |
| Angular | 22.3.4 | 2026-12-17 (22.0.0 on 2026-06-03) | 2026-12-22 | [S15] | v23 expected June 2027. `@angular/cli` 22.3.1. Angular 22 requires TypeScript `>=6.0 <6.1` (see Frontend table) |
| Node.js | 26.15.1 "Lithium", Active LTS since 2026-10-28 | 2026-12-17 | 2026-12-22 | [S16] | Node 24 "Krypton" is in Maintenance since 2026-10-20 (end of life 2028-04-30). Angular 22 accepts Node `^22.22.3 \|\| ^24.15.0 \|\| >=26.0.0` [S15] |

## Android libraries

"Modern" is the latest stable and must have minSdk of 24 or lower (the modern flavor is minSdk 24, compileSdk 37.1). "Legacy pin" is the newest stable version whose manifest minSdk is at most 19. All AndroidX rows: license Apache-2.0, source [S17] for the scan method and the Google Maven URLs in the Sources section.

| Library | Modern version (minSdk) | Date | Legacy pin (minSdk 19) | Date | minSdk history from the manifest scan | Checked |
|---|---|---|---|---|---|---|
| androidx.core (core, core-ktx) | 1.20.0 (24, manifest of the AAR read 2026-12-22); the modern flavor declares it directly; `libs.versions.toml` has 1.20.0 since WP-0.8e (1.19.1 before) | 2026-12-16 | 1.13.1 (19) | 2024-05-01 | 14 until 1.12; 19 from 1.13.0; 21 from 1.15.0; 23 from 1.18.0 | 2026-12-14 |
| androidx.activity (activity, activity-ktx) | 1.13.1 (23, manifest read 2026-12-22); `libs.versions.toml` has 1.13.1 since WP-0.8e (1.13.0 before) | 2026-12-18 | 1.9.3 (19) | 2024-10-16 | 19 from 1.9.0; 21 from 1.10.0; 23 from 1.12.0 | 2026-12-13 |
| androidx.appcompat | not used in modern (Compose) | n/a | 1.6.1 (19) | 2023-02-08 | 21 from 1.7.0; 23 from 1.8.0 (latest 1.8.0, 2026-08-12) | 2026-12-13 |
| com.google.android.material | not used in modern | n/a | 1.12.0 (19) | 2024-05-02 | 21 from 1.13.0; 23 from 1.14.0 (latest 1.14.0, 2026-05-13) | 2026-12-13 |
| androidx.constraintlayout | not used in modern | n/a | 2.1.4 (14) | 2022-05-19 | 21 from 2.2.0 (latest 2.2.2, 2026-07-29) | 2026-12-13 |
| androidx.recyclerview | not used in modern | n/a | 1.3.2 (14) | 2023-10-18 | 21 from 1.4.0 (latest 1.4.0, 2025-01-15) | 2026-12-13 |
| androidx.fragment (pulled in by activity or appcompat) | 1.9.2 (23, manifest read 2026-12-22) | 2026-12-16 | 1.7.1 (19) | 2024-05-14 | 19 from 1.7.0; 21 from 1.8.0; 23 from 1.9.0 | 2026-12-13 |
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
| androidx.multidex | not needed (minSdk 24) | n/a | 2.0.1 (4) | 2019-09-21 | unchanged since 2.0.0. Legacy only; exit plan D-55 (see the multidex note below) | 2026-12-14 |

Navigation is decided (D-41): the modern flavor renders the `presentation` back stack with Navigation 3 (`navigation3-ui` `NavDisplay`) and uses the Material 3 adaptive Navigation 3 artifact for tablet two-pane scenes. `navigation-compose` is not used. Artifact names, versions and minSdk were read from the AARs and POMs on 2026-12-13: `androidx.navigation3:navigation3-ui` 1.2.2 (minSdk 24, 2026-11-19), `androidx.navigation3:navigation3-runtime` 1.2.2 (minSdk 24), and `androidx.compose.material3.adaptive:adaptive-navigation3` 1.3.0 (minSdk 23, 2026-08-12). The POM of `adaptive-navigation3` 1.3.0 declares `navigation3-ui` 1.0.0 as a runtime dependency; declaring `navigation3-ui` 1.2.2 directly lets Gradle resolve the higher version (no source states that the pair was tested together, WP-2.5 proves it). All three satisfy the modern minSdk of 24 or lower.

Multidex (D-55). Official statements found on 2026-12-14: native multidex is the default for minSdk 21 and higher, and the multidex library is required only for minSdk 20 or lower ([Configure multidex](https://developer.android.com/build/multidex)); AGP issue 347732357, "Warn users trying to use legacy multidex library with minSdkVersion >=21", is listed as fixed in the AGP 9.0 notes (a warning for apps that do not need the library, which does not concern the legacy flavor). No primary source for "legacy multidex is deprecated in AGP 9.4" or "removed in AGP 11" was found: the AGP 9.4 and 9.5 release notes do not mention multidex, the AGP 9.4 DSL reference marks `multiDexEnabled` as not deprecated (only `multiDexKeepFile` is, since 7.0.0), and the AGP 9.5.3 jar still contains the legacy multidex tasks (`LEGACY_MULTIDEX_MAIN_DEX_LIST`, `D8BundleMainDexListTask`) and no deprecation or removal text. The AGP 10 items the release notes do state are the mandatory new Variant API and strict dynamic-feature variant parity ([AGP 9.4 notes](https://developer.android.com/build/releases/past-releases/agp-9-4-0-release-notes)). Treat the AGP 11 removal as the WP-0.3 engineer's report only; D-55's exit plan stays correct whatever version removes it.

Notes on the legacy flavor:

- Pinning only the direct dependency is not enough. Gradle raises a transitive dependency when another library asks for a higher version. The manifest merger fails the build when any library's minSdk is above 19, which is the guard; WP-0.3 should additionally use `strictly` constraints in `legacyLibs` for core, activity, fragment and lifecycle.
- AppCompat 1.6.1 was compiled against older compileSdk values; building with compileSdk 37 is allowed.
- Roborazzi and Robolectric run on the JVM (they do not run on an API 19 device), so their own minSdk does not bind the legacy flavor.

## Libraries added by WP-0.3

Checked 2026-12-14. AndroidX rows: manifest minSdk read from the AAR of that exact version, license Apache-2.0 (POM), dates are the POM `Last-Modified` (source [S17]).

| Library | Version used | Date | License | minSdk of that version | Flavor and use | Notes |
|---|---|---|---|---|---|---|
| androidx.test:runner | modern 1.7.0; legacy 1.6.2 `strictly` | 1.7.0: 2025-07-30; 1.6.2: 2024-08-14 | Apache-2.0 | 1.7.0: 21; 1.6.2: 19 | Instrumented tests | Latest stable is 1.7.0; the legacy pin is in the Pins table |
| androidx.test:core | modern 1.7.0; legacy 1.6.1 `strictly` | 1.7.0: 2025-07-30; 1.6.1: 2024-06-26 | Apache-2.0 | 1.7.0: 21; 1.6.1: 19 | Instrumented and Robolectric tests | Same |
| androidx.test.ext:junit | modern 1.3.0; legacy 1.2.1 `strictly` | 1.3.0: 2025-07-30; 1.2.1: 2024-06-26 | Apache-2.0 | 1.3.0: 21; 1.2.1: 19 | Instrumented tests | Same |
| androidx.compose.ui:ui-test-junit4 | 1.13.1 | 2026-12-02 | Apache-2.0 | 24 | Modern only | Latest stable; no legacy use |
| androidx.compose.ui:ui-test-manifest | 1.13.1 | 2026-12-02 | Apache-2.0 | 24 | Modern only, `debugImplementation` in `ui-modern` for Robolectric Compose tests | Same release as the other Compose UI artifacts. Its exported test `ComponentActivity` entry is merged into the modern debug APK only, never into release (WP-0.3 review) |
| androidx.activity:activity-compose | 1.13.1 (`libs.versions.toml` since WP-0.8e) | 2026-12-18 | Apache-2.0 | 23 | Modern only | Latest stable; the legacy flavor uses `activity` 1.9.3 |
| androidx.lifecycle:lifecycle-runtime-compose | 2.11.1 | 2026-11-19 | Apache-2.0 | 23 | Modern only | Latest stable |
| junit:junit | 4.13.2 | 2021-02-13 | Eclipse Public License 1.0 (POM) | none (plain JAR) | Unit tests of every module | Latest and final 4.x. EPL-1.0 is weak copyleft, not Apache-2.0 or MIT. It is a test-only dependency that never enters an APK or installer, so D-44's rule for shipped code does not apply, but flag it for the supply chain check of WP-0.5 |
| org.jetbrains.kotlinx:kotlinx-coroutines-test | 1.11.0 | 2026-05-07 | Apache-2.0 | none (JAR) | Unit tests | Same version as `kotlinx-coroutines-core` (1.11.0); the JVM toolchain runs it |
| org.robolectric:robolectric | 4.18.1 | 2026-11-18 | MIT | JVM tests only | Unit tests of Android modules | Already listed above; used by WP-0.3 |
| org.gradle.toolchains.foojay-resolver-convention (Gradle plugin) | 1.0.0 | 2025-05-19 | Apache-2.0 (the `foojay-resolver` POM and the repository `LICENSE`) | build tool | Provisions JDK 17 and 21 on developer machines (D-51) | Newest release; CI turns auto-download off |

Tracing: `androidx.tracing:tracing` is not declared by WDT; it arrives through the AndroidX test and Compose libraries. 1.2.0 (minSdk 14, 2023-11-29) is held with `strictly` for the legacy flavor (Pins table). The newest stable is 2.0.5 (minSdk 23); 1.3.0 (minSdk 21, 2025-04-23) is the last 1.x release. The coordinator's note called 1.3.0 the latest; the stable list on Google Maven shows the 2.0 line after it.

## API 19 check for pure Kotlin modules (D-56)

Checked 2026-12-14. Rows 1 to 3 are the adopted coordinates; everything in the "Test result" column was produced by a throwaway project outside the repository (Gradle 9.8.1 on a JDK 21 daemon, Kotlin Gradle plugin 2.5.0, JVM toolchain 17 so class files are major 61, configuration cache on, `org.bouncycastle:bcprov-jdk15to18:1.87` as a dependency). It was not run inside the WDT build; WP-0.3b proves it there.

| Item | Version | Date | License | Role | Source |
|---|---|---|---|---|---|
| `ru.vyarus.animalsniffer` (Gradle plugin; Maven artifact `ru.vyarus:gradle-animalsniffer-plugin`) | 2.0.1 (latest stable) | 2025-04-28 (POM `Last-Modified`; change log says 2025-04-29) | MIT (POM) | Runs Animal Sniffer on compiled classes | [S38], [S39] |
| `org.codehaus.mojo:animal-sniffer` (the engine) | 1.30.0 (latest stable, 2026-12-14, checked 2026-12-22; `libs.versions.toml` has 1.30.0 since WP-0.8e); the plugin 2.0.1 defaults to 1.24 (2024-07-04) | 1.29.2: 2026-11-22; 1.29: 2026-11-06 | MIT | Bytecode checker; set with `animalsniffer { toolVersion = "1.30.0" }` | [S40] |
| `com.toasttab.android:gummy-bears-api-19` | 0.16.0, plain `@signature` (latest) | 2026-09-30 | Apache-2.0 (POM) | The API 19 signature; recommended | [S41] |
| `net.sf.androidscents.signature:android-api-level-19` | 4.4.2_r4 (latest, final) | 2014-10-04 | MIT (parent POM `androidscents-parent` 1; the artifact POM has no license element) | The raw platform API 19 signature; not recommended (see below) | [S41] |

Plugin facts, from its README, change log and configuration guide (xvik/gradle-animalsniffer-plugin, read 2026-12-14) and from the test:

- Documented compatibility: "Gradle 7-8" for 2.0.1; the plugin is "compiled for Java 8 and tested for compatibility with Java 11, 17 and 21"; "Compatible with gradle configuration cache (gradle 9+ requirement)" (change log 2.0.0). Gradle 9.8.1 is not named in the documentation. Test result: it applied and ran on Gradle 9.8.1 with the Kotlin JVM plugin 2.5.0 and a JDK 21 daemon; the second run reused the configuration cache entry and the task was `UP-TO-DATE`. Gradle printed deprecation notices while it ran (`ReportingExtension.file(String)`, scheduled for removal in Gradle 10; the plugin is the likely source, which was not confirmed).
- Task names: one check task per source set, `animalsniffer[SourceSet]`, so `animalsnifferMain` and `animalsnifferTest`. `check` depends on `animalsnifferMain` (test: `gradle check --dry-run` lists `:animalsnifferMain`). `animalsnifferTest` exists but is not attached to `check` while `checkTestSources` is `false` (the default), which is what D-56 wants. `printAnimalsnifferTasks` is a debug task that fails under the configuration cache (`Task.project` used at execution time); use it only with `--no-configuration-cache`.
- Failure behavior: `ignoreFailures` defaults to `false`, so violations fail the build; `failWithoutSignatures` defaults to `true`, so a module that forgot the signature dependency also fails. In the Kotlin DSL the property is `isIgnoreFailures` (the Groovy name `ignoreFailures` does not compile). Set it explicitly to `false` in the convention so the intent is in one place. Signature dependency: `signature("com.toasttab.android:gummy-bears-api-19:0.16.0@signature")` (the `signature` configuration is created by the plugin).
- Output: a console block per violation, for example `[Undefined reference] p.(Bad.kt:7)` and `>> java.time.Instant java.time.Instant.now()`, then the failure text `4 AnimalSniffer violations were found in 1 files. See the report at: .../build/reports/animalsniffer/main.text`. The class names appear in the console output and in `main.text` (`p.Bad:7  Undefined reference: java.time.Instant java.time.Instant.now()`) and in `main.csv`, but the one-line Gradle exception does not contain them, so the TestKit test of D-56 must assert on the build output or the report file, not on the exception line.
- Classes from the module's own dependencies: no ignore list was needed. The probe called `org.bouncycastle.crypto.digests.SHA256Digest`, `kotlin.sequences.sequenceOf` and other Kotlin standard library classes, and nothing was reported. The plugin adds the compile classpath to the check (the configuration guide's `ignore` option is only for classes that are neither in the signature nor on the classpath). The check applies to the module's own classes only, which matches D-56.
- Deprecations seen in the WDT build (WP-0.3b, Gradle 9.8.1 with `--warning-mode all`): `ReportingExtension.file(String)` (removed in Gradle 10, `AnimalSnifferPlugin.groovy:155`) and `Configuration.setVisible(boolean)` (removed in Gradle 11, line 134). Both come from the plugin. Exit: a plugin release that drops both calls; check it before adopting Gradle 10.
- Suppression, if ever needed: `animalsniffer { ignore = ['java.nio.file.Paths'] }` or an annotation (`@IgnoreJRERequirement`); no suppression is recommended.

Animal Sniffer engine and Java 17 class files: the default 1.24 and 1.29.2 both read class files of major version 61 (checked with `javap`: `major version: 61`) without error, so no version has to be forced for that reason. Using the latest stable engine, 1.30.0 since WP-0.8e, follows rule 7; `animalsnifferMain` and the build-logic TestKit tests pass with it. Class files of Java 21 (major 65) were not tried because the toolchain is 17.

Signature choice (D-56 allows no core library desugaring variant, D-44):

| Candidate | On Maven Central | Last release | Plain platform API | Test result on the probe |
|---|---|---|---|---|
| `gummy-bears-api-19` 0.16.0 (`@signature`, no classifier) | yes | 2026-09-30 (19 releases from 0.0.2; one artifact per API level from 19 to 37) | Yes: the platform signature plus the library methods that D8 rewrites at minSdk 19 (README: signatures that account for desugared APIs "from hand-written stubs" based on the D8 source). The desugar_jdk_libs variants are separate classifiers (`coreLib2Minimal`, `coreLib2`, `coreLib2Nio`) and are not used by the plain `@signature` | A Kotlin data class with Int, Long, Boolean and Double fields passed (Kotlin emits `Integer.hashCode(int)`, `Long.hashCode(long)`, `Boolean.hashCode(boolean)` and `Double.hashCode(double)`); `List.of`, `Objects.requireNonNullElse`, `String.join` and `Long.compare` passed (D8 backports); `java.time.Instant`, `Optional`, `java.util.stream`, `java.util.function.Function` and `Math.floorMod(long, int)` were reported |
| `android-api-level-19` 4.4.2_r4 | yes | 2014-10-04, no later release | Yes, the raw `android.jar` of API 19 | The same data class failed with four false positives (`Integer.hashCode(int)`, `Long.hashCode(long)`, `Boolean.hashCode(boolean)`, `Double.hashCode(double)`), and `List.of`, `Objects.requireNonNullElse` and `String.join` were reported although D8 backports them. Every Kotlin data class would fail |

Recommendation: `com.toasttab.android:gummy-bears-api-19:0.16.0@signature`. Current use: the plugin README lists Mockito, OkHttp and OpenTelemetry Java as users of the plugin, and says OpenTelemetry builds custom signatures "gammy-bears based" (sic); Toast, the author of gummy-bears, uses it for its own Android libraries (gummy-bears README). No wider survey was made. Limit: the extra methods that gummy-bears accepts are correct only while D8 rewrites them for minSdk 19, which is the case for the legacy flavor's build; the API 19 instrumented tests cover the paths they execute.

Kotlin `java.lang.invoke` references (D-56 item 4): with Kotlin 2.5.0 at target 17 the probe's class file contained `invokedynamic` call sites for a non-inline lambda (`LambdaMetafactory`), a SAM-converted `Runnable` and a string template (`StringConcatFactory.makeConcatWithConstants`), as `javap -v` showed. Animal Sniffer reported none of them against API 19, with either signature, so the ignore list for them is empty: no class names have to be ignored. An explicit call in source, `java.lang.invoke.MethodHandles.lookup()`, is reported (`MethodHandles.Lookup`), which is correct because API 19 lacks it. The reason the bootstrap references are not reported was not confirmed from the Animal Sniffer source; the evidence is the test only. WP-0.3b lists "no ignore entries" in its report, and the TestKit test can include a lambda and a string template in the passing module to keep that true.

## Android SDK command-line tools and the Android CLI

The WP-0.3 host setup found that `sdkmanager` also downloaded an "Android CLI" that says it collects usage metrics. Official sources, read 2026-12-14:

- The `sdkmanager` page marks the tool as deprecated in favor of `android sdk [install|list|update|remove]` of the Android CLI ([sdkmanager](https://developer.android.com/tools/sdkmanager)).
- The Android CLI page states what it collects (invocations of `android` and sub-commands, option names, a fixed set of system option values such as emulator template names and agent names, and anonymized stack traces) and what it does not (command responses, Maven coordinates, file paths, project names). It states: "To disable data collection, use the `--no-metrics` flag when running a command with Android CLI." A file `~/.androidrc` (Windows `%USERPROFILE%\.androidrc`) holds flags that are applied on every invocation, one per line ([Android CLI](https://developer.android.com/tools/agents/android-cli)).
- Record for CI and developer machines: create `~/.androidrc` containing `--no-metrics` before any `sdkmanager` or `android` call. Scripts should call `android sdk install ... --no-metrics` directly rather than pass the flag to `sdkmanager`.
- For scripts the `sdkmanager` page advises choosing a specific cmdline-tools version instead of `latest` (`sdkmanager --install "cmdline-tools;<version>"`).

Unverified: whether the `sdkmanager` wrapper reads `~/.androidrc` (the official pages do not say; a third-party issue report says the wrapper rejects `--no-metrics` as an unknown option), whether an older pinned cmdline-tools version avoids the Android CLI download (not stated in any page read), whether anything is sent before the first `--no-metrics` takes effect (not documented), and any environment variable switch (none documented). The project's rule against network calls outside the local network applies to the shipped apps, not to build machines, but the owner may want the CI image to carry `~/.androidrc` and to cache the SDK.

### Emulator CI (WP-0.5d)

| Package | Version | Checked | Notes |
|---|---|---|---|
| `emulator` | latest (37.3.10 on 2026-12-21), not pinned | 2026-12-21 | Latest stable per rule 7; API 19 x86 boots under it, so no D-38 pin is needed |
| `system-images;android-19;default;x86` | r06 | 2026-12-21 | Legacy flavor instrumented tests |
| `system-images;android-37.0;default;x86_64` | r06 | 2026-12-21 | Modern flavor instrumented tests; AOSP default image (866 MB) instead of the Play Store image the owner's local AVD uses |

## Other Android and JVM libraries

| Library | Version | Date | License | Works on API 19 (legacy) | Works on API 24+ (modern) | Checked | Source | Notes |
|---|---|---|---|---|---|---|---|---|
| Metro (`dev.zacsweers.metro` compiler plugin and runtime) | 1.6.1 | 2026-12-02 | Apache-2.0 | Yes in principle: compile-time, no runtime reflection. Not run on a device by this research | Yes | 2026-12-13 | [S2], [S18] | Supports Kotlin 2.5.0 from 1.6.0 |
| kotlinx.coroutines (core, android) | 1.11.0 | 2026-05-07 | Apache-2.0 | Unverified from a primary source: no manifest and no stated API floor. Checked facts: class files are Java 8 (major 52) and reference no `java.util.function` or `java.util.stream`, so D8 desugaring suffices. Verified 2026-12-15 on the API 19 emulator by WP-0.S3b (`DeviceLoopbackTest` and the emulator transfer matrix, coroutines 1.11.0 with multidex). A run on an API 19 emulator is needed (WP-0.S1) | Yes | 2026-12-13 | [S18], [S19] | Built on Kotlin 2.2.20 per its change log |
| kotlinx.serialization (json) | 1.13.0 | 2026-11-11 | Apache-2.0 | Same status as coroutines: class files major 52, no `java.util.function` or `stream` references; emulator run still needed | Yes | 2026-12-13 | [S18], [S20] | Built on Kotlin 2.4.10 per its change log. Not used by `core/protocol`, which has its own strict parser (D-81) |
| BouncyCastle `bcprov-jdk18on` | 1.87 | 2026-11-11 | Bouncy Castle Licence (MIT-style) | Fallback only (D-42): tried if `bcprov-jdk15to18` fails on the API 19 emulator | Yes | 2026-12-13 | [S18], [S21] | Contains `Blake3Digest`, `ChaCha20Poly1305`, X25519 (checked in the JAR) |
| BouncyCastle `bcprov-jdk15to18` (recommended, D-42) | 1.87 | 2026-11-12 | Bouncy Castle Licence (MIT-style) | Class files are Java 5 (major 49); safest bytecode for API 19. WP-0.S1 runs it on the API 19 emulator | Yes (same artifact in the shared `core/crypto` module) | 2026-12-13 | [S18], [S21] | Same 1.87 version, same classes as `bcprov-jdk18on`, so not a rule 7 deviation |
| BLAKE3 for Kotlin | `bcprov` 1.87 `org.bouncycastle.crypto.digests.Blake3Digest` (present in both JARs) | 2026-11-11 | Bouncy Castle Licence | Present; throughput on API 19 is for WP-0.S1 | Present | 2026-12-13 | [S21] | No separate artifact needed |
| ZXing core (`com.google.zxing:core`) | 3.6.0 (3.5.4, 2025-11-11, was the value before) | 2026-12-19 | Apache-2.0 | Class files major 52 in 3.6.0. New since 3.5.4: `StandardCharsets` and `Objects` references (both exist on API 19) and one `java.util.function` reference in `QRCodeMultiReader` (API 24, absent on API 19); the other classes are clean. Only a legacy build that never loads `QRCodeMultiReader` is safe; run `animalsnifferMain` against API 19 before adopting | Yes | 2026-12-22 | [S18] | Not declared in any build file yet. Until it is declared, 3.5.4 is the version proven clean on API 19 |
| Roborazzi (`io.github.takahirom.roborazzi`) | 1.82.0 | 2026-12-13 (published the day of the check) | Apache-2.0 | JVM tests only | JVM tests only | 2026-12-13 | [S18], [S22] | 1.81.0 was 2026-12-02; consider waiting for 1.82.1 |
| Robolectric | 4.18.1 | 2026-11-18 | MIT | JVM tests only | JVM tests only | 2026-12-13 | [S18], [S22] | 4.19-beta-1 exists, not stable |
| detekt | 2.0.0-alpha.8 exact (2026-12-11, coordinates `dev.detekt`, built with Kotlin 2.5.0). Newest stable 1.23.8 (2025-02-21) is built with Kotlin 2.0.21 | see left | Apache-2.0 | Build tool | Build tool | 2026-12-13 | [S12], [S23] | Pre-release exception in the Pins table (D-40); rules that need type resolution (`ForbiddenMethodCall`) run only in `detektMain`, `detektTest` and the per-variant Android tasks, not in `detekt` (FU-19, 2026-12-14) |
| ktlint (`io.github.ktlint.core:ktlint-cli`, group changed from `com.pinterest.ktlint`) | 2.0.0 | 2026-12-07 | MIT | Build tool | Build tool | 2026-12-13 | [S24] | Built on Kotlin 2.5.0. The last release under the old group is 1.8.0 (2025-11-14). Java 8 and 11 dropped |
| ktlint Gradle plugin (`org.jlleitschuh.gradle.ktlint`) | 15.0.1 | 2026-12-10 | MIT (`LICENSE.txt` in the repository at tag v15.0.1, "Copyright (c) 2023 Jonathan Leitschuh"; GitHub licence API reports MIT; the POM has no license element) | Build tool | Build tool | 2026-12-13 | [S25], [S35] | The `ktlintCheck` task in CLAUDE.md comes from this plugin. It supports ktlint 2.x: `Configurations.kt` in the 15.0.1 sources JAR picks the group `io.github.ktlint.core` for every major version above 1, and the change log of 15.0.0 lists "Ktlint 2.x support" and "target final release of ktlint 2.0.0". The plugin's default is ktlint 1.8.0 (`KtlintExtension.kt`, property `version`), so the build must set `ktlint { version.set("2.0.0") }`. The plugin needs Gradle 8.5 or newer, Kotlin 1.9.25 or newer and a daemon on JDK 17 or newer, which matches D-39 |
| desugar_jdk_libs (`com.android.tools:desugar_jdk_libs`) | 2.1.5 | 2025-02-25 | GNU GPL v2 with the Classpath Exception (read from the POM) | Needed only if `java.time` or other Java 8 APIs are used on API 19 | Not needed | 2026-12-13 | [S17] | Not named by the plan. Listed as an option; flagged because the license is not Apache-2.0 or MIT |

### BouncyCastle artifact decision for API 19

Decided in D-42: `org.bouncycastle:bcprov-jdk15to18` 1.87 in `core/crypto` and, for BLAKE3 only, `core/protocol` (D-81), for both flavors and for `jvm-peer`, using only the lightweight `org.bouncycastle.crypto.*` API. This replaces the WP-0.2 recommendation of `bcprov-jdk18on`.

Both artifacts are published at 1.87 with the same classes (BLAKE3, ChaCha20-Poly1305, X25519 confirmed in both JARs). The difference found in the JARs: `jdk18on` is Java 8 bytecode and is multi-release (`Multi-Release: true`, 235 entries under `META-INF/versions`); `jdk15to18` is Java 5 bytecode with execution environment J2SE-1.5 and no versioned entries. Neither references `java.util.function` or `java.util.stream`. WP-0.S1 runs the vectors on the API 19 emulator and checks that the classes come from the app and not from a copy inside the platform; if `jdk15to18` fails there, `bcprov-jdk18on` is tried and D-42 is superseded. BouncyCastle's own statement about Android support could not be read (the bouncycastle.org download page timed out), so the choice rests on JAR inspection and the emulator test, not on a vendor statement.

## Android resource locales (D-48)

The AGP 9 setting that limits the packaged resource locales is `androidResources.localeFilters`, a `MutableSet<String>` on `ApplicationAndroidResources`, added in AGP 8.8.0 and present in the AGP 9.4 DSL reference. Its description: "Specifies a list of locales that resources will be kept for ... Any resources for locales not specified are not included in the build." It replaces `resourceConfigurations` (`defaultConfig`, `BaseFlavor`; "Deprecated in 8.8.0": "Support for resource configurations will be removed. For language resource configurations in applications, use androidResources.localeFilters") and `resConfig` and `resConfigs` (deprecated since 7.0.0). Example from the reference: `android { androidResources { localeFilters += listOf("en-rGB", "fr") } }`. Locale format: a two-letter ISO 639-1 code with an optional region as `-rUS`, or a BCP-47 tag such as `b+sr+Latn+RS`. For WDT the set is `en`, `ru` and `uk` (WP-0.3 chooses between `en` and `en-rUS` by inspecting the generated list). `generateLocaleConfig` sits on the same object (added 8.1.0). Both settings are in the `app` module and cover both flavors.

Unverified: whether `localeFilters` alone limits the list that `generateLocaleConfig` writes (the reference does not say; D-48 already has a fallback if the generated list contains other locales), and that the setting is unchanged in AGP 9.5.3 (the 9.5 DSL reference page was not available; the 9.0 and 9.4 references contain it).

## Rust crates

All crate rows were read from the crates.io API (newest non-yanked, non-prerelease version, its publish date, its license field, its `rust-version`). Source [S26] unless noted. Checked 2026-12-13.

| Crate | Version | Released | License | Minimum Rust | Notes |
|---|---|---|---|---|---|
| tokio | 1.55.0 | 2026-12-20 | MIT | 1.85 | |
| tempfile | 3.27.0 | unverified | MIT OR Apache-2.0 | unverified | dev-dependency of wdt-desktop for test temp dirs (WP-0.8c); already transitive in Cargo.lock |
| tokio-stream | 0.1.19 | 2026-07-22 | MIT | 1.71 | |
| futures | 0.3.34 | 2026-08-11 | MIT OR Apache-2.0 | 1.71 | |
| snow | 0.10.3 | 2026-12-01 | Apache-2.0 OR MIT | 1.87 | Noise XX |
| blake3 | 1.8.9 | 2026-12-01 | CC0-1.0 OR Apache-2.0 OR Apache-2.0 WITH LLVM-exception | none stated | CC0 is public-domain dedication, acceptable |
| bon | 3.11.0 | 2026-12-17 | MIT OR Apache-2.0 | 1.88 | Builders |
| syn | 3.0.10 | from the lock file (WP-0.4d) | MIT OR Apache-2.0 | | Dev-dependency of `wdt-ipc-contract` only, features `full` and `visit`, for the contract guard tests; already locked through `bon-macros`, latest per `cargo search` on 2026-12-14 |
| proc-macro2 | 1.0.107 | from the lock file (WP-0.4d) | MIT OR Apache-2.0 | | Dev-dependency of `wdt-ipc-contract` only, feature `span-locations` for line numbers in guard messages; never reaches shipped builds |
| thiserror | 2.0.21 | 2026-09-23 | MIT OR Apache-2.0 | 1.77 | |
| serde | 1.0.230 | 2026-12-08 | MIT OR Apache-2.0 | 1.71 | |
| serde_json | 1.0.157 | 2026-12-07 | MIT OR Apache-2.0 | 1.71 | |
| rusqlite | 0.44.0 | 2026-12-10 | MIT | 1.89 | Use the `bundled` feature (D: rusqlite). The bundled SQLite is public domain. sqlx is not chosen by the decisions |
| tracing | 0.1.45 | 2026-12-14 | MIT | 1.71 | Update from 0.1.44 (2025-12-18); matches `desktop/Cargo.toml` and the lock file. Checked 2026-12-15 |
| tracing-subscriber | 0.3.24 | 2026-12-14 | MIT | 1.71 | Update from 0.3.23 (2026-03-13); features `env-filter` and `fmt` in `desktop/Cargo.toml`. Checked 2026-12-15 |
| rustix | 1.1.7 | 2026-12-22 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT | 1.65 | D-59: feature `time`, Linux only (`clock_gettime(CLOCK_MONOTONIC)` through the safe `rustix::time::clock_gettime`); used by `wdt-platform-clock`. 1.1.7 is in the lock file and in `[workspace.dependencies]` since WP-0.8e. Checked 2026-12-15 Also feature `fs` in `wdt-desktop` (Linux) for opening files without following links (D-62 point 5 note, WP-0.4c); the version is pinned once in `[workspace.dependencies]`. |
| windows-sys | 0.101.0 | 2026-11-30 | MIT OR Apache-2.0 | 1.85 | D-59: Windows only, feature `Win32_System_Performance` now (`QueryPerformanceCounter` and `QueryPerformanceFrequency`, read in the 0.101.0 source) and `Win32_System_WindowsProgramming` later (`QueryUnbiasedInterruptTime`). The lock file also holds 0.45.0, 0.52.0 and 0.61.2 through other crates; 0.101.0 is the one WDT code uses. `windows` is not used for plain Win32 calls (D-59 point 2). Checked 2026-12-15 Also feature `Win32_Storage_FileSystem` in `wdt-desktop` (Windows) for `FILE_FLAG_OPEN_REPARSE_POINT` (D-62 point 5 note, WP-0.4c); pinned once in `[workspace.dependencies]`. |
| toml | 1.2.3+spec-1.1.0 | 2026-11-25 | MIT OR Apache-2.0 | 1.85 | D-59: dev-dependency only, for the guard tests that parse manifests. Already in the lock file through Tauri. The crates.io version list shows 0.9.8 as the highest plain version number, but the crate record (`max_stable_version`) and the lock file say 1.2.3; versions with build metadata `+spec-1.1.0` are easy to miss when filtering by hand. Checked 2026-12-15 |
| socket2 | 0.6.7 | 2026-12-11 | MIT OR Apache-2.0 | 1.70 | Named in CROSS_LANGUAGE_NETWORKING.md |
| if-addrs | 0.16.0 | 2026-12-07 | MIT OR BSD-3-Clause | | Interface enumeration with the up flag and broadcast address; spike S2 (WP-0.S2a) and the discovery module |
| zbus | 6.9.0 | 2026-12-26 | MIT | 1.89 | Linux D-Bus. Not a direct dependency in any `Cargo.toml` yet; the lock file holds only zbus 5.19.2 (through tauri-plugin-single-instance). RUSTSEC-2026-0724: fixed in 6.9.0 and 5.19.1 (superseded by the next advisory). See `FU-116-zbus-advisory.md`. Row updated 2026-12-28. RUSTSEC-2026-0740 (2026-12-31): 6.10.0 or later on 6.x, so 6.9.0 must not be adopted; 5.19.2 on 5.x. The lock holds zbus 5.19.2 and zvariant 5.15.2 (RUSTSEC-2026-0741) since WP-0.8i. |
| x11rb | 0.14.0 | 2026-07-16 | MIT OR Apache-2.0 | 1.68 | Pure-Rust X11 client. Not in any `Cargo.toml` or the lock file yet. Added 2026-12-22 (FU-43) |
| wayland-client | 0.31.15 | 2026-07-22 | MIT | 1.71 | Wayland client bindings; same `wayland-rs` family as the two rows below. Not in any `Cargo.toml` or the lock file yet. Added 2026-12-22 (FU-43) |
| wayland-protocols-wlr | 0.3.12 | 2026-03-31 | MIT | 1.71 | wlroots protocol bindings (for example layer shell, data control). Not in any `Cargo.toml` or the lock file yet. Added 2026-12-22 (FU-43) |
| wayland-protocols | 0.32.13 | 2026-06-19 | MIT | 1.86 | Companion of `wayland-protocols-wlr`. Added 2026-12-22 |
| wayland-backend | 0.3.17 | 2026-08-14 | MIT | 1.71 | Transitive of `wayland-client`. Added 2026-12-22 |
| windows | 0.101.0 | 2026-11-30 | MIT OR Apache-2.0 | 1.85 | Win32 and WinRT |
| keyring | 4.2.0 | 2026-08-29 | MIT OR Apache-2.0 | 1.88 | OS keychain |
| tauri | 2.13.1 | 2026-12-12 | Apache-2.0 OR MIT | 1.92 | Normal requirement since WP-0.8e (was `=2.13.1`); `Cargo.lock` fixes the version |
| tauri-build | 2.8.1 | 2026-12-12 | Apache-2.0 OR MIT | 1.92 | Normal requirement since WP-0.8e (was `=2.8.1`) |
| tauri-plugin-single-instance | 2.5.5 | 2026-10-28 | Apache-2.0 OR MIT | 1.90 | No npm package (Rust only). Newest release on 2026-12-15. On Linux it uses `zbus` `^5.9` (5.19.2 in the lock file), so the tree holds `zbus` 5 for this plugin and for `ksni`, beside the `zbus` 6.9.0 row; on Windows it uses `windows-sys` `^0.61` (0.61.2 in the lock file). Checked 2026-12-28: still the newest stable release; no release uses zbus 6 (plugins-workspace#3759 open). The lock holds zbus 5.19.1 since WP-0.8h inside its `^5.9` range (FU-116). In the lock since WP-0.8i: zbus 5.19.2 and zvariant 5.15.2. |
| tauri-plugin-autostart | 2.7.0 | 2026-10-01 | Apache-2.0 OR MIT | 1.90 | |
| tauri-plugin-notification | 2.8.1 | 2026-11-10 | Apache-2.0 OR MIT | 1.90 | |
| tauri-plugin-global-shortcut | 2.4.1 | 2026-10-10 | Apache-2.0 OR MIT | 1.90 | |
| tauri-plugin-dialog | 2.9.0 | 2026-11-30 | Apache-2.0 OR MIT | 1.94 | Pulls in `tauri-plugin-fs` and `rfd` 0.18 (rows below). Default feature `gtk3` enables `rfd/gtk3`, so Linux uses the GTK file chooser (`gtk-sys`, `glib-sys`, `gobject-sys`, already needed for WebKitGTK) and no portal; the `xdg-portal` feature is off. `rfd` is taken with `default-features = false` plus `common-controls-v6` (Windows). Read from the 2.9.0 `Cargo.toml` on 2026-12-15 |
| tauri-plugin-fs | 2.8.0 | 2026-11-30 | Apache-2.0 OR MIT | 1.94 | Transitive of `tauri-plugin-dialog` (dependency `^2.8.0`); in the lock file. Brings the plugin's file-system commands and permissions into the build, so the capability files must not grant `fs:` permissions that the app does not use. Checked 2026-12-15 |
| rfd | 0.18.0 | 2026-11-07 | MIT | 1.92 | Native file dialogs. Transitive of `tauri-plugin-dialog`; its own default features (`xdg-portal`, `wayland`) are off in that dependency. Checked 2026-12-15 |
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
| hkdf | 0.13.0 | 2026-03-30 | MIT OR Apache-2.0 | 1.85 | RFC 5869 HKDF for `wdt-crypto` (FU-19). Needs `hmac` 0.13 and `digest` 0.11, the same generation as `sha2` 0.11. Tested on 2026-12-14 with `sha2` 0.11.3: RFC 5869 test case 1 gives the expected 42 bytes |
| sha2 | 0.11.3 | 2026-11-30 | MIT OR Apache-2.0 | 1.88 | SHA-256 for HKDF and fingerprints; not named in an agent file before FU-19 |
| subtle | 2.6.1 | 2024-06-24 | BSD-3-Clause | none stated | Constant-time comparison for the D-06 checks. BSD-3-Clause: keep the attribution in the third-party notices (D-06 note N13). No newer release exists; the crate is stable and widely used |
| zeroize | 1.9.2 | 2026-11-17 | Apache-2.0 OR MIT | 1.85 | Feature `derive` gives `Zeroize` and `ZeroizeOnDrop` (compiled and run in a probe on 2026-12-14) |
| ksni | 0.3.9 | 2026-12-11 | Unlicense | 1.80 | Linux tray backend, reached through `tray-icon` feature `ksni` (D-44). StatusNotifierItem over D-Bus with no AppIndicator library. Public-domain dedication: permissive, accepted by D-44. Takes `zbus` `^5` with `async-io`, 5.19.2 in the lock since 2026-12-31, not the `zbus` 6.9.0 of the Linux D-Bus row above, so the dependency tree holds two `zbus` major versions until `ksni` moves to 6. `tauri-plugin-single-instance` 2.5.5 already needs `zbus` 5, so `ksni` adds no new major version. Checked 2026-12-15 with `cargo tree` on a probe crate. Checked 2026-12-28: ksni 0.4.0 (2026-12-24, zbus `^6`, MSRV 1.89) is out, but tray-icon 0.29.0 still requires `^0.3.9`; 0.3.9 unifies with zbus 5.19.1. Unifies with zbus 5.19.2 since WP-0.8i. |
| tray-icon | 0.28.0 | 2026-12-03 | MIT OR Apache-2.0 | 1.92 | Direct dependency of the desktop app (D-44): `default-features = false`, feature `ksni`, on Linux and Windows. Tauri's own `tray-icon` feature stays off (it resolves 0.27.0 and makes the CLI depend on AppIndicator packages). On Linux the tree then has `muda` 0.22.2 (Apache-2.0 OR MIT), `ksni` and `zbus`, and no `libappindicator` or `gtk` crate (probe compiled 2026-12-15). Windows build not tested. Checked 2026-12-28: 0.29.0 (2026-12-23) is out and requires `ksni ^0.3.9`; its license, MSRV and features were not re-checked |
| libappindicator, libappindicator-sys | 0.10.0 | 2026-11-19 | Apache-2.0 OR MIT | 1.92 | Not used after D-44. They are the default `tray-icon` backend, which loads `libayatana-appindicator3.so.1` at run time and panics when it is missing. Listed so that a reviewer knows why `default-features = false` is required |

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
| @angular/localize | 22.3.4 | 2026-12-17 | MIT | Adopted (D-48): runtime translation loading, same version as `@angular/core` | Same version as the other `@angular/*` packages |
| fluent-bundle | 0.16.0 | 2025-05-22 | Apache-2.0 OR MIT | Adopted (D-48): backend strings | |
| fluent-langneg | 0.14.2 | 2025-10-23 | Apache-2.0 OR MIT | Adopted (D-48): locale negotiation | 0.13.1 (2025-10-24) is a backport release; 0.14.2 is the newest stable by version (the crate record's `newest_version` field says 0.13.1 because it sorts by date). 0.14.x depends on `icu_locid` `^1.4` (resolved to 1.5.0, row below), not on `unic-langid`, so negotiation needs no `unic-langid`. 0.14.0 and 0.14.1 were Apache-2.0 only; 0.14.2 is dual. `fluent-bundle` 0.16.0 still depends on `fluent-langneg ^0.13` and `unic-langid ^0.9`: adding it brings both back into the tree. Read from crates.io dependency lists and the lock file, 2026-12-15 |
| icu_locid | 1.5.0 (2.0.0, 2025-10-14, also exists) | 2024-05-28 | Unicode-3.0 | Adopted with `fluent-langneg` 0.14.2 (D-48) | Transitive; `fluent-langneg` 0.14.2 requires `^1.4`, so 2.0.0 is not selected. Rust 1.67. Unicode-3.0 is permissive and on the D-44 list ("Unicode"). Version 1.4.0 has the licence field "non-standard"; the lock file holds 1.5.0, which says Unicode-3.0 |
| unic-langid | 0.9.6 | 2025-05-09 | MIT OR Apache-2.0 | Adopted (D-48): language identifiers | |
| fluent-syntax | 0.12.0 | 2025-05-22 | Apache-2.0 OR MIT | Adopted (D-48): parity test that parses the `.ftl` files | |
| sys-locale | 0.3.2 | 2024-11-01 | MIT OR Apache-2.0 | Adopted (D-48): system language on desktop | Still the newest release on 2026-12-15 (2 years old); Rust 1.56. It has no dependency on Linux and Windows targets (`libc` is for Android, `js-sys` and `web-sys` for wasm) |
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
| @angular/core, common, compiler and the rest of `@angular/*` | 22.3.4 | 2026-12-17 | MIT | Node `^22.22.3 \|\| ^24.15.0 \|\| >=26.0.0` | |
| @angular/cdk | 22.3.4 | 2026-12-16 | MIT | `@angular/core`, `common`, `forms`, `platform-browser` `^22.0.0 \|\| ^23.0.0`; rxjs `^6.5.3 \|\| ^7.4.0` | |
| @angular/cli, @angular/build | 22.3.2 | 2026-12-16 | MIT | Node `^22.22.3 \|\| ^24.15.0 \|\| >=26.0.0`; `@angular/build` accepts vitest `^4.0.8 \|\| ^5.0.0` | |
| typescript | 6.0.3 for Angular 22 (npm `latest` is 7.1.2, 2026-12-17; `@angular/compiler-cli` 22.3.4 still requires `>=6.0 <6.1`, checked 2026-12-22) | 2026-04-16 for 6.0.3 | Apache-2.0 | `@angular/compiler-cli` 22.3.3 requires `>=6.0 <6.1` | Compatibility pin (Pins table, D-44): Angular 22 rejects TypeScript 7 |
| rxjs | 7.8.2 | 2025-02-22 | Apache-2.0 | none declared | `latest` tag is 7.8.2; 9.0.0-beta.1 is only on `next`. Observer style (rule 5) uses 7.8.2 |
| npm (`packageManager` field, both `package.json` files) | 12.2.3 declared (latest, 2026-11-18) | 2026-11-18 | Artistic-2.0 | Node `^22.22.2 \|\| ^24.15.0 \|\| >=26.0.0` for 12.2.3 | Moved from 11.21.3 (the `next-11` dist tag) by WP-0.8e; a major version is not a pin reason. The Node 26.15.1 that CI installs bundles its own npm; the field records the version the lock files were produced with |
| @tauri-apps/api | 2.13.0 | 2026-11-28 | Apache-2.0 OR MIT | none declared | The Rust crate is 2.13.1; keep the same minor |
| @tauri-apps/plugin-autostart | 2.7.0 | 2026-10-01 | MIT OR Apache-2.0 | none declared | Same version as the crate |
| @tauri-apps/plugin-notification | 2.8.1 | 2026-11-10 | MIT OR Apache-2.0 | none declared | |
| @tauri-apps/plugin-global-shortcut | 2.4.1 | 2026-10-10 | MIT OR Apache-2.0 | none declared | |
| @tauri-apps/plugin-dialog | 2.9.0 | 2026-11-30 | MIT OR Apache-2.0 | none declared | |
| @tauri-apps/plugin-deep-link | 2.6.3 | 2026-10-28 | MIT OR Apache-2.0 | none declared | |
| @tauri-apps/plugin-window-state | 2.5.1 | 2026-11-30 | MIT OR Apache-2.0 | none declared | |
| vitest | 5.1.2 | 2026-11-25 | MIT | Node `^22.12.0 \|\| ^24.0.0 \|\| >=26.0.0` | Accepted by `@angular/build` |
| @playwright/test | 1.66.1 | 2026-12-17 | Apache-2.0 | Node 20 or newer | |
| jsdom | 31.3.0 | 2026-12-13 | MIT | Node `^22.22.2 \|\| ^24.15.0 \|\| >=26.0.0`; optional peer `@napi-rs/canvas` `^1.0.13` | Only if vitest needs it; not named by the plan |
| tslib | 2.9.1 | 2026-10-30 | 0BSD | none declared | Angular runtime helper; added by the orchestrator from WP-0.4b, release date to be re-checked at the next refresh |
| eslint | 10.17.0 | 2026-12-11 | MIT | | Lint; release date to be re-checked at the next refresh |
| @eslint/js | 10.0.1 | 2026-02-06 | MIT | | Listed explicitly next to eslint |
| typescript-eslint | 8.77.0 | 2026-12-21 | MIT | | |
| angular-eslint | 22.8.0 | 2026-11-18 | MIT | | |
| prettier | 3.10.3 | 2026-12-14 | MIT | | `htmlWhitespaceSensitivity: strict` keeps i18n messages intact (WP-0.4b) |
| @types/node | 26.6.12 | 2026-12-10 | MIT | | |
| caniuse-lite | transitive (lock file) | | CC-BY-4.0 | | Build-time browser data through the Angular build, not bundled; not on the D-44 license list, WP-0.5 allow list must decide |
| style-dictionary | 5.8.1 | 2026-12-16 | Apache-2.0 | Node 22 or newer | DESIGN_TOKENS.md says "Style Dictionary 4": the latest is 5.x (D-44). Header comment: the file option `showFileHeader: false` removes it. Tested with 5.8.0 on 2026-12-13 (`css/variables`, `json/nested`, `javascript/es6`, `typescript/es6-declarations`, W3C `$type` and `$value` tokens): all four outputs had no `//` or `/*`; without the option `css/variables` starts with `/** Do not edit directly, this file was auto-generated. */`. Source: `lib/common/formatHelpers/fileHeader.js` ("showFileHeader is true by default"). Reading of the real `design/tokens.json` is for WP-0.6 | Updated to 5.8.1 by WP-0.6a. Requirement `^5.8.1` since WP-0.8e (was the exact `5.8.1`); `package-lock.json` fixes the version.
| lucide (core, `lucide` 1.91.0, ISC) and `@lucide/angular` 1.91.0 (peer `@angular/core >=17`) | not used | 2026-12-12 | ISC | | DESIGN_TOKENS.md section 4 says icons come from the owner's Figma set in `design/icons/`, not from lucide. The old `lucide-angular` 1.0.0 only lists Angular 13 to 21 as peers. No row needed unless the owner confirms lucide |

## Fonts and test infrastructure

| Item | Version | Released | License | Source | Checked | Notes |
|---|---|---|---|---|---|---|
| Inter | 4.1 | 2024-11-16 | SIL OFL 1.1 | [S29] | 2026-12-13 | Reserved Font Name "Inter". Bundled in the apps; cannot be sold on its own. Not Apache or MIT, flagged below |
| JetBrains Mono | 2.304 | 2023-01-14 | SIL OFL 1.1 | [S30] | 2026-12-13 | No newer release since 2023 |
| Toxiproxy (server and CLI) | 2.13.0 | 2026-10-14 | MIT | [S31] | 2026-12-13 | Faults named in PLANNING_RESEARCH.md are in 2.x |
| cargo-deny | 0.22.3 | 2026-12-03 | MIT OR Apache-2.0 | [S27] | 2026-12-13 | CI downloads the musl release archive and checks its sha256 (WP-0.5b) |
| libfuzzer-sys (`desktop/fuzz` only) | 0.4.13 | 2026-06-04 | (MIT OR Apache-2.0) AND NCSA | https://crates.io/crates/libfuzzer-sys | 2026-12-23 | Fuzzing engine, built with the pinned stable toolchain (WP-1.3d). Own lock file outside the workspace, never shipped. Transitive: arbitrary 1.5.0, jobserver 0.1.36 (MIT OR Apache-2.0) |
| Gradle License Report (`com.github.jk1.dependency-license-report`, artifact `com.github.jk1:gradle-license-report`) | 3.1.6 | 2026-12-01 | Apache-2.0 | https://github.com/jk1/Gradle-License-Report | 2026-12-21 | Build-logic classpath only (WP-0.5b, D-70). Limitation: its tasks do not support the configuration cache, so `checkLicenses` discards the cache entry; exit when a release supports it |
| actionlint (CI workflow linter, wdt-devops-engineer.md) | 1.7.12 | 2026-03-30 | MIT | [S33] | 2026-12-13 | Release is 8 months old; no newer release found |
| winapp CLI (`@microsoft/winappcli`, Windows package identity for Tauri, wdt-devops-engineer.md) | 0.9.0 | 2026-12-21 | MIT | [S34] | 2026-12-22 | Pre-1.0. Microsoft's Tauri guide is cited in PLANNING_RESEARCH.md |
| Renovate (`renovate` on npm) | 45.47.3 | 2026-12-21 | AGPL-3.0-only (npm package license field) | [S28], [S32] | 2026-12-22 | Dashboard-only mode (D-24). Run it as the hosted app or a CI tool; do not vendor or link its code |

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
| libayatana-appindicator (system library, FU-19) | Source files: LGPL-3.0 or LGPL-2.1 (either); build files and packaging: GPL-3.0. Arch lists GPL-3.0-only for the package | Loaded at run time for the Linux tray; also copied into the AppImage by the Tauri CLI. LGPL, not GPL, for the library code | Not shipped, not required and not installed on build hosts after D-44 (the tray uses `ksni`). Kept as a record; see `docs/research/FU-19-tray-crypto-lint.md` |
| libappindicator (Canonical, system library, FU-19) | Library sources `src/app-indicator.*`: LGPL-2.1 (Debian) or LGPL-2.1 and LGPL-3.0 (Fedora); the rest GPL-3.0. Arch lists GPL-3.0-only | Same use as above | Not shipped, not required and not installed on build hosts after D-44 (the tray uses `ksni`). Kept as a record; see `docs/research/FU-19-tray-crypto-lint.md` |
| JMH (`org.openjdk.jmh`, FU-18) | GPL-2.0 with the Classpath Exception | Test-only benchmark source set, never shipped | Architect decision FU-21 |
| ksni | Unlicense | Public-domain dedication; permissive in effect. Used by the Linux tray (D-44) | None; list it in the third-party notices |
| GPL or LGPL in any other row | none found | | rquickshare (GPL-3.0) stays out, as decided in D-18 |

## CI actions and runner tools (WP-0.5a)

Pinned by full commit SHA in `.github/workflows/`, with the tag next to each `uses:` line. Checked 2026-12-15 with the GitHub releases API.

| Action or tool | Version | Commit SHA or checksum | Released | Notes |
|---|---|---|---|---|
| actions/checkout | v7.0.1 | 3d3c42e5aac5ba805825da76410c181273ba90b1 | 2026-07-20 | `persist-credentials: false` everywhere |
| actions/setup-java | v6.3.0 | d1374f8ac74474200d16ef8ecee22c7ae7a51880 | 2026-11-14 | Temurin 17 (toolchain) and 21 (daemon) |
| gradle/actions (setup-gradle) | v6.5.0 | e8fca55a592a1b6a1217db26eec54c8faaf5aceb | 2026-12-11 | `cache-provider: basic`, because the default enhanced cache is proprietary; its cache is disabled, `actions/cache` in `jdk-gradle-setup` caches Gradle with a fallback to the previous entry and saves only after a successful job (WP-0.5i); no build scans |
| actions/setup-node | v7.2.0 | 8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce | 2026-12-02 | Node 26.15.1 |
| actions/setup-python | v7.1.0 | 6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 | 2026-10-22 | Python 3.13 |
| actions/cache | v6.1.0 | 55cc8345863c7cc4c66a329aec7e433d2d1c52a9 | 2026-06-26 | |
| Swatinem/rust-cache | v2.9.3 | d1527c8f67ef9af357290475d4af4b0fab8f12e0 | 2026-10-20 | |
| actions/upload-artifact | v7.0.2 | cf430e030ddbb5b0abf93d22962f4752f3646cd9 | 2026-10-07 | failed-run artifacts kept 7 days |
| Android cmdline-tools | 24.0 | `commandlinetools-linux-17093898_latest.zip`, sha1 004febf4fc1c08a429c3a8bb9811ce5b48c69652 | | `sdkmanager` hands off to the Android CLI; `~/.androidrc` and `--no-metrics`, opt-out checked in CI (Q-42). The CLI it downloads at run time has no checksum check yet (WP-0.5b) |
| actionlint (local check only) | 1.7.12 | `actionlint_1.7.12_linux_amd64.tar.gz`, sha256 8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8 | | not used in CI yet |
| Runners | `ubuntu-24.04`, `windows-latest` | | | Ubuntu pinned so apt package names stay stable |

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
- [S38] Gradle plugin `ru.vyarus.animalsniffer`: https://plugins.gradle.org/m2/ru/vyarus/animalsniffer/ru.vyarus.animalsniffer.gradle.plugin/maven-metadata.xml and https://repo1.maven.org/maven2/ru/vyarus/gradle-animalsniffer-plugin/2.0.1/gradle-animalsniffer-plugin-2.0.1.pom
- [S39] Plugin README, change log and configuration guide: https://github.com/xvik/gradle-animalsniffer-plugin (`README.md`, `CHANGELOG.md`, `src/doc/docs/guide/configuration.md`, `src/doc/docs/guide/use/java.md`, `src/doc/docs/guide/suppress.md`)
- [S40] Animal Sniffer: https://repo1.maven.org/maven2/org/codehaus/mojo/animal-sniffer/maven-metadata.xml and the 1.29.2 POM and JAR (MIT, parent `animal-sniffer-parent`)
- [S41] Signatures: https://repo1.maven.org/maven2/com/toasttab/android/gummy-bears-api-19/ (README https://github.com/open-toast/gummy-bears) and https://repo1.maven.org/maven2/net/sf/androidscents/signature/android-api-level-19/
- [S42] `snow` 0.10.3 source: https://static.crates.io/crates/snow/snow-0.10.3.crate (`src/resolvers/mod.rs`, `src/types.rs`, `src/resolvers/default.rs`, `src/handshakestate.rs`); crates.io API for `hkdf`, `sha2`, `subtle`, `zeroize`, `ksni`, `tray-icon`: https://crates.io/api/v1/crates/<name>
- [S43] `tauri-cli` 2.13.1, `tauri-bundler` 2.11.1, `tray-icon` 0.27.0, `libappindicator-sys` 0.10.0 sources from crates.io, read 2026-12-14
- [S36] Style Dictionary 5.8.0 package and test: https://registry.npmjs.org/style-dictionary/-/style-dictionary-5.8.0.tgz (`lib/common/formatHelpers/fileHeader.js`)
- [S34] winapp CLI release: https://github.com/microsoft/winappCli/releases/tag/v0.8.0 and https://registry.npmjs.org/@microsoft/winappcli

## Open items inside this file

- OQ-1 is closed (D-39) and amended by D-51: JDK 21 runs the Gradle daemon, JDK 17 is the toolchain.
- No primary source found for the AGP version that removes legacy multidex (see the multidex note); D-55 does not depend on it.
- Items that could not be checked from a primary source: kotlinx.coroutines and kotlinx.serialization API 19 support (bytecode checks only), BouncyCastle's Android statement, whether a newer Android SDK Build-Tools than 36.0.0 exists, and whether `adaptive-navigation3` 1.3.0 works with `navigation3-ui` 1.2.2 (its POM asks for 1.0.0; WP-2.5 proves the pair).
