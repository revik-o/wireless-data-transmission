# WP-0.5a: CI push checks (Android, desktop on Linux and Windows, style gate)

- Owner agent: wdt-devops-engineer
- Lane: E, exclusive (nothing runs in lanes A or B at the same time)
- Path scope: `.github/` (new), `.gitattributes` (new), `.gitignore`. Also test files needed for the Windows-only checks listed below, inside `desktop/src-tauri/src/` and only as `#[cfg(windows)]` tests. Report any other change you need.
- Tags: build, ci
- Depends on: WP-0.3 to WP-0.3d, WP-0.4a to WP-0.4g (all committed)
- Split of WP-0.5: 0.5a push checks (this brief), 0.5b supply chain (`cargo deny`, npm audit and license lists, Gradle license report), 0.5c extended checks (bundles including the Arch `PKGBUILD`, emulators, interop and reliability and performance placeholders, the release-CSP smoke check).

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You never commit, push or run `gh workflow run`. The orchestrator commits after review, pushes, and watches the runs with the GitHub CLI. If a run fails, you get its log in a follow-up round.

## Goal

Every push to `v2.0.0-AI-agents` runs the push checks on GitHub-hosted runners and finishes in under 25 minutes with warm caches.

## Scope

1. Workflows under `.github/workflows/`. Triggers: push to `v2.0.0-AI-agents`, pull requests into `main`, `workflow_dispatch`. Path filters skip a workflow when nothing it checks changed, and skip everything for documentation-only pushes (`docs/**`, `*.md` outside code folders).
   - **Android** (ubuntu): JDK per `docs/research/VERSION_BASELINE.md` (daemon 21, toolchain 17), Gradle cache, the Android SDK with a pinned cmdline-tools version, installed with `--no-metrics`. The commands are those in CLAUDE.md: `./gradlew test`, `./gradlew lint detektMain detektTest ktlintCheck animalsnifferMain`, `./gradlew assembleLegacyDebug assembleModernDebug`.
   - **Desktop Linux** (ubuntu): the WebKitGTK and other packages from `docs/research/DEVELOPER_PREREQUISITES.md` (Debian section; check the Ubuntu runner names), the Rust toolchain from the workspace, a Cargo cache, `cargo test --workspace`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo fmt --all --check`. In `desktop/frontend`: Node per the baseline, `npm ci`, `npm run lint`, `npm test`, `npm run e2e` with the Playwright browser cached.
   - **Desktop Windows** (windows-latest):
     - `cargo test --workspace` and `cargo clippy --workspace --all-targets -- -D warnings`. This compiles `link_refusing_open_options_windows.rs` and `windows_clock_reading.rs` for the first time.
     - Build the app once with `cargo tauri build --no-bundle` and start it with `WDT_STARTUP_TRACE`. The check passes when the first contentful paint mark appears in the trace (D-62 point 4 note), and fails on any `contentSecurityPolicyViolation` entry.
     - A `#[cfg(windows)]` test that a file symlink at the startup trace path and at the settings path is refused and its target stays unchanged. Creating a symlink needs developer mode or the symlink privilege: if the runner lacks it, the test must report skipped with that reason, never pass silently. Report which happened.
   - **Style gate** (ubuntu): `python3 tools/style-gate/style_gate.py check` over the files changed by the pushed commits (see `tools/style-gate/` for its CI mode), with `tools/style-gate/requirements.txt` installed.
2. `.gitattributes` at the root: `* text=auto eol=lf`, plus `binary` for images, icons, the Gradle wrapper jar and fonts. `desktop/frontend/src/app/bridge/generated/ipc-contract.ts` must check out with LF on Windows, because the binding test compares it byte for byte.
3. `.gitignore`: add `.idea/`.
4. Pin every action by full commit SHA with the version tag next to it in the `uses:` line, for example `actions/checkout@<sha>` followed by its tag. The no-comments rule applies only to source code, but YAML comments are allowed only for these version tags. Look up the latest stable release of each action and give sources. Report them as NEW DEPENDENCIES rows for `docs/research/VERSION_BASELINE.md`.
5. Least privilege: `permissions: contents: read` at the top of every workflow, `concurrency` that cancels superseded runs on the same branch, and no secrets.

## Out of scope

The supply-chain checks (0.5b), bundles, emulators, placeholders and the nightly schedule (0.5c), and Renovate.

## Inputs to read

- `CLAUDE.md`, the Commands table.
- `docs/research/VERSION_BASELINE.md`: toolchain rows only (JDK, Gradle, AGP, Rust, Node, Tauri CLI).
- `docs/research/DEVELOPER_PREREQUISITES.md`: the Linux and Windows sections.
- `docs/architecture/DECISIONS.md`: D-24 (branch policy), D-44 (no telemetry: CI must not install the metrics-collecting Android CLI) and the D-62 point 4 note only.
- `docs/knowledge/LESSONS_LEARNED.md`.

## Acceptance criteria

1. `actionlint` passes on every workflow. Install it into your scratchpad and say which version. If it cannot be installed, use a YAML schema check and say so.
2. The jobs mirror the CLAUDE.md commands exactly, with no extra flags that weaken them.
3. Each local equivalent that can run on this host was run once and passes: the Android commands, the Linux desktop commands and the style gate in CI mode.
4. The path filters are proven: list which workflows a docs-only push, an `android/`-only push and a `desktop/frontend/`-only push would start.

## Notes from the orchestrator

- Token budget rules (`docs/plan/STATUS.md`): no long log pastes. Report in under 80 lines: CHANGED PATHS (`git status --porcelain`; use `git add -N` for new files; no `??` left in scope), COMMANDS RUN with results, NEW DEPENDENCIES (actions with SHA, tag, release date and source), the expected job list and its estimated duration, and OPEN QUESTIONS.
- Do not use the GitHub CLI for anything that changes state. You may read action releases with `gh release view` or `gh api` if that is easier than the web.

## Outcome (filled by the orchestrator after the commit)

- Committed 7c66e5b after 2 review rounds. The first Windows run failed (6 IPC tests used the Linux origin); fixed by WP-0.5a-fix (eb8c567). All four workflows are now green.
- Windows symlink tests: they ran, with 3 passed and no `SKIPPED`, so the runner allows symlink creation.
- Windows real-app start: all ten startup marks were reported, with no policy violation.
- The first cold Windows run took about 40 minutes, inside the 60-minute timeout.
