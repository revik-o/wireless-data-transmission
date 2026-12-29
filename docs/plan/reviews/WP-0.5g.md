# WP-0.5g reviews

## Engineer report summary (wdt-devops-engineer, 2026-12-29)

- Gradle: `actions/setup-java` with `cache: gradle` saves only after a successful job; the cache of `setup-gradle` is disabled; `entry=2` gives a new key, so the partial entry is never restored.
- Rust: `CARGO_PROFILE_DEV_DEBUG=0` in the Linux and Windows workflows (no line numbers in test backtraces); the installers job restores the entry of Desktop Windows and never saves; `linux-packages` caches no target directory.
- The Robolectric key follows the list of jars. `cargo test` runs with `--no-fail-fast`. The emulator legs stay on one entry (a split costs 692 MiB). `windows-shell-spike` stays until WP-5.1.

| Sum in MiB (limit 10,240, target 9,216) | before | after |
|---|---|---|
| one generation | 9,710 | 7,106 |
| and a second Rust generation | 14,132 | 8,924 |
| and a second Gradle generation instead | 13,085 | 10,481 |
| both | 17,507 | 12,299 |

- "Before" is measured, "after" is an estimate from local builds (ratio 0.61), with no Windows measurement. Two generations of everything do not fit; two Rust generations do, and these are the ones that come several times a week.
- Cost: `linux-packages` about 3 minutes more, installers about 10 s; the first run after the change is cold.
- actionlint and 41 script tests pass. To prove by a push: `Cache is disabled` and `Cache saved with the key: setup-java-...gradle-` in Android, emulator and supply chain; the `Cache Key:` block of the installers job equal to that of Desktop Windows; in the second run exact hits.

## Code review round 1 (wdt-code-reviewer, sonnet, 2026-12-29): REQUEST_CHANGES

- Blocking: `android.yml:73`: without `~/.m2/repository/org/robolectric` the naming step fails the job. That happens with an exact Gradle hit (all unit tests from the build cache, no jar downloaded) and no Robolectric entry, and the job then stays red, because a failed job saves nothing.
- Non-blocking: put the table per cache here; a scheduled run on `main` and the promotion pull request cannot read the caches of the integration branch, so the installers job, which saves nothing now, always builds Rust cold there (accepted cost).
- Proven from the source at the pinned commits: `setup-java` saves only when `job.status` is `success`; each workflow has its own key; the old partial entry is unreachable; `cache-disabled` clears nothing; `shared-key: windows` gives the key of Desktop Windows; `--no-fail-fast` still fails the job; nothing relies on debug information except line numbers in test backtraces.
- Only a push can show: the log lines above, the real sizes, exact hits in the second run, and, only with a failed run, that nothing is saved.

## Fix round 1 (2026-12-29), confirmed by the orchestrator in the diff

- No directory or no jar: the step ends with 0, writes no key and says "There are no Robolectric jars to save."; the save step also needs a key that is not empty. Run by the engineer against four homes; the save condition was evaluated locally, not by GitHub.

| Cache | Key | Saver | MiB before (measured) | MiB after | Basis (after) |
|---|---|---|---|---|---|
| Rust, Windows | `v0-rust-windows-*` | Desktop Windows | 1850 | 960 | estimated |
| Rust, Linux | `v0-rust-rust-*` | Desktop Linux | 1234 | 570 | estimated |
| Rust, Linux packages | `v0-rust-linux-packages-*` | Desktop extended | 626 | 110 | estimated |
| Rust, Windows installers | `v0-rust-windows-installers-*` | Desktop extended; after: none, restores Windows | 534 | 0 | by design |
| Cargo registry | `v0-rust-cargo-*` | Supply chain | 110 | 110 | unchanged |
| Rust, reliability | `v0-rust-reliability-*` | Reliability | 62 | 62 | unchanged |
| Rust, shell spike | `v0-rust-windows-shell-spike-*` | Desktop extended | 6 | 6 | unchanged |
| Gradle, Android | `setup-java-Linux-x64-gradle-<hash>` | Android | 1561 | at most 1561 | estimated |
| Gradle, supply chain | same pattern | Supply chain | 1122 | at most 1122 | estimated |
| Gradle, emulator | same pattern | Android emulator, first successful leg | 692 | at most 692 | estimated |
| Virtual device API 37 / 19 | `virtual-device-<level>-<hash>` | Android emulator | 1108 / 149 | 1108 / 149 | unchanged |
| Robolectric | `robolectric-<catalog>-<jar list>` | Android | 133 | 133 | measured size |
| Playwright, npm (3), Tauri CLI (2), pip | unchanged | their jobs | 523 | 523 | unchanged |

The new wrapper entry `setup-java-Linux-x64-gradle-wrapper-<hash>` is counted inside the three Gradle entries.

## First run after the push (d6d82f6, 2026-12-29): six workflows green

Measured in MiB: Rust Windows 836, Rust Linux 483, Linux packages 110, Gradle Android 1,433, supply chain 994, emulator 659, wrapper 128, Robolectric 133. All below the estimates. All stored caches together, old generation included: 9,461. The Robolectric key carries the jar list. Two parallel jobs that save the same key: the second says "Unable to reserve cache", which is harmless. Both virtual-device saves failed (known, FU-133 a). Still open: exact hits in the second run, and a failed job that saves nothing.

Second Android run (52433269514, 725beb8): exact hits for Gradle, wrapper and Robolectric. Still open: a failed job that saves nothing, which only a failure can show.

Failed run 52456175661 (2026-12-29, 429 from Maven Central): it saved no Gradle entry, so the last open point is proven. It also shows a gap: `setup-java` has no fallback to an older entry, so every changed Gradle file starts cold (WP-0.5i).
