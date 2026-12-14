# Reviews: WP-0.4b Desktop skeleton, Angular frontend

## Engineer report summary (wdt-angular-engineer, 2026-12-14)

- Angular 22.3.3, TypeScript 6.0.3, standalone, zoneless, strict templates, `exactOptionalPropertyTypes`, no `any`. ESLint plus Prettier, Vitest through `ng test`, Playwright.
- Bridge: `IpcTransport` port with token, browser fake, Tauri implementation over `@tauri-apps/api` 2.13.0. `TransferBridge` exposes signals and uses the four generated contract types. An invoke error becomes a `failed` state; a failed event stream becomes `transferStatesFailure`.
- Third port method `stream(commandName, argument)` added for Tauri `Channel` progress (the brief listed two methods). Provisional IPC names: `send_files` taking `{ request }`, `watch_transfer_progress` taking `{ transferIdentifier, messageChannel }`, event `transfer-state-changed`; WP-0.4c or WP-3.2 confirms them.
- Translations: `en`, `ru`, `uk` loaded at runtime before bootstrap (`start-application.ts`, guarded by `start-application.spec.ts`). Parity test shown failing and then passing. Language order: `?language=`, `localStorage` `wdt.language`, `navigator.languages`, `en`.
- D-49: tests show `displayTitle` omitted, never `null`.
- Prettier needs `htmlWhitespaceSensitivity: strict` so it leaves i18n messages alone. The template i18n lint rule ignores `data-testid` and `aria-labelledby`; `src/index.html` is excluded from ESLint. The engineer reports no rule switched off.
- Results: `npm ci`, `npm run lint`, `npm test` (18 files, 87 tests), `npm run e2e` (5 tests), production build, style gate (71 files) all pass. `pree2e` downloads Chromium (about 131 MB).
- New dependencies: listed in the engineer report and to be added to VERSION_BASELINE.md (licenses not checked in the registry).

## wdt-code-reviewer, round 1

Pending.
