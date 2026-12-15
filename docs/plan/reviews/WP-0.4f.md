# WP-0.4f reviews

## Engineer report, round 0 (summary, 2026-12-15)

**Change.** About 84 paths under `desktop/frontend/`: startup reporter, handover, splash, failure view, watchers, title bar, routing, icon and logo components, readiness and window-control bridges. The `localStorage` language stand-in was removed, so the language now comes from the start URL for the session only. The orchestrator applied `"freezePrototype": true` in `tauri.conf.json` (D-62). New dependency: `@angular/router` ^22.3.3.

**Checks.** Lint, 150 Vitest and 23 Playwright tests pass; the style gate is clean. The Tauri CLI 2.13.1 is installed in `~/.cargo/bin`.

**Measurements** (real app, X11 in Xephyr, debug build):
- 10 recorded starts with no light frame; canvas luminance 13, maximum 17.1 with the logo.
- 20 warm starts, medians: DS1 118 ms, DS2 215 ms, DS3 246 ms, DS4 434 ms. 90th percentiles are 124, 224, 258 and 447 ms; all are under the warm budgets.
- 0 CSP violations in 34 runs with `freezePrototype`.
- Drag and buttons work before ready, also on the static strip after first paint. "Starting…" showed at 4.5 s; the failure view works.

**Open items.**
- The logo is a stand-in (gap G11).
- The title bar is 42 px with no token.
- A save-language command is needed in WP-3.x.
- Wayland and Windows were not tested.

## wdt-design-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. The failure view overflows in the real app and shows a scrollbar. Cause: `startup-failure-view.scss` `min-height: calc(100vh - var(--title-bar-height))` plus `padding: 2rem`, without `box-sizing: border-box`. It must fit the window.
2. The "Close" button uses blue #6ea8ff on #0b1220 with a 6 px radius, none of which are tokens. Use `accent.primary` #d9d9e0, `accent.onPrimary` #0d0d0f, `radius.full`, and `label.large` or `label.medium`, like "Send files" in 01-nearby.png.
3. In `styles.scss`, `--color-text-primary` #eceef3 should be `text.primary` #f5f5f7 and `--color-text-secondary` #a9afbd should be `text.secondary` #8e8e9a. Text changes color at handover because `index.html` uses the token values.
4. The failure heading is 1.5rem, which matches no token. Use `title.large` (20/28, 600) or `headline` (28/36, 600).
5. `font-family: system-ui, sans-serif` in `styles.scss` and `index.html` should be the token stack "Inter, Roboto, sans-serif". Bundling Inter can wait.

Non-blocking:
- The lockup and controls match 01-nearby.png within 1 px, and 42 px is right.
- The lockup padding is 14 px, which is not on the space scale.
- `--color-focus` #ffd166 is not a token (amber.400 is #ffc75a).
- Leftover colors from WP-0.4c (surface, surface-raised, border, danger, and the blue placeholder button) go to WP-0.6.
- The logo stand-in is acceptable until G11; the real mark is a zigzag stroke, and no file for it exists.
- The version badge goes to WP-3.1.
- Cyrillic fits, and all contrast pairs pass AA.

Design gaps for DESIGN_INVENTORY.md:
- the splash, slow-start and failure frames;
- a focus-ring token and focus-state reference;
- a title bar height token;
- the logo SVG and bundled Inter and JetBrains Mono;
- the restore icon.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. `bridge/backend-readiness-bridge.ts:21-26`: the readiness query runs before the `listen` registration resolves, and both are async Tauri commands. If Rust emits `ready` between the query answer (`starting`) and the registration, the event is lost and the splash stays forever (breaks D-57 point 10). Query only after the registration resolves. Test it with a fake transport that registers late.
2. `main.ts:18-20`: no test covers the bootstrap-failure report. Add an e2e test that aborts `messages.uk.json` and asserts `report_frontend_startup_failure` exactly once and no `applicationBootstrapped`.

Non-blocking:
- `startup-handover.ts:39-50`: `mainInterfaceInteractive` is reported on every outlet activation. Make it one-shot.
- Failure reports never stop on the `failed` path. Send only the first one (D-62 point 2 note).
- Uncaught errors between bootstrap and `ready` trigger the Quit dialog. This goes beyond D-57 point 10.
- `backend-readiness-bridge.ts:28`: `catchError` after `scan` can replace `ready`.
- The window listeners are never removed.
- `setTimeout` sleeps in two specs. The e2e marks test uses `arrayContaining`; use an exact ordered list.
- The 150 ms fade is duplicated in CSS and TS with no guard test.
- The splash body is a drag region, so double click maximizes.
- "WDT" goes through i18n, but D-27 says it is not translated.
- D-57 point 7 (save the language) is not met yet (FU-31).

Checks: the style gate is clean, 150 Vitest tests pass, lint passes, `cargo test -p wdt-desktop` passes 146 (`freezePrototype` is safe). `@angular/router` is covered by the baseline.

## Orchestrator decision, round 1

Uncaught errors are reported only until `applicationBootstrapped`, and only the first one (D-57 point 10 outranks the brief's "before ready"). After bootstrap, the Rust watchdog and the readiness view handle a stuck start.

## wdt-design-reviewer, round 2 (confirmation)

Verdict: APPROVE

All round 1 findings are resolved: no scrollbar; the Close button is the `accent.primary` pill, and "Закрити" fits; the text colors, the `title.large` heading and the font stack match the tokens in `styles.scss` and `index.html`. The focus color is amber.400. The 14 px lockup padding is accepted because it keeps the reference position. Remaining non-token values in `styles.scss` (accent, surface, border, danger, the 6 px radius) are not used by WP-0.4f surfaces and go to WP-0.6. Inter bundling stays a design gap.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

Fixed:
- The readiness query waits for the `registered` signal, which Tauri's `listen()` resolves after Rust registers the listener.
- `catchError` comes before `scan`.
- The late-registration tests pass.
- The bootstrap-failure e2e test passes.
- First error only, until bootstrap; listeners are removed on both paths.
- The handover is one-shot, with a test.

Non-blocking (FU-32):
- `startup-handover.spec.ts:180`: a `waitForTimeout(500)` negative check (Vitest already proves the rule).
- `:160-168`: the chunk matcher depends on dev-build chunk contents.
- `startup-reporter.spec.ts:49`: the test name still says "interactive".

Checks: the style gate is clean (89 files), 162 Vitest tests pass, and the startup-handover e2e passes 10 of 10.

## wdt-security-reviewer, narrow check (freezePrototype, CSP, IPC, capabilities)

Verdict: APPROVE

- **CSP:** the release CSP is unchanged and has no `'unsafe-inline'`. Styles get Tauri's nonce through `ngCspNonce`, and `index.html` has no scripts, inline style attributes or remote URLs.
- **IPC text and limits:** all free text goes to Rust `DiagnosticText`. There is one failure report at most, before bootstrap. Marks and CSP reports are bounded by the 256-entry Rust cap.
- **Capabilities:** `main-window.json` is unchanged. The window controls use only the existing permissions, and `close()` keeps the D-61 geometry saver.

Non-blocking:
- Optionally cut the failure text at about 1 KiB in the frontend.
- Confirm `npm audit`: the orchestrator ran it on 2026-12-15 with 0 vulnerabilities.
- WP-0.5 smoke check: the served release CSP has a `'nonce-'` in `style-src` and no `'unsafe-inline'`.
