# Reviews: WP-0.6a, Design tokens: colors, dimensions, typography, fonts

## wdt-code-reviewer (sonnet), round 1, 2026-12-21

VERDICT: REQUEST_CHANGES.
Blocking (fixed in round 2, confirmed by the orchestrator with grep):
- `tools/design-tokens/src/formats/android-resources.mjs:7`: `tools:keep="@color/*,@dimen/*,@integer/*,@style/*"` kept every resource module-wide, hiding real unused resources. Now each generated file keeps only its own prefixes, derived from the generated names, with a test.
Non-blocking (all fixed in round 2): staleness check now `git status --porcelain` over the whole tree, plus a test of the workflow path filters against `listOutputPaths()`; dead code in `compose-token-object.mjs`; duplicated color code and prefix constants; Compose typography and color scheme roles left on Material defaults (now mapped); legacy line height dropped (now `app:lineHeight` in layouts); `--color-text-strong` value-only match (now a named exception); caret range on style-dictionary (now exact 5.8.1).
Orchestrator findings in the same round (fixed): `font-display: block` could hide the splash title (now `swap`, D-57 point 6); fonts duplicated in two Android modules (now one `:design-fonts` module); the API 19 font test had not run (now run on a fresh API 19 AVD: 5 of 5 pass).
Engineer finding: `android:fontFamily` with a `@font` ttf made API 19 slower; only AppCompat `fontFamily` is used. `LegacyLauncherSmokeTest` (pre-existing) is flaky on a headless API 19 emulator: `ActivityScenario.close` takes about 46 s against a 45 s limit, also on the build before this WP (FU-60).

## wdt-design-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. Blocking: none. Own Playwright captures at 1280x800 in the scratchpad (splash, placeholder in en, ru, uk).
Verified: accent #d9d9e0 matches `accent.primary` and the reference buttons (the old blue was wrong); radii and surface and border colors equal tokens; Inter renders Latin and Cyrillic (ru, uk) unsubset; splash title matches `title.large`, falls back to Roboto until Inter loads; exceptions justified and enforced by `token-literals.spec.ts`; Android color scheme, 15 typography slots, sp and dp units, dark only.
Non-blocking (FU-61): placeholder h1 and h2 inherit the fixed 24 px body line height (would overlap when wrapping); placeholder, title bar and failure view font sizes are hand-written rem values; `--color-text-strong` could alias `--color-accent-text`; `app:lineHeight` repeats per layout and API 19 and 20 get no letter spacing (DESIGN_INVENTORY note); reference buttons look about 12 px round (check in WP-2.1).
Design gaps: no reference for the splash, placeholder, startup failure view, language picker, Android placeholder home screen.
