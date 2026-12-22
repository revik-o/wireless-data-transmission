# Phase 0 exit, 2026-12-22

## Step 1, wdt-architect (opus): drift check

Committed as d917edf. Found 8 drifts and 5 gaps; added status notes to D-08, D-11, D-42, D-53 and D-55, and proposed D-75 (each spike is deleted by the WP that replaces its last use; owner question Q-59).
Follow-ups:
- WP-0.8f: R8, release APKs in CI, the legacy single-dex check.
- WP-0.8g: package rename (Q-60).
- Brief notes for WP-1.1, WP-1.2, WP-1.4, WP-1.11 and WP-3.1 (STATUS.md).

## Step 2, wdt-code-reviewer (opus): whole-phase review

No bug. The style gate `--all` reports 583 files, no problems. 13 findings:
- Duplication:
  - Python tool helpers: `read_trace`, the wait loops and process stop are repeated across `.github/scripts`, performance-lab and transfer-lab.
  - CI steps copied across workflows: Rust, the Tauri CLI, JDK and Gradle setup. The supply-chain Gradle job skips the SDK action.
  - The license allowlist exists in three formats and the Tauri permission list in three places, with no consistency test.
  - IPC command and event names are kept by hand in Rust and TypeScript, and they already differ: `send_files`, `get_application_information`, `transfer-state-changed`.
  - Platform detection is written twice, and six temporary-directory test helpers clean nothing up.
  - `design_tokens_colors.xml` is generated twice.
- Dead code:
  - the resize-border hit test, which contradicts D-65 point 4;
  - the performance-lab tests run in no workflow, and desktop-extended's push filter has gaps;
  - `get_application_information` is never called.
- Naming:
  - Kotlin and Rust use different names for the same concept (chunk length, session phase, seeded random, storage module);
  - the `e2e` npm script name differs from its `end-to-end/` folder.
- Structure: the license checker lives in lane B but lane E uses it; the file-safety code in `src-tauri` should move later.

Follow-ups: WP-0.8a to 0.8d and FU-66.

## Step 3: reliability exit criterion

Met. TRANSFER_RELIABILITY.md section 9, Phase 0: the lab starts two peers in namespaces and runs the smoke scenario with the S3 prototype in CI (run 50949808830); the trace schema and the scenario format are committed (WP-0.7a2, 34137d3).

## Step 4: dependency refresh

wdt-researcher scan committed as 162018a: 14 updates, npm 12 is a major version, and no pin's exit condition is met. The refresh is WP-0.8e in lane E.
