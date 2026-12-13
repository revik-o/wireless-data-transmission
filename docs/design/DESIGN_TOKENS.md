# Design tokens and icons

Source: the owner's Figma export of 2026-12-13 in `design/figma-export/`:

| File | Content |
|---|---|
| `design-tokens.tokens.json` | Raw export (Figma Design Tokens plugin): primitives, the dark theme, dimensions, text styles, shadows |
| `Foundations.svg`, `Foundations.png` | Foundations page: palette, theme table with dark and light columns, typography, spacing, radius, surfaces, motion |
| `Icons.svg`, `Icons.png` | Icon sheet: 75 icons in 8 groups |

The raw files are kept unchanged as evidence. Code never reads them. The single source for code is `design/tokens.json` (D-13), and icons come from `design/icons/`.

## 1. How `design/tokens.json` was made

- Format: W3C Design Tokens (`$type`, `$value`, `$description`), readable by Style Dictionary 4.
- Names use full words, because generated identifiers must follow the naming rule. Each theme token keeps its Figma name in `$extensions.com.revik_o.wdt.figmaName`.
- Dark theme: from the Figma variables, unchanged.
- Light theme: the Figma plan allows only one variable mode, so the export has no light values. They were transcribed from the "Light" column of the Foundations page. When the plan allows two modes, export again and compare.
- Motion, screen padding and icon metrics are not Figma variables; they come from the Foundations page.
- The easing curve is named "decelerate" without values. `motion.easing.decelerate` uses the Material decelerate curve `[0, 0, 0.2, 1]` until the designer confirms.
- Sizes are in `px` in the file. They mean dp on Android (sp for text) and CSS px on desktop.

| Figma | `design/tokens.json` |
|---|---|
| `bg/*` | `theme.<mode>.background.*` |
| `border/*`, `text/*`, `accent/*` | `theme.<mode>.border.*`, `.text.*`, `.accent.*` (`on-primary` becomes `onPrimary`) |
| `status/info`, `status/info-soft` | `theme.<mode>.status.information`, `.informationSoft` (likewise `warningSoft`, `dangerSoft`) |
| `data/doc`, `data/*-soft` | `theme.<mode>.data.document`, `.folderSoft`, `.imageSoft` and so on |
| `space/<n>` | `dimension.space.<n>` |
| `radius/xs, sm, md, lg, xl, 2xl, full` | `dimension.radius.extraSmall, small, medium, large, extraLarge, doubleExtraLarge, full` |
| `WDT/Title/L` and the other text styles | `typography.title.large` and so on; `WDT/Display`, `WDT/Headline`, `WDT/Overline` keep their names |
| `Shadow/Popover`, `Shadow/Window` | `shadow.popover`, `shadow.window` (desktop only) |

## 2. Platform notes from the Foundations page

- Fonts: Inter for UI, JetBrains Mono for codes, fingerprints and paths. Both ship inside the apps. On Android 4.4, bundle static Inter files through AppCompat font resources, or fall back to Roboto (the font stack in `font.family.sans` allows that).
- Android has no shadows: depth is a tonal step plus a 1 dp border, which also works on 4.4. Shadows are for desktop popovers and windows only.
- 4 dp grid. Screen padding 16 dp on phones, 24 to 32 on tablet and desktop.
- Motion: 120 ms for state changes, 200 ms decelerate for sheets, dialogs and page transitions (fade plus 24 dp slide). Progress updates at most 4 per second, animated linearly. New devices fade in; offline devices dim to 55%. No looping animations; respect reduced motion and battery saver.

## 3. Contrast check (WCAG 2.x, normal text needs 4.5:1)

| Pair | Dark | Light |
|---|---|---|
| `text.primary` on canvas, surface, raised | 15.6 to 17.8 | 17.8 to 19.4 |
| `text.secondary` on canvas, surface, raised | 5.2 to 6.0 | 4.8 to 5.3 |
| `text.tertiary` on canvas, surface, raised | **3.2 to 3.7** | **3.0 to 3.2** |
| `status.information` on canvas, surface | 8.6 to 9.1 | **4.4** to 4.8 |
| `status.warning` on canvas, surface | 11.9 to 12.6 | **3.4 to 3.7** |
| `status.danger` on canvas, surface | 7.3 to 7.7 | 4.7 to 5.1 |
| `status.danger` on `dangerSoft` | 6.5 | **4.3** |
| `status.warning` on `warningSoft` | 9.5 | **3.3** |
| `status.information` on `informationSoft` | 7.6 | **4.1** |
| `accent.onPrimary` on `accent.primary` | 13.8 | 19.4 |

Bold values are below 4.5:1. They still pass 3:1 for icons and large text. Decision Q-20 asks the owner how to handle them. Until then, agents use the tokens exactly as designed, and the design reviewer reports these pairs as non-blocking.

## 4. Icons

Original set: 24 px grid, 1.75 px stroke, round caps and joins, one path per icon. `design/icons/<name>.svg` uses `stroke="currentColor"`, so the color comes from the theme. The generator (WP-0.6) turns them into Android vector drawables (AppCompat vector support on API 19 and 20) and an Angular icon set.

File names use full words; the Figma name differs only where shown.

| Group | Icons (Figma name in brackets where it differs) |
|---|---|
| Transfer | send, receive, transfer, upload, download, inbox, nearby, bolt, share |
| Devices | phone, tablet, laptop, desktop, terminal |
| Files | folder, file, document (doc), image, video, music, archive, package, drive, sd-card (sd) |
| Clipboard | clipboard, link, external-link (external), copy, text, code, sync |
| Actions | check, check-circle, close (x), plus, minus, square, pause, play, retry, search, filter, trash, more-vertical (more), more-horizontal (more-h), grid, list |
| Navigation | chevron-right, chevron-left, chevron-down, arrow-left, arrow-right, home, history, settings, menu |
| System and security | wifi, shield, lock, key, qr-code (qr), scan, bell, pin, eye, globe, cloud, user, information (info), alert, moon, sun |
| Android 4.4 navigation bar | navigation-back, navigation-home, navigation-recents. Only for mockups and screenshots; the system draws the real bar |

The icons were cut from `Icons.svg` by their grid cells and checked visually against the sheet. To add an icon, export it from Figma as SVG, normalize it to the same attributes, and add a row here.
