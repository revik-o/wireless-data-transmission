# WP-0.6c: Android launcher icons from the owner's logo (OR-6)

- Owner agent: wdt-android-engineer
- Lane: A android
- Path scope: `android/app/src/main/res/` (mipmaps, drawables, values), `android/app/src/main/AndroidManifest.xml`, `android/app/src/test/`, `android/app/src/androidTestLegacy/`, `android/app/src/androidTestModern/`
- Tags: ui
- Depends on: WP-0.4h (desktop icons from the owner's logo), WP-0.6b, committed
- Size estimate: S (hand-written XML and tests; the raster mipmaps are binary)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Goal

Both Android flavors show the owner's logo as the launcher icon instead of `@android:drawable/sym_def_app_icon`. The icon is:
- an adaptive icon on API 26 and later, with a monochrome layer for themed icons on API 33 and later;
- legacy raster mipmaps for API 19 to 25, square and round.

The desktop already uses this logo (WP-0.4h). Android must match it.

## Scope

- Logo source:
  - `desktop/frontend/src/assets/wdt-application-icon.svg`, the 108 viewport with an `id="foreground"` group. Read it only.
  - The owner's original vectors: `git show origin/v.2.0.0:Android/app/src/main/res/drawable/ic_launcher_foreground.xml` and `.../mipmap-anydpi-v26/ic_launcher.xml`, and the raster `.../mipmap-hdpi/ic_launcher.webp` as the visual reference.
  - Read the old branch only with `git show`. Never check it out.
- Resource names use full words, so no `ic_` prefix. Use `launcher_icon`, `launcher_icon_round`, `launcher_icon_foreground`, `launcher_icon_background` and `launcher_icon_monochrome`.
- Adaptive icon (`mipmap-anydpi-v26/launcher_icon.xml` and `launcher_icon_round.xml`):
  - foreground: a vector drawable of the logo glyph inside the 66 dp safe zone;
  - background: a color resource with the logo plate color `#191919`, from the WP-0.6a named exception, not a new literal elsewhere;
  - monochrome: the glyph.
- Legacy mipmaps: PNG or WebP at mdpi 48, hdpi 72, xhdpi 96, xxhdpi 144 and xxxhdpi 192 px, square and round.
  - Rasterize once from the SVG with the locally installed ImageMagick (`magick`). Record the exact commands in a new section "Launcher icons" of `android/app/README.md`, or the nearest existing Android README in scope; if no README exists in scope, report the commands for the orchestrator to place in docs.
  - WebP is allowed on API 19 only for lossy or opaque images. Use PNG if the icon has transparency (round variant).
- Manifest: `android:icon="@mipmap/launcher_icon"` and `android:roundIcon="@mipmap/launcher_icon_round"`, for both flavors.

## Out of scope

- Desktop icons (done), `design/` (owner-owned; report what should be added there), the splash screen, notification small icons (later WPs).

## Inputs to read

- `docs/style/CODING_STYLE.md`, `docs/architecture/DECISIONS.md` D-27, D-34, D-57
- `docs/plan/reviews/WP-0.4h.md` (how the desktop icon was framed)

## Acceptance criteria

1. Both flavors build. The merged manifest of each flavor references the two mipmaps. A unit test or a Gradle-level check proves it (for example Robolectric, or the merged manifest).
2. An instrumented test on API 19 (legacy) loads `R.mipmap.launcher_icon` as a bitmap of the expected density size. On API 37 (modern) it loads as an `AdaptiveIconDrawable` with a foreground, a background and a monochrome layer. Run these on your own fresh AVDs (separate AVD folder, your own adb and emulator ports, removed afterwards). Never use the owner's AVDs.
3. A screenshot of the launcher icon rendered at 192 px from each flavor, adaptive masked circle and square plus legacy, saved to the scratchpad for the design reviewer next to the owner's `ic_launcher.webp`. Not committed.
4. The Android gate commands and the style gate pass. Lint reports no `IconMissingDensityFolder`, `IconDensities` or `IconLauncherShape` errors.

## Commands to run

- `cd android && ./gradlew assembleLegacyDebug assembleModernDebug test lint detektMain detektTest ktlintCheck animalsnifferMain`
- Instrumented tests as in CLAUDE.md, on your own AVDs
- `python3 tools/style-gate/style_gate.py check --changed --scope=android`

## Notes from the orchestrator

- `LegacyLauncherSmokeTest` is a known flaky test on headless API 19 (FU-60). Report it if it fails, but do not change it here.
- List every new file in CHANGED PATHS, binaries included. Report under 30 lines, with the scratchpad screenshot paths and SHARED FILE CHANGES PROPOSED (DESIGN_INVENTORY.md, FIGMA_HANDOFF.md, `design/`).
