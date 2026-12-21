# Design token generator

Reads `design/tokens.json` (W3C Design Tokens, D-13) with Style Dictionary and writes the dark theme (D-34) for the three UIs. The generated files are committed and carry no comment or header. CI fails when they are stale.

## Commands

| Purpose | Command |
|---|---|
| Install | `npm ci --ignore-scripts` |
| Regenerate every output | `npm run generate` |
| Tests, including "committed outputs equal a fresh generation" | `npm test` |
| License and lock source check, reusing the scripts of `desktop/frontend/scripts/` | `npm run check:licenses` |

## Outputs

| Path | Content |
|---|---|
| `desktop/frontend/src/design-tokens.scss` | CSS custom properties on `:root` |
| `desktop/frontend/src/design-fonts.scss` | `@font-face` rules for the files in `desktop/frontend/src/fonts/` |
| `android/ui-modern/src/main/kotlin/com/revik/wdt/modern/designsystem/WdtDesignTokens.kt` | Compose token object |
| `android/ui-modern/src/main/res/values/design_tokens_colors.xml` | Colors for the window theme of the modern flavor |
| `android/ui-legacy/src/main/res/values/design_tokens_*.xml` | Colors, dimensions and text appearances |
| `android/ui-legacy/src/main/res/values-v21/design_tokens_text_appearances.xml` | The same text appearances with `android:letterSpacing`, which exists from API 21 |

## Rules the generator follows

- Primitives and the light theme are not written. Shadows go to SCSS only, because Android has no shadows (`docs/design/DESIGN_TOKENS.md`).
- Names are full words. The path `typography.title.large` becomes `--typography-title-large-*` in SCSS, `TextStyles.titleLarge` in Kotlin and `TextAppearance.Wdt.TitleLarge` in XML. Kotlin constants (durations and plain numbers) are `UPPER_SNAKE_CASE`.
- Alpha: the source and SCSS use `#rrggbbaa`, Android XML uses `#aarrggbb`, Kotlin uses `Color(0xAARRGGBB)`.
- `src/font-files.json` maps a family and a weight to the bundled file: `.woff2` for the desktop, `.ttf` in `res/font` of the shared Android module `design-fonts`, which `ui-modern` and `ui-legacy` both depend on. A text style whose weight has no file fails the generation.
- Text appearances name only the AppCompat `fontFamily` attribute. `android:fontFamily` with a `@font` file reference makes the activity destroy take 45 seconds on API 19 (measured on a fresh API 19 emulator, WP-0.6a round 2), and every view of the legacy UI is inflated by AppCompat, which reads `fontFamily` on all API levels.
- Line height: text appearances cannot carry it below API 28, so the legacy UI applies the generated `typography_*_line_height` dimensions with `app:lineHeight` on its text views (AppCompat 1.2 and later, all API levels).
- `@font-face` uses `font-display: swap`: the splash and the first frames use the fallback stack of `font.family.sans` and never wait for a font file (D-57 point 6).
- Every generated Android XML file keeps only its own resource groups (`tools:keep` with the exact prefixes), so lint still reports unused hand-written resources.
- Font license texts are in `font-licenses/`.
