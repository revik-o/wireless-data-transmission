# Supply chain checks

Owner: `wdt-architect`. Decisions D-44 (license policy) and D-70 (lists, exceptions, advisories, install scripts). Configuration files carry no comments. So every exception, advisory ignore and ban skip in them has a row here, with its reason and exit condition. The work package that adds or removes an entry proposes the row change in its report, and the architect writes it before the commit. The dependency refresh at each phase exit goes through every row.

## Checks

| Ecosystem | Command and configuration | Scope | Fails on |
|---|---|---|---|
| Cargo | `cargo deny check` in `desktop/`, `desktop/deny.toml` | Whole workspace, Linux and Windows targets, all features, one list (D-44 point 4) | A license outside the shipped list; any advisory not ignored below (vulnerability, unmaintained in any crate, yanked); a source other than crates.io; a wildcard version |
| npm | `npm run check:licenses` in `desktop/frontend/`, `license-policy.json` | Lock file: production tree against the shipped list, development tree against the build and test list. Bundle inputs against the production tree exceptions (D-70 point 4) | A license outside its list; a production tree exception for a package with a file in the bundle |
| npm | `npm run audit:production` | Production tree | A high or critical advisory |
| npm | `npm run audit:development` | Whole tree | Never; it reports only |
| Gradle | `./gradlew checkLicenses` in `android/`, `android/config/licenses/` | `legacyReleaseRuntimeClasspath` and `modernReleaseRuntimeClasspath` against the shipped list; every other configuration against the build and test list | A license outside its list |

The workflow `.github/workflows/supply-chain.yml` runs on pushes that change a manifest, a lock file or a check configuration, on pull requests into `main`, nightly, and on demand.

## Allow lists

- Shipped: Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, Zlib, CC0-1.0, Unlicense, Unicode-3.0, MPL-2.0, OFL-1.1, 0BSD, Apache-2.0 WITH LLVM-exception.
- Build and test: the shipped list, plus EPL-1.0, EPL-2.0, CC-BY-4.0 and BlueOak-1.0.0. Also `org.openjdk.jmh` under any license, in `jmh` configurations only (D-44 point 2).

The same list appears in each check: `deny.toml` carries the shipped list, `license-policy.json` and the Gradle files carry both.

## Named license exceptions

| Ecosystem | Package | Version when added | License string | Tree or configuration | Pulled in by | Exit |
|---|---|---|---|---|---|---|
| npm | `caniuse-lite` | 1.0.30001833 | `CC-BY-4.0` | Production tree | `@angular/localize` > `@babel/core` > `browserslist`; data read by the build in Node, never bundled | `@angular/localize` no longer pulling `@babel/core` into the production tree, or the bundle check finding a file of it |
| Gradle | `oro:oro` | 2.0.8 | Apache-1.1 | Build tools | detekt, ktlint | The tools dropping it |
| Gradle | `net.sf.kxml:kxml2` | 2.3.0 | "BSD style" | Android lint's own classpath | `androidLintTool` | Lint dropping it, or an SPDX identifier in its metadata |
| Gradle | `javax.annotation:javax.annotation-api` | 1.3.2 | CDDL-1.0 (chosen from CDDL-1.0 or GPL-2.0 with the Classpath exception) | Unit test classpaths | Test dependencies | The test dependency dropping it |
| Gradle | `com.googlecode.juniversalchardet:juniversalchardet` | 1.0.3 | MPL-1.1 | Root build script classpath | AGP and Gradle plugins | The plugins dropping it |
| Gradle | `org.jdom:jdom2` | 2.0.6 | "Similar to Apache License but with the acknowledgment clause removed" | Root build script classpath | AGP and Gradle plugins | The plugins dropping it |

If cargo-deny refuses `Apache-2.0 WITH LLVM-exception` in `allow`, `target-lexicon` keeps a Cargo exception and gets a row here (D-70 consequences).

## Advisory ignores and ban skips

| Entry | Crate | Reason | Exit |
|---|---|---|---|
| `bans.skip` `zbus@5` | `zbus` 5 next to the baseline `zbus` 6 | `ksni` 0.3.9 (tray, D-44) and `tauri-plugin-single-instance` 2.5.5 require `zbus` 5 | Phase 3 dependency refresh, or earlier when both release on `zbus` 6. Leaves together with the three ignores below |
| RUSTSEC-2026-0370 (unmaintained) | `zvariant` 5 | Comes with `zbus` 5 | As `zbus@5` |
| RUSTSEC-2026-0371 (unmaintained) | `zbus_names` 4 | Comes with `zbus` 5 | As `zbus@5` |
| RUSTSEC-2026-0372 (unmaintained) | `zvariant_derive` 5 | Comes with `zbus` 5 | As `zbus@5` |

Only unmaintained advisories may be ignored. A vulnerability advisory is fixed by an update or by removing the crate, or needs its own decision (D-70 point 5).

## Install scripts

CI installs with `npm ci --ignore-scripts`, a flag on the command and never an `.npmrc` setting (D-70 point 6). These packages in the lock file have install scripts, and none of them is needed: `@parcel/watcher`, `esbuild`, `fsevents` (macOS only), `lmdb` and `msgpackr-extract`. A package that needs its install script gets an architect decision and an explicit `npm rebuild <package>` step.

## Configuration

The state that D-70 asks for, to be reached before the WP-0.5b commit:

- `desktop/deny.toml`: `0BSD` and `Apache-2.0 WITH LLVM-exception` in `licenses.allow`; no `licenses.exceptions`. Advisories and bans as in the table above.
- `desktop/frontend/license-policy.json`: both new licenses in `shippedLicenses`, and `BlueOak-1.0.0` in `buildAndTestExtraLicenses`. `exceptions` holds `caniuse-lite` with `CC-BY-4.0` and its tree, `production`. `scripts/license-policy.mjs` matches the tree of an exception, and a bundle check fails when an input of the esbuild metafile from `ng build --stats-json` lies inside a package with a production tree exception. Both have tests.
- `android/config/licenses/shipped-licenses.json`: both new licenses.
- `android/config/licenses/build-and-test-licenses.json`: both new licenses, plus `CC-BY-4.0` and `BlueOak-1.0.0`; the JMH entry and the five named entries stay.
- Workflows: `npm ci --ignore-scripts` in the supply chain npm job, which also builds with `--stats-json` for the bundle check, and in `desktop-linux.yml` and `desktop-windows.yml`.
