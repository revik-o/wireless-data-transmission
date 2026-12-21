# Supply chain checks

Owner: `wdt-architect`. Decisions D-44 (license policy) and D-70 (lists, exceptions, advisories, install scripts; status notes of 2026-12-21 after the WP-0.5b reviews, FU-53). Configuration files carry no comments. So every exception, advisory ignore and ban skip in them has a row here, with its reason and exit condition. The work package that adds or removes an entry proposes the row change in its report, and the architect writes it before the commit. The dependency refresh at each phase exit goes through every row.

## Checks

| Ecosystem | Command and configuration | Scope | Fails on |
|---|---|---|---|
| Cargo | `cargo deny check` in `desktop/`, `desktop/deny.toml` | Whole workspace, Linux and Windows targets, all features, one list (D-44 point 4) | A license outside the shipped list; any advisory not ignored below (vulnerability, unmaintained in any crate, yanked); a source other than crates.io; a wildcard version |
| npm | `npm run check:licenses` in `desktop/frontend/`, `license-policy.json` | Lock file: production tree against the shipped list, development tree against the build and test list; the source of every entry. Bundle inputs against the production tree exceptions (D-70 point 4) | A license outside its list; a lock entry whose `resolved` is not under `https://registry.npmjs.org/` or that has no `integrity` (section "Sources"); a production tree exception for a package with a file in the bundle |
| npm | `npm run audit:production` | Production tree | A high or critical advisory |
| npm | `npm run audit:development` | Whole tree | Never; it reports only |
| Gradle | `./gradlew checkLicenses` in `android/`, `android/config/licenses/` | `legacyReleaseRuntimeClasspath` and `modernReleaseRuntimeClasspath` against the shipped list; every other configuration against the build and test list | A license outside its list; a shipped classpath name that does not exist (a renamed flavor would otherwise pass empty) |

The workflow `.github/workflows/supply-chain.yml` runs on pushes that change a manifest, a lock file, a check configuration, `desktop/.cargo/`, `desktop/frontend/.npmrc`, `desktop/rust-toolchain.toml` or a Gradle build file, on pull requests into `main`, nightly, and on demand. GitHub runs `schedule` only from the default branch, so the nightly run starts once promotion P1 brings the workflow to `main`.

## Allow lists

- Shipped: Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, Zlib, CC0-1.0, Unlicense, Unicode-3.0, MPL-2.0, OFL-1.1, 0BSD, Apache-2.0 WITH LLVM-exception.
- Build and test: the shipped list, plus EPL-1.0, EPL-2.0, CC-BY-4.0 and BlueOak-1.0.0. Also `org.openjdk.jmh` under any license (D-44 point 2). On Gradle this entry applies outside the shipped classpaths, not only in the `jmh` configurations: the license report plugin (jk1) cannot limit an entry to one configuration. The shipped check still fails if JMH reaches a release classpath.

The same list appears in each check: `deny.toml` carries the shipped list, `license-policy.json` and the Gradle files carry both.

## Named license exceptions

The npm exception is limited to its tree. A Gradle exception applies to every configuration outside the two shipped classpaths, for the same jk1 reason as the JMH entry; the column says where the package was found. The shipped check keeps every one of them out of release artifacts (D-70 point 3).

A Gradle POM that lists several licenses passes when one of them is allowed, because Maven reads such a list as a choice. The `javax.annotation-api` row is such a case.

| Ecosystem | Package | Version when added | License string | Tree, or where found | Pulled in by | Exit |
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
| `bans.skip` `zbus@5` | `zbus` 5 next to the baseline `zbus` 6 | Not needed today: the lock holds `zbus` 5.19.0 alone, through `tauri-plugin-single-instance` 2.5.5, and cargo-deny warns `unnecessary-skip`. `ksni` 0.3.9 (tray, D-44) and the first `zbus` 6 consumer arrive in phase 3 | The next lane E work package removes the skip and this row. The work package that brings `zbus` 6 into the lock next to `zbus` 5 adds it again, with a row (D-70 status note) |
| RUSTSEC-2026-0370 (unmaintained) | `zvariant` 5 | Comes with `zbus` 5, which `tauri-plugin-single-instance` 2.5.5 requires (and `ksni` 0.3.9 once the tray lands) | `zbus` 5 leaving the lock: both crates on `zbus` 6, checked at the phase 3 dependency refresh. The three ignores leave together |
| RUSTSEC-2026-0371 (unmaintained) | `zbus_names` 4 | As above | As above |
| RUSTSEC-2026-0372 (unmaintained) | `zvariant_derive` 5 | As above | As above |

Only unmaintained advisories may be ignored. A vulnerability advisory is fixed by an update or by removing the crate, or needs its own decision (D-70 point 5). This is a review convention: cargo-deny does not check the kind of an ignored advisory, so the code and security reviewers check every ignore against its row. A `bans.skip` entry exists only while both versions of its pair are in the lock.

## Sources

- npm: every lock entry has `resolved` under `https://registry.npmjs.org/` and an `integrity` value, enforced by `npm run check:licenses` (`scripts/lock-source-policy.mjs`, with tests) since WP-0.5b round 3. A look-alike host such as `registry.npmjs.org.example` fails.
- Cargo: crates.io only, no git sources (`[sources]` in `deny.toml`), and `cargo deny --locked check`.
- Gradle: no source rule yet; repository content filters, dependency verification and wrapper validation are follow-up FU-54.
- `desktop/.cargo/config.toml` and `desktop/frontend/.npmrc` do not exist. A change that creates or edits either needs the owner's review before it is committed: either file can change where packages come from or how they install, and not every such change shows in the checks above. For example, Cargo source replacement keeps the crates.io source string in `Cargo.lock`.

## What the checks do not cover

The checks catch license regressions, known advisories and unexpected sources. They do not catch a malicious publisher: license fields are self-declared, and a hostile release with a clean license and no advisory passes every check. Lock file diffs therefore need human review: the code reviewer reads every lock file diff for new packages, new versions and changed sources. The npm exceptions match by the package path in the lock, so an alias that takes an excepted name would inherit the exception; the same lock diff review catches it.

## Install scripts

CI installs with `npm ci --ignore-scripts`, a flag on the command and never an `.npmrc` setting (D-70 point 6). These packages in the lock file have install scripts, and none of them is needed: `@parcel/watcher`, `esbuild`, `fsevents` (macOS only), `lmdb` and `msgpackr-extract`. A package that needs its install script gets an architect decision and an explicit `npm rebuild <package>` step.

## Configuration

The state that D-70 asks for, reached in the WP-0.5b commit (7527d50). Pending for the next lane E work package: removing the `zbus@5` skip (section "Advisory ignores and ban skips").

- `desktop/deny.toml`: `0BSD` and `Apache-2.0 WITH LLVM-exception` in `licenses.allow`; no `licenses.exceptions`. Advisories and bans as in the table above.
- `desktop/frontend/license-policy.json`: both new licenses in `shippedLicenses`, and `BlueOak-1.0.0` in `buildAndTestExtraLicenses`. `exceptions` holds `caniuse-lite` with `CC-BY-4.0` and its tree, `production`. `scripts/license-policy.mjs` matches the tree of an exception, and a bundle check fails when an input of the esbuild metafile from `ng build --stats-json` lies inside a package with a production tree exception. Both have tests.
- `android/config/licenses/shipped-licenses.json`: both new licenses.
- `android/config/licenses/build-and-test-licenses.json`: both new licenses, plus `CC-BY-4.0` and `BlueOak-1.0.0`; the JMH entry and the five named entries stay.
- Workflows: `npm ci --ignore-scripts` in the supply chain npm job, which also builds with `--stats-json` for the bundle check, and in `desktop-linux.yml` and `desktop-windows.yml`.
