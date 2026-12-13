# R-2: F-Droid

Owner: `wdt-researcher`. Task FU-3. Checked 2026-12-13. Feeds D-29 (distribution channels) and D-37 (keys).

## Summary

| Question | Finding | Confidence |
|---|---|---|
| Reproducible build signed by the developer's key | Supported. The recipe in `fdroiddata` gets `Binaries:` (download URL of the developer's signed APK) and `AllowedAPKSigningKeys:` (the expected signing certificate). F-Droid builds from source, copies the developer's signature onto its unsigned build, and publishes only if the result verifies ("Publishing only takes place if there is a proper match"). F-Droid never signs those apps itself | High (F-Droid documentation) |
| What reproducibility requires | A byte-identical unsigned APK from clean source. Documented traps: embedded timestamps, VCS info (`vcsInfo`) when the build is not from a clean tagged tree, baseline profile (`baseline.prof` and `baseline.profm`) differences, mixed JDKs, absolute build paths. Sign with `apksigner` because the signature-copy algorithm matches it. `dependenciesInfo` is not mentioned on the page; the setting that removes the signed dependency blob from the APK is a separate recommendation and its necessity was not confirmed here | High for the listed traps; the dependency-info point is unverified |
| Oldest Android the current F-Droid client runs on | The current stable client 2.0.3 (released 2026-10-29, tag `2.0.3`) and the 2.0.1 build in the repository index have minSdk 24 (Android 7.0), targetSdk 37. The 1.x series from 1.17 to 1.23.1 had minSdk 23. Android 4.4 (API 19) devices therefore cannot run any current F-Droid client; the lowest minSdk of older 1.x clients (before 1.17) was not checked | High |
| Legacy flavor (minSdk 19) on F-Droid | The inclusion policy has no minSdk rule. The repository still lists apps by their manifest minSdk; users on API 19 to 22 must install the APK from the f-droid.org website or another route, since no current client runs there. Whether F-Droid builds two flavors of one application ID as two APKs was not checked and must be confirmed with a recipe draft | Medium |

## 1. Developer-signed reproducible builds

F-Droid, "Reproducible Builds" [F1]:

- F-Droid publishes the upstream developer's APK only after confirming that it matches a build made from the `fdroiddata` recipe. The check copies the signature from the developer's APK onto F-Droid's unsigned build and verifies it. This works only when the APK is byte-identical before and after signing apart from the signature. v2 and v3 signatures cover every byte; v1 only the contents. The algorithm is the one used by `apksigner`.
- Recipe fields: `Binaries:` (or `Builds.binary`) points to the developer's APK; `AllowedAPKSigningKeys` pins the expected key. If the downloaded APK does not match the build, the version is skipped.
- To publish both signatures (so that people who installed from Play or from direct download can update from F-Droid): run `fdroid signatures` on the developer's APK and keep the signature files in the app's metadata directory; `fdroid publish` then copies them onto the F-Droid build.
- Gradle recommendations on the same page: build releases from a clean tree at the tagged commit (disable `vcsInfo` only as a last resort), avoid embedded timestamps, handle baseline profile differences (rerun until they match, build on the same CPU core count, or disable the ArtProfile tasks), remove unused JDKs because "different toolchains may produce different binaries", and use the same working directory to avoid embedded path differences.

Consequences for WDT:

- The release job must produce an unsigned APK deterministically from a tag (pinned JDK 17, pinned Gradle wrapper, no timestamps, no baseline profile tasks unless proven stable) and sign it with `apksigner`. A CI job that builds twice on different working directories and compares the unsigned APKs belongs to the DevOps lane (D-29 verification item).
- Pins in `VERSION_BASELINE.md` (Kotlin, AGP, Gradle, JDK 17) must stay fixed per tag; dependency versions must be exact (no dynamic versions); the Gradle dependency verification file is a sensible companion (not part of the F-Droid page).
- Signing key: the developer-signed route needs the project's own release key, which is also what Play App Signing needs if the owner wants one signature across channels (R-1 section 7). Whether to share one key across channels is the owner's decision (D-29 and D-37).

## 2. Inclusion rules relevant to WDT

F-Droid Inclusion Policy [F2]:

- All applications must be FLOSS. WDT is Apache-2.0 or MIT, so it qualifies; the dependency tree must also be free (no proprietary libraries such as Google Play services or Firebase). The WDT rules already exclude both.
- Trackers, advertising and analytics libraries are forbidden. WDT has none (CLAUDE.md "Never").
- The app must be buildable from public source; binary dependencies must come from source builds, Debian or trusted Maven repositories. Maven Central and Google Maven are the repositories used by the baseline; the `fdroid` buildserver's accepted set was not checked.
- Anti-Features are warning labels, not automatic rejection. Possible labels for WDT: `NonFreeNet` does not apply (no non-free services); the opt-in relay and link previews (CLAUDE.md "Never") might need a label; check against the Anti-Features list when writing the recipe.
- Apps should have been developed in public for at least 3 months (exceptions exist).
- No minSdk rule is stated.

## 3. F-Droid client versions

Data from the F-Droid repository index (`index-v2.json`, timestamp 2026-12-10) and from the client's Git tags in GitLab (2026-12-13) [F3, F4]:

| Client version | Date | minSdk | Source |
|---|---|---|---|
| 2.1.0-alpha1 | 2026-12-11 | 24 (targetSdk 37) | `app/build.gradle.kts` on master |
| 2.0.3 (stable, current) | 2026-10-29 | 24 | tag `2.0.3` |
| 2.0.1 (in the repository index) | 2026-09-27 | 24 (targetSdk 37) | repository index |
| 1.23.1 | 2025-07-22 | 23 | tag `1.23.1` |
| 1.23.2 (last 1.x) | 2026-02-18 | not read | release list |
| 1.17 to 1.22.0 | 2024 to 2025 | 23 | tags |

So the oldest supported device for the current client is Android 7.0 (API 24). The modern flavor (minSdk 24) and F-Droid's client therefore have the same floor. The legacy flavor on API 19 to 23 relies on manual download or on Obtainium-style tools (not researched).

## Conflicts with decisions

None. D-29's "verify" items resolve as: F-Droid developer-signed reproducible builds are supported; the F-Droid client itself needs API 24, so API 19 to 23 users cannot use the F-Droid app (this should be written into D-29 and the install documentation).

## New dependencies for the baseline

None. Tool note for the DevOps lane: `fdroid` server tools and the `fdroiddata` recipe are outside the repository; `apksigner` comes with Build-Tools 36.0.0 (already in the baseline).

## Sources

- [F1] F-Droid, Reproducible Builds: https://f-droid.org/docs/Reproducible_Builds/ (fetched 2026-12-13)
- [F2] F-Droid, Inclusion Policy: https://f-droid.org/docs/Inclusion_Policy/ (fetched 2026-12-13)
- [F3] F-Droid repository index: https://f-droid.org/repo/index-v2.json (downloaded 2026-12-13; repo timestamp 2026-12-10)
- [F4] F-Droid client source: https://gitlab.com/fdroid/fdroidclient (tags and `app/build.gradle`, `app/build.gradle.kts`; read 2026-12-13); stable version list https://f-droid.org/api/v1/packages/org.fdroid.fdroid
