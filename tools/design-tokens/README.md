# Design token generator

Reads `design/tokens.json` (W3C Design Tokens, D-13) with Style Dictionary and writes the dark theme (D-34) for the three UIs. It also reads the icon set `design/icons/*.svg` and writes the icons for Android and Angular. The generated files are committed and carry no comment or header. CI fails when they are stale.

## Commands

| Purpose | Command |
|---|---|
| Install | `npm ci --ignore-scripts` |
| Regenerate every output, tokens and icons | `npm run generate` |
| Tests, including "committed outputs equal a fresh generation" | `npm test` |
| License and lock source check, reusing the scripts of `desktop/frontend/scripts/` | `npm run check:licenses` |

## Outputs

| Path | Content |
|---|---|
| `desktop/frontend/src/design-tokens.scss` | CSS custom properties on `:root` |
| `desktop/frontend/src/design-fonts.scss` | `@font-face` rules for the files in `desktop/frontend/src/fonts/` |
| `android/ui-modern/src/main/kotlin/com/revik/wdt/uimodern/designsystem/WdtDesignTokens.kt` | Compose token object |
| `android/design-resources/src/main/res/values/design_tokens_colors.xml` | Colors, generated once for both UI modules, with `tools:keep="@color/color_*"`. Kotlin code reads them as `com.revik.wdt.designresources.R.color` |
| `android/ui-legacy/src/main/res/values/design_tokens_*.xml` | Dimensions and text appearances |
| `android/ui-legacy/src/main/res/values-v21/design_tokens_text_appearances.xml` | The same text appearances with `android:letterSpacing`, which exists from API 21 |
| `android/design-resources/src/main/res/drawable/icon_<name>.xml` | One vector drawable per icon, 24 dp, solid stroke |
| `android/design-resources/src/main/res/values/design_resources_icons.xml` | `tools:keep="@drawable/icon_*"` |
| `android/ui-modern/src/main/kotlin/com/revik/wdt/uimodern/designsystem/WdtIcons.kt` | Typed accessor: `WdtIcons.send` is `R.drawable.icon_send` |
| `desktop/frontend/src/app/design-system/icon-paths.ts` | `iconPaths` (kebab-case file name to path data) and `IconName`, drawn by `wdt-icon` |

## Rules the generator follows

- Primitives and the light theme are not written. Shadows go to SCSS only, because Android has no shadows (`docs/design/DESIGN_TOKENS.md`).
- Names are full words. The path `typography.title.large` becomes `--typography-title-large-*` in SCSS, `TextStyles.titleLarge` in Kotlin and `TextAppearance.Wdt.TitleLarge` in XML. Kotlin constants (durations and plain numbers) are `UPPER_SNAKE_CASE`.
- Alpha: the source and SCSS use `#rrggbbaa`, Android XML uses `#aarrggbb`, Kotlin uses `Color(0xAARRGGBB)`.
- `src/font-files.json` maps a family and a weight to the bundled file: `.woff2` for the desktop, `.ttf` in `res/font` of the shared Android module `design-resources`, which `ui-modern` and `ui-legacy` both depend on. A text style whose weight has no file fails the generation.
- Text appearances name only the AppCompat `fontFamily` attribute. `android:fontFamily` with a `@font` file reference makes the activity destroy take 45 seconds on API 19 (measured on a fresh API 19 emulator, WP-0.6a round 2), and every view of the legacy UI is inflated by AppCompat, which reads `fontFamily` on all API levels.
- Line height: text appearances cannot carry it below API 28, so the legacy UI applies the generated `typography_*_line_height` dimensions with `app:lineHeight` on its text views (AppCompat 1.2 and later, all API levels).
- `@font-face` uses `font-display: swap`: the splash and the first frames use the fallback stack of `font.family.sans` and never wait for a font file (D-57 point 6).
- Every generated Android XML file keeps only its own resource groups (`tools:keep` with the exact prefixes), so lint still reports unused hand-written resources.
- Font license texts are in `font-licenses/`.

## Icons

- Source: `design/icons/<name>.svg`, owned by the owner and never edited by the generator or its tests. Every file must be exactly one `svg` element holding one `path` element, with `viewBox="0 0 24 24"`, `width` and `height` 24, `fill="none"`, `stroke="currentColor"`, `stroke-width="1.75"`, round caps and round joins, no other attribute and no comment. A file that breaks a rule stops the generation with a message that starts with its file name. The file name is lowercase words joined by hyphens.
- Names: the Angular name is the file name (`arrow-left`). Android uses `icon_<name>` with underscores (`icon_arrow_left`, `ic_` is an abbreviation and not used). Kotlin uses camel case (`WdtIcons.arrowLeft`), with backticks for a Kotlin keyword (`` WdtIcons.`package` ``).
- Android tint rule: the drawables carry the solid stroke color `#FFFFFFFF` and nothing else. The use site tints them: `app:tint` or `ImageViewCompat.setImageTintList` in the legacy views, `tint` of `Icon` in Compose. Theme attributes in vector colors (`?attr/...`) are not reliable below API 21 with AppCompat, so none is used.
- Legacy views use `app:srcCompat` and AppCompat inflates the vectors on every API level. This needs `vectorDrawables.useSupportLibrary = true` in `android/design-resources/build.gradle.kts`: without it the Android Gradle Plugin turns every drawable into six PNG densities for API 20 and lower. The instrumented test `LegacyDesignIconsTest` fails when a drawable is a bitmap.
- Modern accessor: a generated Kotlin object in `ui-modern`, because it needs no Compose dependency, gives compile-time names, and stays one line per icon. Members are `@DrawableRes` integers, used as `painterResource(WdtIcons.send)`.
- `icon-paths.ts` is listed in `desktop/frontend/.prettierignore` and uses a plain format: every key quoted, one entry per line.
- Stale drawables: the generator deletes `icon_*.xml` files in the drawable folder that no longer have an SVG.
- Window controls of the title bar use the generated `minus` (minimize), `square` (maximize) and `close` icons, whose paths are the ones the hand-written file had before.
