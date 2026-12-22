# Reviews: WP-0.6b, Design tokens: icons for Android and Angular

## wdt-code-reviewer (sonnet), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.
Blocking (fixed in round 2, confirmed by the orchestrator: generator tests 68 of 68, grep):
- `tools/design-tokens/src/icons/parse-icon-svg.mjs`: the validator read only double-quoted attributes, so it accepted single-quoted or unquoted attributes (`onload='x'`, `fill=red`), duplicate attributes, text between elements and an empty `d` (which produced an invalid `android:pathData=""`). It now consumes attributes strictly and rejects each case, with one test per case.
Non-blocking (all fixed in round 2): `icon.scss` stroke from `--icon-stroke-width` (the e2e test proves the computed width); the Prettier-mimicking formatter was replaced by a plain format, with `icon-paths.ts` in `desktop/frontend/.prettierignore`; a direct test for `removeStaleDrawables`; one geometry module shared by the parser and the drawable format; the drawable structure test loops over all 75 icons; README updated.
Confirmed by the reviewer: `useSupportLibrary` in the `:design-resources` library is effective (the legacy APK has XML drawables and no PNG); no stale `:design-fonts` references; vector XML uses only attributes that API 19 AppCompat supports.
Accepted by the orchestrator: the API 37 inflation run used the legacy test variant (the drawables live in the shared module); Android names expand `sync` to `synchronize` (style gate).

## wdt-design-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. Blocking: none.
Evidence: the engineer's icon sheet (75 icons at 40 and 24 px) compared with `design/figma-export/Icons.png`; own captures of the title bar and the placeholder (en, ru) in the scratchpad.
Verified: all 75 glyphs match the sheet; path data in `icon-paths.ts` and the drawables is identical to `design/icons/*.svg`; names match DESIGN_TOKENS.md section 4; the title bar is unchanged (16 px glyphs, 46x42 buttons); placeholder h1 28/36 and h2 20/28 without overlap in en and ru; no new hard-coded size, color or stroke.
Non-blocking: DESIGN_TOKENS.md section 4 should note Android name expansions (`sync` is `synchronize` on Android) (FU-57); the minimize line sits about 1 px low (Figma geometry, unchanged).
Design gaps: no reference for the title bar alone, window-control hover and pressed states, Linux window chrome (G9), Android launch and startup failure views.
