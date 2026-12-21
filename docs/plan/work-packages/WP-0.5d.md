# WP-0.5d: CI extended checks, Android: emulators on API 19 and 37, interop and reliability placeholders

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope:
  - `.github/workflows/` (a new `android-emulator.yml`, and new `interop.yml` and `reliability.yml` placeholders);
  - `docs/testing/MANUAL_TEST_CHECKLIST.md` (FU-47 lines only);
  - `android/` only if an instrumented test task needs a CI-only Gradle property (report it).
- Tags: none
- Depends on: WP-0.5a, WP-0.5c, committed
- Size estimate: S to M (cap 800 changed lines)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

The instrumented Android tests run on real emulators in CI: the legacy flavor on API 19, and the modern flavor on API 37. The interop and reliability workflows exist as named placeholders, so their check names are stable before WP-1.10 and WP-0.7 fill them.

## Scope

1. `android-emulator.yml`:
   - Triggers: nightly schedule, `pull_request` into `main`, `workflow_dispatch`, and `push` to `v2.0.0-AI-agents` path-filtered to the workflow file only. That last trigger proves the workflow before promotion; the WP-0.5c review found that schedule and dispatch work only once the file is on `main`.
   - A matrix of two jobs:
     - API 19 x86 running `connectedLegacyDebugAndroidTest`;
     - API 37 x86_64 running `connectedModernDebugAndroidTest`.
   - KVM on the Linux runner. Cache the AVD snapshot.
   - The Android SDK setup follows `android.yml`: pinned cmdline-tools, `--no-metrics` and the `~/.androidrc` opt-out check (Q-42).
   - Before the first run, research whether API 19 x86 and API 37 system images still exist for the hosted runner. If the emulator action cannot run API 19 (a KitKat image under the newest emulator), report the failing step and propose an alternative: a pinned older emulator build is a D-38 pin and needs the orchestrator. Do not guess.
   - Upload the test reports as artifacts, retention 7 days.
2. `interop.yml` and `reliability.yml` placeholders:
   - Triggers: `workflow_dispatch`, `pull_request` into `main`, and `push` path-filtered to the workflow file.
   - One job each that prints which work package will fill it (WP-1.10 and WP-0.7) and succeeds.
   - No `continue-on-error`, so a future real check cannot be hidden.
3. FU-47 in `docs/testing/MANUAL_TEST_CHECKLIST.md`:
   - line 7 becomes "Workstation (Debian 13, KDE Plasma, Wayland)";
   - line 34 becomes "Debian (deb)", with no AppImage and no Arch (D-63, D-72);
   - add the H3 step "copy files on one device, pick Copy on the entry on another device, then paste (D-71)".

## Out of scope

- New instrumented tests, product code, the desktop workflows, signing, and the reliability lab itself (WP-0.7).

## Inputs to read

- `docs/style/CODING_STYLE.md`
- CLAUDE.md "Commands" (the instrumented test commands and AVD names)
- `.github/workflows/android.yml` (SDK setup, Q-42 opt-out)
- `docs/plan/work-packages/WP-0.5a.md` "Scope" points 4 and 5
- `docs/research/VERSION_BASELINE.md` "Android SDK command-line tools and the Android CLI"

## Acceptance criteria

1. actionlint reports 0 findings on all workflows, and the YAML loads.
2. The instrumented tests pass locally on both AVDs, `WDT_API_19` and `Medium_Phone_API_37.0`, with the CLAUDE.md commands. Say if an AVD is missing. Never touch the owner's running emulators: use `-read-only` or your own AVD copies, and stop only your own processes.
3. The emulator workflow's first push run is expected to pass. List the risks: image availability, KVM, boot time.
4. The placeholders succeed and name their filling WP.
5. The checklist lines are changed as above.

## Commands to run

- `cd android && ANDROID_SERIAL=<API 19 emulator> ./gradlew connectedLegacyDebugAndroidTest`, then `ANDROID_SERIAL=<API 37 emulator> ./gradlew connectedModernDebugAndroidTest`
- actionlint (scratchpad binary), `python3 -c "import yaml,sys; [yaml.safe_load(open(f)) for f in sys.argv[1:]]" .github/workflows/*.yml`
- `python3 tools/style-gate/style_gate.py check --changed --scope=.github`

## Notes from the orchestrator

- Every action is pinned by full commit SHA with its version tag as the only YAML comment. Workflows have `permissions: contents: read` and no secrets.
- Report under 40 lines (OR-5):
  - CHANGED PATHS (mark new files with `git add -N`);
  - commands with results;
  - NEW DEPENDENCIES (actions, system images with versions);
  - risks;
  - SHARED FILE CHANGES PROPOSED.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
