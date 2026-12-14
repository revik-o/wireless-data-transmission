# WP-0.4b: Desktop skeleton, Angular frontend

- Owner agent: wdt-angular-engineer
- Lane: B desktop (frontend only)
- Path scope: `desktop/frontend/`, except `desktop/frontend/src/app/bridge/generated/` (written only by the Rust export in `wdt-ipc-contract`, never by hand)
- Tags: none (placeholder screen only; the design system is WP-3.1)
- Depends on: WP-0.4a (3f92488)
- Size estimate: M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

`desktop/frontend/` is an Angular 22 application (standalone components, zoneless change detection) with lint, Vitest unit tests and Playwright end-to-end tests configured. Its bridge services are typed by the generated IPC contract. Runtime translations exist for English, Russian and Ukrainian. One placeholder screen proves the wiring. The app runs in a browser without Tauri; the Tauri shell arrives in WP-0.4c.

## Scope

- Angular 22.3.3 with TypeScript 6.0.x (pin, D-44). Use versions from `docs/research/VERSION_BASELINE.md`. Standalone components, zoneless, strict TypeScript, strict templates.
- ESLint (angular-eslint) configured. Configuration files have no comments (CLAUDE.md rule 1), and no rule is disabled to make code pass.
- Vitest for unit tests and Playwright for end-to-end tests against the dev server. Scripts: `npm run lint`, `npm test`, `npm run e2e` (the commands in CLAUDE.md).
- Bridge skeleton under `src/app/bridge/`:
  - An `IpcTransport` port with two methods, `invoke(commandName, argument)` and `listen(eventName)`. `listen` returns an RxJS `Observable` (observer style, CLAUDE.md rule 5).
  - A browser fake implementation used by tests and by the dev server.
  - A Tauri implementation over `@tauri-apps/api` (`invoke`, `listen`, `Channel`). It is compiled and unit-tested against a mocked module, but not run, because Tauri builds in WP-0.4c.
  - One bridge service (for example `TransferBridge`) that uses the generated types from `bridge/generated/ipc-contract.ts`: `SendFilesRequest`, `TransferSummary`, `TransferStateChanged`, `TransferProgressMessage`. It exposes state as Angular signals or RxJS streams, never as callbacks.
  - D-43: hand-written `invoke` and `listen` calls, no generated wrappers.
- Internationalization (D-33, `docs/research/R-6-localization-tooling.md`):
  - `@angular/localize` with translations loaded at runtime before bootstrap, for `en`, `ru` and `uk`, with locale data registered.
  - One placeholder string and one ICU plural message in each language.
  - A unit test that fails when the three translation files do not have the same message identifiers.
  - Changing the language reloads the app, which is acceptable per R-6.
- Theme: dark only (D-34). A few CSS custom properties are enough for now; generated tokens arrive in WP-0.6.
- One placeholder screen that renders the app name "Wireless Data Transmission" (D-27) from translations, and the state of a fake transfer received through the bridge.
- Dependency injection through Angular DI only. Choose the transport with an injection token.

## Out of scope

- `desktop/src-tauri/` (WP-0.4c), any Rust file, and the generated contract file.
- Real screens, the design system and generated tokens (WP-0.6, WP-3.1).
- Comments of any kind in TypeScript, HTML, SCSS, JSON or configuration files.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/ARCHITECTURE.md` sections 3, 5 and 9
- `docs/architecture/DECISIONS.md` D-11, D-27, D-33, D-34, D-43, D-44
- `docs/research/R-6-localization-tooling.md`, `docs/research/binding-generator.md`, `docs/research/VERSION_BASELINE.md`
- `desktop/frontend/src/app/bridge/generated/ipc-contract.ts`
- `docs/knowledge/LESSONS_LEARNED.md`

## Acceptance criteria

1. `cd desktop/frontend && npm ci && npm run lint && npm test && npm run e2e` passes.
2. The Playwright test opens the placeholder screen in English, Russian and Ukrainian and sees the translated app name in each.
3. The bridge service unit tests cover invoke, a listened event updating state, and an error from invoke surfacing as state. A swallowed error is a defect.
4. The translation parity test fails when a message identifier is removed from one language. Show this in the report, then restore the identifier.
5. `python3 tools/style-gate/style_gate.py check --changed --scope=desktop/frontend` passes.

## Required tests

- Vitest: bridge service, IPC transport fake, translation parity.
- Playwright: placeholder screen in three languages.
- Reliability: none.

## Commands to run

- `cd desktop/frontend && npm ci && npm run lint && npm test && npm run e2e`
- `python3 tools/style-gate/style_gate.py check --changed --scope=desktop/frontend`

## Notes from the orchestrator

- Style gate on this host: pip is missing. Run the gate with `PYTHONPATH=/tmp/claude-1001/s/486527174779/scratchpad/pydeps`. If that folder is gone, extract the pinned wheels from `tools/style-gate/requirements.txt` into the scratchpad (LESSONS_LEARNED.md).
- Playwright browsers download into the user cache. If a browser needs system libraries that are missing and would need sudo, report it with the exact missing libraries. Do not skip the e2e test.
- `package-lock.json` is committed. `node_modules/`, `dist/`, `.angular/` and test output are already in `.gitignore`.
- The Android engineer works in `android/` and the architect in `docs/` in parallel. Register your new files with `git add --intent-to-add -- <path>` per path inside `desktop/frontend/` only.
- Report NEW DEPENDENCIES with exact versions for VERSION_BASELINE.md.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA: f17d721
- CI run: none (no workflows before WP-0.5)
- Review rounds: 3
- Follow-ups created: the port has a third method `stream()` for Tauri Channels (deviation from the brief, accepted by review); WP-0.4c takes the language from Rust and confirms the IPC names; WP-3.2 defines the end of `watch_transfer_progress` and Rust-side cancellation; WP-0.5 decides the `caniuse-lite` license and npm install scripts
