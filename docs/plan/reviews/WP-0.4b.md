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

Verdict: REQUEST_CHANGES

Blocking:

1. `src/app/bridge/tauri-ipc-transport.ts:36-39`: `stream()` completes when the `invoke` promise resolves, but Tauri does not order the command reply with Channel messages; a late or held-back message (typically the final progress) reaches a completed subscriber and is dropped silently. The test at `tauri-ipc-transport.spec.ts:107` encodes this. Fix: do not complete on command resolution; keep the stream open until unsubscribe (errors still surface), leave the end condition to WP-3.2; detach `onmessage` on teardown; test that a message delivered after resolution still arrives.
2. `src/app/start-application.spec.ts:71-100`: the Russian plural `test.each` cases depend on translations loaded by earlier tests; run alone, all 5 fail. Load Russian in `beforeAll` or per case.
3. `package.json:14` with `src/locale/translation-parity.spec.ts`: D-48 needs parity against the extracted English identifiers; nothing checks `messages.en.json` against the templates. Add a check in `npm run lint` or `npm test` that extracts into an ignored folder and fails on any difference.

Non-blocking:

- `stream()` as a third port method is sound (keeps Tauri types out of the port); note the deviation from the brief.
- Provisional IPC names conflict with nothing; WP-3.2 contract tests confirm them.
- Lint setup acceptable, no rule switched off. Optional: scope the template block to `src/app/**/*.html` instead of ignoring `src/index.html`.
- No comments anywhere in scope.
- `src/app/placeholder/placeholder-screen.spec.ts:21-27`: waits via an unknown `'noop'` command with a discarded rejection; use `await fixture.whenStable()`.
- `src/app/localization/page-reloader.ts:11-13`: returns silently without a window while `LanguageSwitcher.switchTo` throws; make both throw.
- `src/app/bridge/ipc-error.ts:26`: `JSON.stringify` throws on BigInt or circular causes, leaving the state at `sending`; guard it or fall back to `String(cause)`.
- `src/app/bridge/transfer-bridge.ts:67-71`: the `transferIdentifier` filter repeats what the per-transfer command guarantees (KISS). The state map only grows; WP-3.2 prunes and handles the D-50 lag notice.
- `src/app/document-language-initializer.ts:9-12`: sets `lang` in an environment initializer rather than before `bootstrapApplication`; same effect, accepted.
- `src/app/localization/language-preference-storage.ts:3`: `wdt.language` in localStorage is a browser stand-in; under D-48 Rust supplies the language (WP-0.4c).
- `tsconfig.end-to-end.json`: unused; add a type check to `lint` or delete it.
- `src/styles.scss:16`: `--space-xlarge` should be `--space-extra-large`.
- Licenses: `caniuse-lite` (CC-BY-4.0, build-time data) is not on the D-44 list; `lightningcss` MPL-2.0 is allowed.
- `npm ci` warns about unapproved install scripts under npm 11 (esbuild, `@parcel/watcher`, lmdb, msgpackr-extract).

Checks run by the reviewer: lint, 87 unit tests, 5 e2e tests, style gate (71 files), three `tsc` projects all pass; isolated run of the plural tests fails 5 of 5; `ng extract-i18n` matches `messages.en.json` today.

Orchestrator direction: blocking 1 keeps the stream open until unsubscribe and leaves the end condition to WP-3.2. Engineer fixes all three blocking items and the in-scope non-blocking items (placeholder test wait, page reloader, `ipc-error`, filter, end-to-end tsconfig, `--space-extra-large`, scoped template lint block). Routed by the orchestrator: baseline rows (tslib, eslint, `@eslint/js`, typescript-eslint, angular-eslint, prettier, `@types/node`), `caniuse-lite` license and the install-script allow list to WP-0.5 and the architect, the localStorage stand-in to WP-0.4c.

## wdt-code-reviewer, round 2

Verdict: REQUEST_CHANGES

Round 1 blocking items 2 and 3 fixed; item 1 fixed in code (`tauri-ipc-transport.ts:33-42`).

Blocking:

1. `src/app/bridge/tauri-ipc-transport.spec.ts:106-128`: the test "stream delivers messages sent during the command and after the command resolved" passes against the round 1 code too (reviewer mutation check: all 9 transport tests pass with the round 1 `complete()` restored), because two `await Promise.resolve()` ticks do not let the mocked `invoke` resolve first; counting microtasks also breaks the no-sleeps rule. Fix: restrict the mock handler's channel capture to the stream command and wait with a later command (for example `await tauriIpcTransport.invoke('flush')`) whose reply cannot arrive before the stream command's. Show the test failing against the round 1 implementation (expected `[1, 2]`, received `[1]`).

Non-blocking:

- The "stops delivering after the subscription ends" test would pass without the teardown (RxJS drops `next` after unsubscribe); rename it to what it proves.
- `src/app/localization/page-reloader.ts:13-15`: the new no-window error has no test.
- `npm run lint` prints the full `ng extract-i18n` output (noise).

Checks: lint, 89 unit, 5 e2e, isolated plural run, style gate (72 files) pass; mutation check in the scratchpad as above.

## wdt-code-reviewer, round 3

Verdict: APPROVE

- The stream test waits with a later command; the handler captures the channel only for `watch_transfer_progress`. Reviewer mutation checks: round 1 `complete()` restored gives 2 failures (delivery and detach tests); teardown removed gives 1 failure (detach test); current code passes 9 of 9.
- Extraction check still fails visibly after quieting: exit 1 with the message for a stale `messages.en.json`, exit 1 with `NG5002` on stderr for a broken template.
- Checks: `npm ci`, lint, 90 unit tests, 5 e2e tests, isolated plural run, style gate (72 files) all pass.
- Non-blocking: the detach test asserts that `onmessage` was replaced, an implementation detail accepted because releasing the handler has no other observable effect.

Routed by the orchestrator: baseline rows added to VERSION_BASELINE.md in the WP commit; `caniuse-lite` license and npm install-script approvals to the WP-0.5 brief; the localStorage language stand-in and the provisional IPC names to the WP-0.4c brief; the end condition of `watch_transfer_progress` and Rust-side cancellation to WP-3.2; the third port method `stream()` recorded in the brief outcome.

Security and design reviews: not required (no tags; placeholder screen only).
