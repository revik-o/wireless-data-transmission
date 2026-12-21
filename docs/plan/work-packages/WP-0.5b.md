# WP-0.5b: CI supply chain: cargo deny, npm licenses and audit, Gradle license report

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `.github/workflows/supply-chain.yml` (new), `desktop/deny.toml` (new), `desktop/frontend/package.json` and `desktop/frontend/package-lock.json` (scripts and dev dependencies only), a license configuration file under `desktop/frontend/` (new), `android/build-logic/` and `android/gradle/libs.versions.toml` (license report plugin and its configuration), license allow-list files under `android/` (new, for example `android/config/licenses/`)
- Tags: security
- Depends on: WP-0.5a (push checks), WP-0.8, committed
- Size estimate: M (under 800 changed lines, excluding lock file churn)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Goal

D-44 defines which licenses may ship and which may only build or test. After this WP, CI enforces that policy and checks for known vulnerabilities in the Cargo, npm and Gradle trees. A dependency with a forbidden license or a known advisory fails the run.

## Scope

1. **Cargo** (`desktop/deny.toml`, run as `cargo deny check` in `desktop/`):
   - `licenses`: the D-44 shipped allow list, one list for the whole workspace (D-44, "Build and test dependencies", point 4).
   - `advisories`: the RustSec database.
   - `bans`: duplicate majors are warnings, except where a pair is needed. The `zbus` 5 and 6 pair (`ksni` 0.3.9 pulls 5, the baseline is 6) is an explicit, named exception with its reason; revisit it at the phase 3 dependency refresh.
   - `sources`: crates.io only.
2. **npm** (in `desktop/frontend/`):
   - A license check that splits the production tree (`dependencies`, shipped list) from the `devDependencies` tree (wider list, which adds EPL-1.0, EPL-2.0 and CC-BY-4.0 for `caniuse-lite`, D-44).
   - `npm audit --omit=dev` fails on high or critical. Audit of the dev tree is reported but does not fail the run.
   - Use a maintained license tool at its latest stable version, or a short Node script that reads `package-lock.json` (no comments; it must have tests if it contains logic). Pick the smaller option.
   - Install-script allow list: list which packages in the lock file run install scripts today (D-44 notes mention esbuild, `@parcel/watcher`, lmdb, msgpackr-extract). Propose in the report whether CI should run `npm ci --ignore-scripts` plus an explicit rebuild of the allowed packages. Implement it only if it is small and the frontend build and tests still pass.
3. **Gradle** (Android):
   - A license report plugin at its latest stable version, applied through build logic.
   - The shipped runtime classpaths (`legacyReleaseRuntimeClasspath`, `modernReleaseRuntimeClasspath`) are checked against the shipped list. Every other configuration is checked against the wider list, which adds EPL-1.0 (junit 4.13.2), EPL-2.0, and GPL-2.0-only with the Classpath exception for `org.openjdk.jmh` only (D-44 points 1 and 2).
   - One Gradle task fails the build on a violation. Add the command to the report so the orchestrator can update CLAUDE.md.
   - Vulnerability scanning for Gradle: if a free, offline-capable option exists (for example the OSV scanner reading a generated lock or SBOM), propose it in the report, but do not add it in this WP.
4. **Workflow** `.github/workflows/supply-chain.yml`:
   - Triggers: push to `v2.0.0-AI-agents` when a manifest, lock file, `deny.toml`, license configuration or the workflow itself changes; pull requests into `main`; a nightly schedule (advisories change without pushes); `workflow_dispatch`.
   - Separate jobs for Cargo, npm and Gradle, so a failure names its ecosystem.
   - Follow the WP-0.5a conventions:
     - every action pinned by full commit SHA, with its version tag as the only YAML comment;
     - `permissions: contents: read`;
     - `concurrency` that cancels superseded runs on the same branch;
     - no secrets;
     - caches as in the existing workflows.
   - Install `cargo-deny` at the version in VERSION_BASELINE.md (test infrastructure table) or newer if a newer stable exists. Report the version.
   - Android SDK steps: only the Gradle license task is needed. Reuse the SDK setup of `android.yml` only if the task really needs the SDK.

## Out of scope

- Bundles, PKGBUILD, emulators and placeholders (WP-0.5c), Renovate, SBOM publishing, changing any existing workflow beyond what this check needs, product code, and any change to DECISIONS.md. If D-44 does not cover a license you find, list the package, its license and its tree in the report instead of allowing it.

## Inputs to read

- `docs/style/CODING_STYLE.md` (YAML, shell, Kotlin build logic)
- `docs/architecture/DECISIONS.md` D-44 ("Licenses of shipped code", "Scope", "Build and test dependencies"), D-38, D-20
- `docs/plan/work-packages/WP-0.5a.md` "Scope" points 4 and 5 (action pinning, least privilege)
- `docs/research/VERSION_BASELINE.md` test infrastructure table (cargo-deny row)
- The existing `.github/workflows/*.yml` for runner setup and caches

## Acceptance criteria

1. `cargo deny check` in `desktop/` passes locally. Removing a crate's license from the allow list in a scratch copy of `deny.toml` makes it fail.
2. The npm license check passes on the current lock file and splits production from dev, so a package with a license allowed only for dev fails if it appears in `dependencies`. Show this with a test or a dry run against a scratch copy.
3. The Gradle license task passes, and checks the shipped classpaths against the shipped list. Show that junit is accepted only outside the release runtime classpaths.
4. The workflow is valid. Run `actionlint` if it is installed (say whether it is), and check `python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" .github/workflows/supply-chain.yml`.
5. The existing checks still pass for the touched areas. Android: `./gradlew test` and the static checks in CLAUDE.md. Frontend: `npm run lint && npm test`.
6. Style gate clean on the changed files.

## Required tests

- A negative proof for each ecosystem: a forbidden license, or a dev-only license in the shipped tree, makes the check fail. Prove it with a scratch copy or a test fixture, never by committing a bad dependency.
- A build logic TestKit test if the license configuration in `android/build-logic` contains logic beyond plugin application.
- Reliability: none.

## Commands to run

- `cd desktop && cargo deny check`
- `cd desktop/frontend && npm run lint && npm test` and the new license and audit scripts
- `cd android && ./gradlew <license task> test lint detektMain detektTest ktlintCheck animalsnifferMain`
- `python3 tools/style-gate/style_gate.py check --changed --scope=.github` and `--scope=android/build-logic` and `--scope=desktop/frontend` (the ones that apply)

## Notes from the orchestrator

- Look up versions in the registries; do not guess. Report each new tool, action or plugin with its exact version, release date, license and source. The orchestrator writes them into VERSION_BASELINE.md.
- `npm install` of a new dev dependency is allowed in `desktop/frontend/` only. Do not run `npm audit fix`.
- Stop and report before passing 800 changed lines, excluding lock files.
- Report in under 40 lines (OR-5):
  - CHANGED PATHS (`git status --porcelain`; mark new files with `git add -N`);
  - COMMANDS RUN with results;
  - NEW DEPENDENCIES;
  - the new CLAUDE.md command row;
  - licenses found that D-44 does not cover;
  - the install-script proposal;
  - SHARED FILE CHANGES PROPOSED.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
