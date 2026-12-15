# WP-0.4f: Desktop skeleton, in-window splash and frontend startup handover (D-57)

- Owner agent: wdt-angular-engineer
- Lane: B desktop
- Path scope: `desktop/frontend/` (except `src/app/bridge/generated/`)
- Tags: ui
- Depends on: WP-0.4c (committed)
- Size estimate: M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

The user sees the WDT splash in the main window from its first frame, and never a white or light frame. The title bar can be dragged at once, and its buttons work as soon as Angular has drawn it. The splash fades out only when the backend reports `ready` and the first screen has rendered. A slow start shows "Starting…" after 3 seconds, and a failed start shows a failure view.

## Scope

- **Static splash in `src/index.html`:** a sibling of the Angular root, not inside it.
  - The dark canvas background.
  - A title bar strip with `data-tauri-drag-region="deep"`, at the D-31 height, with no buttons.
  - The logo mark and "Wireless Data Transmission" centered (Q-36). Use the logo from `design/icons/` as inline SVG.
  - Only an inline `<style>` and SVG presentation attributes are allowed. No `style=""` attributes, because the strict content security policy blocks them (DESKTOP_STARTUP.md).
- **Root element:** `ngCspNonce="__TAURI_STYLE_NONCE__"` on `<wdt-application-root>`, so Angular's run-time styles pass the policy. Do not use Angular `autoCsp`.
- **Policy violations:** `main.ts` registers a `securitypolicyviolation` listener first, before anything else, and reports every violation to Rust through the WP-0.4c command. A test checks that `index.html` has no `style` attribute.
- **Language from the start URL** (`?language=en|ru|uk`, D-48 amended by D-57) replaces the `wdt.language` localStorage stand-in. The translation loading order before bootstrap stays as in WP-0.4b.
- **Title bar first:** Angular renders the real title bar component before anything else, behind the splash content and above it in the stack, so its buttons work during the splash. Wire minimize, maximize and close through the Tauri window API, and keep the drag region (`data-tauri-drag-region="deep"`). The title bar handles a double click itself (a `mousedown` with `detail` 2, then the event is stopped); in the skeleton it toggles maximize, and WP-3.2 adds GNOME's configured action (D-46). Keep it minimal: no search and no visibility pill (D-57).
- **Readiness handover:**
  - Subscribe to the WP-0.4c readiness state, observer style with signals or RxJS.
  - When it is `ready` and the placeholder screen has rendered, report "rendered" to Rust and remove the splash with a 150 ms fade.
  - Show "Starting…" after 3 seconds if still `starting`.
  - On `failed`, show a failure view with the reason and a close action.
  - Report frontend errors before ready to Rust through the WP-0.4c command.
  - All texts in en, ru and uk (D-33). New strings go through the existing localization setup.
- **Startup marks (D-57 point 11):** report `translationsLoaded`, `applicationBootstrapped`, `titleBarRendered` and `mainInterfaceInteractive` to Rust through the WP-0.4c command, and the first contentful paint as two numbers (`startTime` and `performance.now()`).
- **Lazy routes:** every screen except the placeholder Nearby screen is lazy (D-57). For now that means the route configuration and a test showing that the placeholder is eager.
- **Canvas color test:** the color in `index.html` equals `bg/canvas` in `design/tokens.json`.
- **Tests:**
  - Vitest for the handover states: `starting` then `ready`; the slow path with "Starting…"; `failed`.
  - Playwright e2e with the mocked IPC: the splash is visible at first load, the fade happens after `ready`, and the failure view appears on `failed`.
  - Screenshots of the splash, the slow-start line and the failure view in all three languages, for the design reviewer.

## Out of scope

- Rust code. Report any Rust change you need, and the orchestrator routes it.
- The tray and the full title bar contents. WP-3.1 does those.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/DECISIONS.md` D-31, D-33, D-34, D-46, D-48, D-57, and D-62 with its dated notes (WebView IPC security rules)
- `docs/architecture/PERFORMANCE.md`
- `docs/research/DESKTOP_STARTUP.md`, which is binding
- `docs/design/DESIGN_TOKENS.md`, `design/tokens.json`, `design/icons/`
- `app-refs/`, for the title bar lockup (there is no splash frame; Q-36 sets the default)
- `docs/plan/work-packages/WP-0.4b.md`, `WP-0.4c.md`, and their reviews
- `docs/knowledge/LESSONS_LEARNED.md`

## Acceptance criteria

1. A 60 frames per second screen recording of 10 starts on this host (X11, `ffmpeg x11grab`; run ffmpeg as a separate tool only) shows no white or light frame. Report the method and the darkest and lightest frame luminance per start.
2. With `WDT_STARTUP_TRACE`, 20 warm starts give DS1 to DS4. Report median and 90th percentile against the PERFORMANCE.md budgets.
3. The title bar is draggable on the first visible frame, and its buttons work before `ready`. Prove it with the debug delay hook of WP-0.4c.
4. "Starting…" appears after 3 s with the delay hook, and the failure view appears with the failure hook.
5. The content security policy reports 0 violations on the built app. Show the console or a check.
6. `npm run lint && npm test && npm run e2e` pass. Screenshots exist for the design reviewer.

## Required tests

- Vitest, Playwright e2e, and screenshots.
- Reliability: none.

## Commands to run

- `cd desktop/frontend && npm run lint && npm test && npm run e2e`
- `cd desktop && cargo tauri build --debug`, and the recording and trace runs
- `PYTHONPATH=<your scratchpad>/pydeps python3 tools/style-gate/style_gate.py check --changed --scope=desktop/frontend`

## Notes from the orchestrator

- Added 2026-12-15, after WP-0.4c was committed (69d4957):
  - D-62 gives this WP `freezePrototype: true` in `tauri.conf.json`. Turn it on with the real Angular build and keep it if every test passes; otherwise report which test fails and why. `tauri.conf.json` is outside your path scope: report the exact one-line change, and the orchestrator applies it in this WP's commit.
  - The Tauri CLI is not installed on this host. Install the pinned version with `cargo install tauri-cli --version 2.13.1 --locked` (VERSION_BASELINE.md row "cargo-tauri CLI"); it goes into `~/.cargo/bin` only. If the Windows-only Rust code blocks a Linux build, report it; do not change Rust code.
  - The node is a stand-in (`stand_in_node.rs`); the placeholder screen stands in for Nearby.
  - Token budget rules (`docs/plan/STATUS.md`): iterate with targeted tests, run the full commands once, record only the 10 and 20 runs the criteria name, and keep the report under 80 lines.

- Observer style: signals or RxJS. Full names. No comments. Named parameters in arrow functions are natural in TypeScript; never use one-letter names.
- Report sections: CHANGED PATHS, COMMANDS RUN with results, NUMBERS (DS1 to DS4 and the frame luminance), SCREENSHOTS (paths), NEW DEPENDENCIES, SHARED FILE CHANGES PROPOSED, OPEN QUESTIONS.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
