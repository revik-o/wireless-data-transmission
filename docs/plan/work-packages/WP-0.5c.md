# WP-0.5c: CI extended checks, desktop: bundles, package dependency check, CSP smoke

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope:
  - `.github/workflows/` (new `desktop-extended.yml`, or extended jobs in the existing desktop workflows);
  - `tools/package-check/` (new, if the package check is a script, with its tests);
  - `desktop/deny.toml` (FU-56 only);
  - `desktop/src-tauri/tauri.conf.json` bundle section, only if a bundle target needs a setting.
- Tags: security (release artifacts, CSP)
- Depends on: WP-0.5a, WP-0.5b, WP-0.4h, committed
- Size estimate: M (cap 800 changed lines; stop and report before passing it)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews. WP-0.5 is split into 0.5a (push checks, done), 0.5b (supply chain, done), 0.5c (this one, desktop extended) and 0.5d (Android emulators, interop and reliability placeholders).

## Goal

The extended checks run on `workflow_dispatch`, nightly, and on pull requests into `main`. After this WP:
- every desktop release artifact is built in CI: NSIS and MSI on Windows, deb and rpm on Linux;
- the built packages are checked against the D-44 package rule;
- the served release build is checked for its content security policy.

None of these artifacts are published. They are uploaded as workflow artifacts with a short retention.

## Scope

1. Bundles:
   - Windows: `cargo tauri build` with NSIS and MSI targets (D-48: one NSIS installer in English, Russian and Ukrainian, and an English-only MSI).
   - Linux: deb and rpm (D-63, D-72). No AppImage, no Arch package.
   - Unsigned. Signing is WP-8.4.
   - Upload the artifacts with `retention-days` of 7 at most.
2. Package dependency check, D-44 Linux tray point 5 after D-72:
   - Fail when deb `Depends` or `Recommends`, or rpm `Requires`, names an AppIndicator or dbusmenu package.
   - Read the fields with `dpkg-deb -f` and `rpm -qp --requires`.
   - Write it as a small script with tests if it has logic; otherwise inline shell in the job. Pick the simpler option.
3. CSP smoke (WP-0.4f addition). Start the release build, read the served `index.html` policy, and fail unless:
   - `style-src` has a `'nonce-'`;
   - `style-src` has no `'unsafe-inline'`;
   - the startup trace has no `contentSecurityPolicyViolation` entry.
   The WP-0.5a-fix run started the real app on `windows-latest`; reuse that approach, and on Linux use a virtual display (Xvfb). Use `WDT_STARTUP_TRACE` as in `tools/performance-lab`.
4. FU-56: remove the `zbus = "=5"` skip from `desktop/deny.toml`. `cargo deny --locked check` must stay green without the `unnecessary-skip` warning. Propose the SUPPLY_CHAIN.md row change in the report; do not edit docs.
5. Optional, only if it stays inside the size cap: FU-49, a `windows-latest` job for `spikes/S5/desktop/windows` covering:
   - `cargo test`, including the surrogate test;
   - `makensis` on `artifacts/shell_entries.nsh`;
   - `reg import` of the `.reg` file into HKCU, followed by `reg query` and `reg delete`.
   Report it as skipped if it does not fit.

## Out of scope

- Android emulators, interop and reliability placeholders (WP-0.5d), signing, publishing, release workflow (WP-8.4), changing product code, any docs edit.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/DECISIONS.md`:
  - D-44 (Linux tray points 1 to 5, and the deb, rpm and Arch package paragraph);
  - D-48 (installers), D-57 point 6 (CSP), D-63, D-72;
  - D-70, and `docs/architecture/SUPPLY_CHAIN.md`.
- `docs/plan/work-packages/WP-0.5a.md` "Scope" points 4 and 5 (action pinning, least privilege)
- The existing workflows and `tools/performance-lab/` (trace reading)

## Acceptance criteria

1. `gh workflow run` on `v2.0.0-AI-agents` can start the extended workflow. Locally, actionlint reports 0 findings and the YAML loads.
2. The Linux deb and rpm build locally. `cargo tauri build --bundles deb,rpm` works on this host if the packaging tools exist; say which tools are missing. The package check passes on them and fails on a scratch package that declares `libayatana-appindicator3-1`.
3. The CSP smoke passes locally against a release build on a spare X display or Xvfb, never the owner's display. It fails against a scratch policy containing `'unsafe-inline'`.
4. `cargo deny --locked check` passes with no skip warning.
5. Existing push checks are unchanged in behavior. The style gate is clean on changed files.

## Required tests

- Negative proofs for the package check and the CSP smoke, as in the criteria (scratch copies, never committed).
- Unit tests for any script with logic.
- Reliability: none.

## Commands to run

- `cd desktop && cargo deny --locked check`
- `cd desktop && cargo tauri build --bundles deb,rpm` (if the tools exist) and the package check on the results
- the CSP smoke script against `cargo tauri build --no-bundle` output on a spare display
- actionlint (the scratchpad binary used in WP-0.5b) and `python3 tools/style-gate/style_gate.py check --changed --scope=<changed paths>`

## Notes from the orchestrator

- Never use the owner's display (`:0`, `wayland-0`) or session. Use Xvfb or a spare Xephyr display. Stop only processes you started, by process id.
- Every action is pinned by full commit SHA with its version tag as the only YAML comment. Workflows have `permissions: contents: read` and no secrets.
- Report under 40 lines (OR-5):
  - CHANGED PATHS (mark new files with `git add -N`);
  - commands with results;
  - NEW DEPENDENCIES (tools, actions);
  - the job list with its triggers;
  - first CI run expectations;
  - SHARED FILE CHANGES PROPOSED.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
