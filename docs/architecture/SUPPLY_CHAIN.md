# Supply chain checks

Owner: `wdt-architect`. Decisions D-44 (license policy) and D-70 (lists, exceptions, advisories, install scripts; status notes of 2026-12-21 after the WP-0.5b reviews, FU-53, and of 2026-12-22, FU-57). Configuration files carry no comments. So every exception, advisory ignore and ban skip in them has a row here, with its reason and exit condition. The work package that adds or removes an entry proposes the row change in its report, and the architect writes it before the commit. The dependency refresh at each phase exit goes through every row.

## Checks

| Ecosystem | Command and configuration | Scope | Fails on |
|---|---|---|---|
| Cargo | `cargo deny check` in `desktop/`, `desktop/deny.toml` | Whole workspace, Linux and Windows targets, all features, one list (D-44 point 4) | A license outside the shipped list; any advisory not ignored below (vulnerability, unmaintained in any crate, yanked); a source other than crates.io; a wildcard version |
| npm | `npm run check:licenses` in `desktop/frontend/`, `license-policy.json` | Lock file: production tree against the shipped list, development tree against the build and test list; the source of every entry. Bundle inputs against the production tree exceptions (D-70 point 4) | A license outside its list; a lock entry whose `resolved` is not under `https://registry.npmjs.org/` or that has no `integrity` (section "Sources"); a production tree exception for a package with a file in the bundle |
| npm | `npm run audit:production` | Production tree | A high or critical advisory |
| npm | `npm run audit:development` | Whole tree | Never; it reports only |
| npm, generator | `npm run check:licenses` in `tools/design-tokens/`, which runs `desktop/frontend/scripts/check-licenses.mjs` on its own lock file with `desktop/frontend/license-policy.json` | The generator's lock file: a development tree only (`style-dictionary` `^5.8.1`, resolved by the lock file, and its dependencies; nothing of it ships), against the build and test list; the source of every entry | A license outside the build and test list; a lock entry that breaks the source rule (section "Sources") |
| npm, generator | `npm run audit:development` in `tools/design-tokens/` | Whole tree | Never; it reports only |
| Gradle | `./gradlew checkLicenses` in `android/`, `android/config/licenses/` | `legacyReleaseRuntimeClasspath` and `modernReleaseRuntimeClasspath` against the shipped list; every other configuration against the build and test list | A license outside its list; a shipped classpath name that does not exist (a renamed flavor would otherwise pass empty) |

The workflow `.github/workflows/supply-chain.yml` has four jobs: `cargo`, `npm` (the frontend), `npm-design-tokens` (the generator, since WP-0.6a) and `gradle`. It runs on pushes that change a manifest, a lock file (including `tools/design-tokens/package.json` and `package-lock.json`), a check configuration, `desktop/.cargo/`, `desktop/frontend/.npmrc`, `desktop/rust-toolchain.toml` or a Gradle build file, on pull requests into `main`, nightly, and on demand. GitHub runs `schedule` only from the default branch, so the nightly run starts once promotion P1 brings the workflow to `main`.

## Allow lists

- Shipped: Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, Zlib, CC0-1.0, Unlicense, Unicode-3.0, MPL-2.0, OFL-1.1, 0BSD, Apache-2.0 WITH LLVM-exception.
- Build and test: the shipped list, plus EPL-1.0, EPL-2.0, CC-BY-4.0 and BlueOak-1.0.0. Also `org.openjdk.jmh` under any license (D-44 point 2). On Gradle this entry applies outside the shipped classpaths, not only in the `jmh` configurations: the license report plugin (jk1) cannot limit an entry to one configuration. The shipped check still fails if JMH reaches a release classpath.

The same list appears in each check: `deny.toml` carries the shipped list, `license-policy.json` and the Gradle files carry both.

## List consistency

The consistency test `.github/scripts/policy_list_consistency.py` (WP-0.8b), with its tests in `.github/scripts/tests/test_policy_list_consistency.py`, keeps the copies of each list equal. The step "Consistency of the license and permission lists" of `.github/workflows/python-tools.yml` runs it on every push that changes one of the files below, the scripts or the workflow, on pull requests into `main`, and on demand. It fails when:

- the three license lists disagree: `desktop/deny.toml` `licenses.allow`, `desktop/frontend/license-policy.json` `shippedLicenses` and `android/config/licenses/shipped-licenses.json` hold the same shipped list; `android/config/licenses/build-and-test-licenses.json` holds the shipped list plus `buildAndTestExtraLicenses`; the named modules of each Gradle file equal the entries of `.github/scripts/policy_list_exceptions.json` for that list (section "Named license exceptions");
- the three Tauri permission sources disagree: the permissions of the capability files in `desktop/src-tauri/capabilities/` equal the `allowed` list of `tools/package-check/release-policy.json`; the application permissions among them (those without a `:`) equal `allow-<command>` for each command in `IpcCommandNames::WITH_HANDLER` of `desktop/crates/wdt-ipc-contract/src/ipc_command_names.rs`, and `desktop/src-tauri/build.rs` still generates the permissions from that list; and no permission that the release policy forbids is allowed or granted;
- any list holds an entry twice, or an exception has no list or no reason.

## Named license exceptions

The named license exceptions live in `.github/scripts/policy_list_exceptions.json`: one entry per exception, with its name, the list it belongs to, the module pattern, the license string and the reason with its exit. It holds the Gradle rows of the table below and the JMH entry of the build and test list; no entry belongs to the shipped Gradle list. The consistency test (section "List consistency") fails when a Gradle file names a module that the file lacks, or the reverse. The npm exception stays in the `exceptions` of `desktop/frontend/license-policy.json`, which the npm check reads. A work package that adds, changes or removes an exception changes the file and the row here together.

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
| RUSTSEC-2026-0370 (unmaintained) | `zvariant` 5 | Comes with `zbus` 5, which `tauri-plugin-single-instance` 2.5.5 requires (and `ksni` 0.3.9 once the tray lands) | `zbus` 5 leaving the lock: both crates on `zbus` 6, checked at the phase 3 dependency refresh. The three ignores leave together |
| RUSTSEC-2026-0371 (unmaintained) | `zbus_names` 4 | As above | As above |
| RUSTSEC-2026-0372 (unmaintained) | `zvariant_derive` 5 | As above | As above |

There is no ban skip. WP-0.5c removed the `zbus@5` skip (FU-56): the lock holds `zbus` 5.19.0 alone, through `tauri-plugin-single-instance` 2.5.5. `ksni` 0.3.9 (tray, D-44) and the first `zbus` 6 consumer arrive in phase 3. The work package that brings `zbus` 6 into the lock next to `zbus` 5 adds the skip again, with a row (D-70 status notes).

Only unmaintained advisories may be ignored. A vulnerability advisory is fixed by an update or by removing the crate, or needs its own decision (D-70 point 5). This is a review convention: cargo-deny does not check the kind of an ignored advisory, so the code and security reviewers check every ignore against its row. A `bans.skip` entry exists only while both versions of its pair are in the lock.

## Sources

- npm: every lock entry has `resolved` under `https://registry.npmjs.org/` and an `integrity` value, enforced by `npm run check:licenses` (`scripts/lock-source-policy.mjs`, with tests) since WP-0.5b round 3. A look-alike host such as `registry.npmjs.org.example` fails.
- Cargo: crates.io only, no git sources (`[sources]` in `deny.toml`), and `cargo deny --locked check`.
- Gradle: no source rule yet; repository content filters, dependency verification and wrapper validation are follow-up FU-54.
- `desktop/.cargo/config.toml` and `desktop/frontend/.npmrc` do not exist. A change that creates or edits either needs the owner's review before it is committed: either file can change where packages come from or how they install, and not every such change shows in the checks above. For example, Cargo source replacement keeps the crates.io source string in `Cargo.lock`.

## What the checks do not cover

The checks catch license regressions, known advisories and unexpected sources. They do not catch a malicious publisher: license fields are self-declared, and a hostile release with a clean license and no advisory passes every check. Lock file diffs therefore need human review: the code reviewer reads every lock file diff for new packages, new versions and changed sources. The npm exceptions match by the package path in the lock, so an alias that takes an excepted name would inherit the exception; the same lock diff review catches it.

## Install scripts

CI installs with `npm ci --ignore-scripts`, a flag on the command and never an `.npmrc` setting (D-70 point 6), in both npm scopes. No package in the generator's lock file has an install script. These packages in the frontend lock file have install scripts, and none of them is needed: `@parcel/watcher`, `esbuild`, `fsevents` (macOS only), `lmdb` and `msgpackr-extract`. A package that needs its install script gets an architect decision and an explicit `npm rebuild <package>` step.

## Files that ship outside the package managers

No check above sees these files, because no lock file lists them. Each has a row here, and the code reviewer checks a change to them against its row.

| Files | Version | License | License text | Rule |
|---|---|---|---|---|
| Inter: `desktop/frontend/src/fonts/Inter-*.woff2`, `android/design-resources/src/main/res/font/inter_*.ttf` (regular, medium, semibold, bold) | 4.1 | OFL-1.1, Reserved Font Name "Inter" | `tools/design-tokens/font-licenses/Inter-OFL-1.1.txt` | Complete and unmodified, no subsetting (D-44, D-33). `src/font-files.json` of the generator maps them |
| JetBrains Mono: `desktop/frontend/src/fonts/JetBrainsMono-*.woff2`, `android/design-resources/src/main/res/font/jetbrains_mono_*.ttf` (regular, medium) | 2.304 | OFL-1.1 | `tools/design-tokens/font-licenses/JetBrainsMono-OFL-1.1.txt` | As above |

The OFL asks that every copy of the fonts carries the copyright notice and the license. Until WP-8.4, the texts live only in the repository. WP-8.4 ships them in the third-party notices file of every artifact that contains the fonts: both APKs, the Windows installers and the Linux packages. A new version or a new face changes the row in the same work package, and VERSION_BASELINE.md.

## Configuration

The state that D-70 asks for, reached in the WP-0.5b commit (7527d50); WP-0.5c removed the `zbus@5` skip, WP-0.6a added the generator scope, and WP-0.8b added the consistency test and the exceptions file.

- `desktop/deny.toml`: `0BSD` and `Apache-2.0 WITH LLVM-exception` in `licenses.allow`; no `licenses.exceptions`. Advisories and bans as in the table above.
- `desktop/frontend/license-policy.json`: both new licenses in `shippedLicenses`, and `BlueOak-1.0.0` in `buildAndTestExtraLicenses`. `exceptions` holds `caniuse-lite` with `CC-BY-4.0` and its tree, `production`. `scripts/license-policy.mjs` matches the tree of an exception, and a bundle check fails when an input of the esbuild metafile from `ng build --stats-json` lies inside a package with a production tree exception. Both have tests.
- `tools/design-tokens/package.json`: `style-dictionary` `^5.8.1`, resolved by the lock file, as a development dependency (WP-0.8e), and the script `check:licenses`, which reuses the frontend's check script and policy file, so both npm scopes follow one list.
- `android/config/licenses/shipped-licenses.json`: both new licenses.
- `android/config/licenses/build-and-test-licenses.json`: both new licenses, plus `CC-BY-4.0` and `BlueOak-1.0.0`; the JMH entry and the five named entries stay.
- `.github/scripts/policy_list_exceptions.json`: the JMH entry and the five named Gradle entries, each with its reason (section "List consistency").
- Workflows: `npm ci --ignore-scripts` in the supply chain npm job, which also builds with `--stats-json` for the bundle check, in the `npm-design-tokens` job and `design-tokens.yml`, and in `desktop-linux.yml`, `desktop-windows.yml` and `desktop-extended.yml`.
