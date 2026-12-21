# Reviews: WP-0.5b, CI supply chain: cargo deny, npm licenses and audit, Gradle license report

Round 1 (engineer) found licenses outside D-44; the architect settled them in D-70 (b27636a) and round 2 applied the config changes before review.

## wdt-code-reviewer (sonnet, lane E tooling, OR-5), 2026-12-21

VERDICT: APPROVE. Blocking: none.

Non-blocking:
- `android/build-logic/src/main/kotlin/wdt.license-check.gradle.kts:3`: jk1 ignores a missing configuration name; a flavor rename would make the shipped check pass empty. Guard plus TestKit case. (fixed in round 3)
- `android/config/licenses/build-and-test-licenses.json:44-79`: JMH and the five named entries apply to every non-shipped configuration; the register says per configuration. Reword the register to "outside the shipped classpaths". (FU-53, architect)
- `desktop/deny.toml:42`: `unnecessary-skip` warning for `zbus@5`; the lock has only zbus 5. Register wording. (FU-53)
- `.github/workflows/supply-chain.yml:48`: `schedule` runs only from the default branch; nightly starts after P1. (status note)
- `LicenseCheckTest.kt`: no proof that `0BSD` and `Apache-2.0 WITH LLVM-exception` are accepted, or that a named entry is rejected on a shipped classpath; CLI scripts untested. (fixed in round 3)
- `desktop/frontend/scripts/license-policy.mjs:1-50`: `parseLicenseExpression` about 50 lines; acceptable. (not changed)
- `ScopedLicenseReportData.kt`: overrides jk1 internals; upgrade risk, covered by TestKit tests and the version pin. (not changed)
- jk1 3.1.6 discards the configuration cache entry. (VERSION_BASELINE limitation)
- The bundle check matches only production-tree exceptions, as D-70 point 4 says. (not a defect)

Checked: npm shipped scoping, exception matching, bundle logic, workflow pins, permissions, cargo-deny sha256, path filters, register equals config, no comments, full names, named lambdas. Ran the style gate, cargo-deny, the npm policy tests, check:licenses, a scratch `npm ci --ignore-scripts` with build:statistics, check:bundle-inputs, audit and `npm test` (162), actionlint, and `./gradlew checkLicenses`.

## wdt-security-reviewer (sonnet, lane E tooling, OR-5), 2026-12-21

VERDICT: APPROVE. Blocking: none.

Non-blocking:
- `supply-chain.yml:96`: `cargo deny check` without `--locked`; also `desktop-linux.yml:71` `cargo test`. (fixed in round 3)
- No check of npm lock `resolved` hosts and `integrity`; fail-closed registry pinning with tests. (fixed in round 3)
- `supply-chain.yml:6-50`: path filters omit `desktop/.cargo/**`, `desktop/frontend/.npmrc`, `desktop/rust-toolchain.toml`, Gradle build files. (fixed in round 3)
- `supply-chain.yml:75-80`: add `--proto '=https' --tlsv1.2` to curl. (fixed in round 3)
- `desktop/deny.toml:11-17`: the three ignores are unmaintained-only with no patch, scoped by ID; D-70 point 5 is a convention, not a check. (FU-53)
- License fields are self-declared; the gates catch mistakes and license changes, not hostile publishers. A Gradle POM with several licenses passes if any one is allowed (Maven "choose one"). (FU-53 threat model)
- `license-policy.mjs:78-90`: exceptions key on the lock path name; an npm alias named `caniuse-lite` would inherit the exception. (accepted; lock diffs are reviewed)
- `android/settings.gradle.kts:18-21`: no content filters on repositories, no Gradle dependency verification, no wrapper validation in CI. Not a regression. (FU-54)
- `pree2e` still downloads Chromium without a checksum, as before this WP; `cargo install tauri-cli --locked` and `pip install` run in other workflows. (FU-54)

No findings on workflow injection or caches: no `pull_request_target`, no event values in `run:` lines, PR runs cannot write caches, the advisory database is not cached.
