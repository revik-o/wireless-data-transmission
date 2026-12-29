# WDT — Wireless Data Transmission (v2.0.0)

Open-source, AirDrop-style app: send files, folders, clipboard and call events directly between devices on the local network. No accounts, no cloud, end-to-end encrypted. Platforms: Android 4.4 (API 19) through Android 17 (API 37), phones and tablets; desktop on Linux (X11 and Wayland), the primary desktop, and Windows 11 (D-66).

This file is loaded by every agent. Keep it short. Details live in `docs/`.

## Non-negotiable code rules (full guide: `docs/style/CODING_STYLE.md`)

1. No comments in source code. None: no line, block, doc, KDoc, rustdoc, TODO, license header or commented-out code. Explanations go to `docs/`. The style gate (`tools/style-gate`) enforces this on every edit.
2. Full, unabbreviated names for everything we declare: `deviceIdentifier` not `deviceId`, `connection` not `conn`, `maximumParallelStreams` not `maxStreams`, and for Kotlin and Rust constants `MAXIMUM_PARALLEL_STREAMS` not `MAX_STREAMS`. Allowed acronyms are listed in `tools/style-gate/configuration.json`.
3. Kotlin lambdas always name their parameter. Never use the implicit `it`.
4. DRY, KISS, Single Responsibility: one reason to change per class, file and module. No `Utils`, `Helper`, `Manager` grab-bags.
5. Observer style for anything that changes over time: `subscribe()` returns a stream, then operators are chained. Kotlin Flow, Rust `Stream`, Angular signals and RxJS.
6. Builder style for constructing objects with three or more fields: `TransferOffer.builder().transferIdentifier(...).title(...).build()`.
7. Dependencies at their latest stable version. A deviation is a pin of one of three kinds (D-38): an old OS needs it, a vendor's documented compatibility range ends below the latest, or no stable release meets a hard requirement (pre-release build and test tools only, exact version). Each pin names its reason and exit condition in `docs/research/VERSION_BASELINE.md`.
8. Every change ships with tests. No skipped or ignored tests without a linked decision in `docs/plan/DECISIONS_NEEDED.md`.

## Key architecture decisions (details: `docs/architecture/DECISIONS.md`)

- Monorepo: `android/` (Kotlin, Gradle), `desktop/` (Rust Cargo workspace + Tauri 2 + Angular), `design/`, `docs/`, `tools/`.
- Android ships two product flavors from one codebase: `legacy` (minSdk 19, View UI, pinned AndroidX) and `modern` (minSdk 24, Compose UI, latest AndroidX). Everything below the UI is shared.
- Android is pure Kotlin. No Rust or NDK on Android.
- One wire protocol, two native implementations (Kotlin and Rust), kept identical by shared conformance vectors and interop tests. The spec is `docs/protocol/PROTOCOL.md`. How the Kotlin and Rust sockets meet on the wire: `docs/architecture/CROSS_LANGUAGE_NETWORKING.md`.
- Transfers must survive network loss, crashes, full disks and sleep without corrupting or losing data. Invariants, failure catalog and the test lab: `docs/testing/TRANSFER_RELIABILITY.md`.
- Secure channel: Noise `XX` handshake (`Noise_XX_25519_ChaChaPoly_SHA256`) over TCP. Pairing by QR code, or by comparing a six-digit short authentication string derived from the handshake hash and two random values exchanged by commitment (D-91).
- Product: display name "Wireless Data Transmission", "WDT" in identifiers (D-27); English, Russian and Ukrainian with every string externalized (D-33); dark theme only in v2.0 (D-34); no relay in v2.0 (D-30).
- Dependency injection: Metro (compile-time) on Android, an explicit composition root built with builders in Rust, and Angular DI in the frontend.

## Repository map

```
android/            Gradle root: build-logic/, core/*, localization/, data/, platform/, presentation/, ui-modern/, ui-legacy/, app/
desktop/            Cargo workspace: crates/*, src-tauri/ (Tauri app), frontend/ (Angular)
design/             tokens.json and icons/ from the owner's Figma export (docs/design/DESIGN_TOKENS.md), figma-export/ (raw, never read by code)
app-refs/           Figma screenshots: the visual source of truth
docs/               plan/, architecture/, protocol/, style/, design/, features/, testing/, research/, knowledge/
tools/style-gate/   Comment and naming gate used by hooks and CI
tools/branch-guard/ Hook that enforces the branch policy and the lanes (owner-only, protected)
tools/agent-lanes.json  Which agent may write which paths (owner-only, protected)
tools/transfer-lab/ Fault-injection runner and scenarios for transfer reliability
```

## Sources of truth (higher wins when they disagree)

1. `docs/architecture/DECISIONS.md`
2. `docs/protocol/PROTOCOL.md`
3. `docs/plan/MASTER_PLAN.md` and the work package brief you were given
4. `docs/style/CODING_STYLE.md`
5. `app-refs/` with `docs/design/DESIGN_INVENTORY.md`

If two sources conflict, stop and report the conflict to the orchestrator. Never silently pick one.

## Commands

Phase 0 work packages create these commands. When a command changes, the engineer reports it and the orchestrator updates this table.

| Purpose | Command |
|---|---|
| Android unit tests, all modules, both flavors | `cd android && ./gradlew test` (also runs the build-logic TestKit tests) |
| Android static checks | `cd android && ./gradlew lint detektMain detektTest ktlintCheck animalsnifferMain` (lint runs all four variants; `animalsnifferMain` checks `core/*` and `presentation` against Android API 19, D-56; `detektMain` and `detektTest` run detekt with type resolution on every source set and variant, and `check` runs them too) |
| Android build, both flavors | `cd android && ./gradlew assembleLegacyDebug assembleModernDebug` (release, unsigned, R8: `assembleLegacyRelease assembleModernRelease`; dex report and legacy single-dex check: `python3 .github/scripts/apk_dex_report.py --help`, tests `python3 -B -m unittest discover -s .github/scripts/tests`) |
| Android instrumented tests | `cd android && ANDROID_SERIAL=<API 19 emulator> ./gradlew connectedLegacyDebugAndroidTest`, then `ANDROID_SERIAL=<API 37 emulator> ./gradlew connectedModernDebugAndroidTest` (`ANDROID_SERIAL` is needed when more than one device is connected; AVDs `WDT_API_19` and `Medium_Phone_API_37.0`; includes the `core/crypto` tests, whose times are logged as `WdtCryptoMeasurement`) |
| Android screenshots | `cd android && ./gradlew recordRoborazziModernDebug recordRoborazziLegacyDebug` |
| Rust tests and checks | `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check` |
| Frontend tests and checks | `cd desktop/frontend && npm run lint && npm test && npm run e2e` |
| Desktop app dev run | `cd desktop && cargo tauri dev` |
| Design tokens | `cd tools/design-tokens && npm ci --ignore-scripts && npm run generate && npm test` (generated files are committed; CI fails when they are stale, D-13) |
| Supply chain checks | `cd desktop && cargo deny --locked check`; `cd desktop/frontend && npm run check:licenses && npm run test:license-policy && npm run audit:production && npm run build:statistics && npm run check:bundle-inputs`; `cd android && ./gradlew checkLicenses`; list consistency: `python3 -B -m unittest discover -s .github/scripts/tests -p test_policy_list_consistency.py` (D-70, `docs/architecture/SUPPLY_CHAIN.md`) |
| Conformance vectors | `python3 tools/vector-generator/generate_vectors.py` (then commit the files; CI runs `--check`); tests: `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .` |
| Interop suite | `cd desktop && cargo build -p wdt-cli`, then `cd android && ./gradlew :core:interop-tests:test` |
| Desktop startup performance | `python3 tools/performance-lab/performance_lab.py desktop-startup --binary desktop/target/release/wdt-desktop --runs 20 --display <spare X display, never your own> --output-directory <dir>` (add `--record` for DS5; build with `cd desktop && cargo tauri build --no-bundle`; tests: `cd tools/performance-lab && python3 -B -m unittest discover -s tests -t .`) |
| Reliability lab, CI scenarios | `python3 tools/transfer-lab/transfer_lab.py run --suite ci` (CI adds `--environment ci`; netem scenarios run locally only with `run --suite netem`, Q-37) and `python3 tools/transfer-lab/transfer_lab.py selftest` (Linux; rootless through `unshare` locally, under sudo in CI; build `spikes/S3/desktop` first; see `tools/transfer-lab/README.md`); tests: `cd tools/transfer-lab && python3 -B -m unittest discover -s tests -t .`; the shared Python modules of the tools live in `tools/python-support` (tests: same command in that folder) |
| Rust fuzzing | `python3 desktop/fuzz/fuzz_campaign.py --seconds-per-target 600` (Linux x86-64; corpora and logs under `~/.cache/wdt-fuzz`); tests: `cd desktop/fuzz && python3 -B -m unittest discover -s tests -t . && cargo fmt --all --check && cargo clippy --locked --all-targets -- -D warnings` |
| Style gate | `python3 tools/style-gate/style_gate.py check --changed --scope=<your lane path>` (the parser loads from the git-ignored `tools/style-gate/.python-packages`, see its README Setup; tests: `python3 -B -m unittest discover -s tools/style-gate/tests`) |
| Branch guard dry run | `python3 tools/branch-guard/branch_guard.py check "<command>"` |

## Workflow

- Agents work only on the branch `v2.0.0-AI-agents`, in the main checkout. No other branches, no worktrees, no tags, no merges, no force pushes (decision D-24). `tools/branch-guard` enforces this on every tool call.
- `main` receives only verified and reviewed code: a promotion pull request from `v2.0.0-AI-agents` after the owner passes a checkpoint. Only the owner merges it.
- Work happens in work packages (WP) defined in `docs/plan/MASTER_PLAN.md`. Engineers change files inside their lane (`tools/agent-lanes.json`) and never commit. The orchestrator commits each reviewed WP as one commit, `WP-<id>: <title>`, with an explicit path list, and pushes it. CI runs on every push.
- Definition of done: acceptance criteria met, tests added and passing, reliability suites green where the brief names them, style gate clean, reviewers approved, committed and pushed, CI green, `docs/plan/STATUS.md` updated.
- Unclear requirement: write the question in `docs/plan/DECISIONS_NEEDED.md` with a proposed default, then continue with the default unless the decision cannot be undone.
- Lessons that would save the next agent time go to `docs/knowledge/LESSONS_LEARNED.md`, one line each.
- Session state never lives only in a conversation. A fresh orchestrator session resumes from `docs/plan/STATUS.md` "Resume point" by following `docs/plan/RESUME.md`.

## Agent roster

| Agent | Model | Use for |
|---|---|---|
| wdt-orchestrator | opus | Main session. Plans, delegates, gates, commits and pushes, keeps STATUS.md |
| wdt-architect | opus | Decisions, protocol spec, module contracts |
| wdt-researcher | sonnet | Version checks and platform API research with sources |
| wdt-android-engineer | sonnet | Kotlin, Android modules, both flavors |
| wdt-rust-engineer | sonnet | Rust crates, Tauri backend, OS integration on desktop |
| wdt-angular-engineer | sonnet | Angular frontend and design system |
| wdt-devops-engineer | sonnet | Gradle build logic, CI, packaging, signing setup |
| wdt-test-engineer | sonnet | Conformance vectors, interop, emulator, E2E and screenshot tests |
| wdt-code-reviewer | opus | Every WP: correctness, style, SRP, DRY, KISS, tests |
| wdt-security-reviewer | opus | WPs tagged `security` |
| wdt-design-reviewer | opus | WPs tagged `ui`: compares screenshots with `app-refs/` |

## Never

- Commit secrets, keystores, signing passwords or `.env` files.
- Create branches, worktrees or tags, merge anything, push anywhere but `origin v2.0.0-AI-agents`, or open any pull request other than the promotion request.
- Work around the branch guard, or change protected paths: `.claude/`, `.git/`, `tools/branch-guard/`, `tools/agent-lanes.json`. Those belong to the owner.
- Disable a check, test or lint rule to make a build pass.
- Rerun a failing reliability or interop test until it passes. A flaky transfer test is a bug: keep the seed and the traces, and report it.
- Copy code from GPL projects (for example rquickshare). Clean-room only, see the Quick Share decision.
- Add analytics, telemetry or any network call outside the local network, except opt-in link previews.
