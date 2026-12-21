# WP-0.6a: Design token pipeline: colors, dimensions, typography and fonts for all three UIs

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope:
  - `tools/design-tokens/` (new: the Style Dictionary configuration, custom formats, `package.json` and `package-lock.json`, tests);
  - generated outputs:
    - in `android/` (the Compose token object in the module the architecture names for the design system, and XML resources for `ui-legacy`);
    - in `desktop/frontend/src/` (a generated SCSS file);
  - `desktop/frontend/src/styles.scss` (replace the hand-copied token values with the generated file);
  - font files: `android/` AppCompat font resources and `desktop/frontend/src/` fonts;
  - a new staleness check workflow, or a job in an existing workflow;
  - `.github/workflows/supply-chain.yml` path filters and the npm license check, extended to `tools/design-tokens/`.
- Tags: ui
- Depends on: WP-0.3, WP-0.4, WP-0.5b, WP-0.4h, committed
- Size estimate: L (production rule: 1,500 changed lines; generated files and font binaries count separately in the report). Icons are WP-0.6b.

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Goal

`design/tokens.json` is the single source of truth (D-13). After this WP:
- Style Dictionary generates the dark theme only (D-34) as a Compose token object, Android XML resources (colors, dimensions, text appearances) and SCSS custom properties.
- The generated files are committed, contain no comments, and CI fails when they are stale.
- Inter and JetBrains Mono are bundled for Android and the desktop.
- The existing placeholder screens use the generated tokens instead of hand-copied values.

## Scope

1. `tools/design-tokens/`:
   - Style Dictionary at its latest stable version (VERSION_BASELINE.md lists 5.8.0; check for newer), with Node as CI uses it.
   - Custom formats or format options so that no output carries a header or any comment. Check the `fileHeader` behaviour of the version you use (VERSION_BASELINE.md, D-44 note).
   - Full-word names in every output (CLAUDE.md rule 2), mapped from the W3C token paths.
   - One command regenerates everything, for example `npm run generate` in `tools/design-tokens/`.
   - Unit tests for any custom transform or format.
2. Android:
   - A Compose token object for the modern UI, in the module that `docs/architecture/ARCHITECTURE.md` gives the design system. If none is named, report it and use `ui-modern`.
   - XML resources for the legacy UI: colors, dimens and text appearance styles. No `values-night`, because dark only (D-34): the dark values are the default resources.
   - Wire the placeholder screens of both flavors to the generated tokens.
3. Desktop:
   - A generated SCSS custom properties file.
   - `styles.scss` imports it instead of copying values.
   - Keep `--color-logo` (WP-0.4h, the owner's white glyph) as a named exception if no token matches, and report it.
   - Add a frontend test that checks the inline splash colors in `index.html` (canvas, text and the owner's logo plate) against the generated tokens, or against the exceptions list. WP-0.4h added these colors as literals, because the splash draws before any stylesheet; this test stops them drifting (FU-57).
4. Fonts:
   - Inter 4.1 and JetBrains Mono 2.304 (VERSION_BASELINE.md; check for newer). Bundle the complete, unmodified files with no subsetting, which keeps the Cyrillic glyphs (D-33, D-44 OFL rule).
   - Android: AppCompat font resources, so they work on API 19.
   - Desktop: `@font-face` in the generated or the main stylesheet, served locally, never from a CDN.
   - License texts go to the third-party notices location if one exists. Otherwise report where they should go.
   - The splash title then renders in Inter. This was a WP-0.4h design review note.
5. Staleness check:
   - A CI job runs the generator and fails if `git diff --exit-code` shows changes in the generated paths.
   - Trigger it on pushes touching `design/tokens.json`, `tools/design-tokens/**` or the generated paths.
6. Supply chain:
   - Run the npm license and lock-source checks of WP-0.5b for `tools/design-tokens/` too. Reuse the scripts; do not copy them.
   - Use `npm ci --ignore-scripts` (D-70).

## Out of scope

- Icons (WP-0.6b), the light theme (D-34), new components (WP-2.1, WP-3.1), screens, the OR-6 Android launcher icons, and changes to `design/tokens.json` values. If a token looks wrong, report it.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/DECISIONS.md` D-13, D-33, D-34, D-44 (fonts, OFL), D-70 (npm rules)
- `docs/design/DESIGN_TOKENS.md` sections 1 to 3
- `docs/architecture/ARCHITECTURE.md` (Android module of the design system)
- `docs/architecture/SUPPLY_CHAIN.md`
- `docs/research/VERSION_BASELINE.md` rows for style-dictionary, Inter and JetBrains Mono

## Acceptance criteria

1. `npm run generate` in `tools/design-tokens/` reproduces the committed outputs byte for byte, and the outputs contain no comment or header.
2. Android:
   - `./gradlew assembleLegacyDebug assembleModernDebug test lint detektMain detektTest ktlintCheck animalsnifferMain` passes.
   - The placeholder screens use generated tokens.
   - The legacy flavor renders the bundled fonts on API 19: show it with a Roborazzi screenshot or an instrumented check.
3. Desktop: `npm run lint && npm test && npm run e2e` pass, `styles.scss` contains no hand-copied token values, and the splash color test passes.
4. The staleness job fails on a scratch edit of `design/tokens.json` and passes after regeneration (shown locally).
5. The supply-chain checks pass for `tools/design-tokens/`, and the style gate is clean on the changed source files.

## Commands to run

- `cd tools/design-tokens && npm ci --ignore-scripts && npm run generate && npm test`
- the Android and frontend commands from CLAUDE.md for the touched areas
- `python3 tools/style-gate/style_gate.py check --changed --scope=<each changed area>`

## Notes from the orchestrator

- Stop and report before passing 1,500 changed lines of hand-written code. Generated files and fonts do not count, but list their sizes.
- Report under 40 lines (OR-5):
  - CHANGED PATHS (mark new files with `git add -N`; no `??` left);
  - commands with results;
  - NEW DEPENDENCIES (with version, release date, license, source);
  - the new CLAUDE.md command row;
  - the screenshot paths;
  - SHARED FILE CHANGES PROPOSED.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
