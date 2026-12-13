# R-6: Localization tooling

Owner: `wdt-researcher`. Task FU-3. Checked 2026-12-13. Feeds D-33, WP-0.3, WP-0.4 and WP-0.6.

## Summary

| Question | Finding | Confidence |
|---|---|---|
| Angular: runtime translation loading with ICU messages, one build for all languages | Works in Angular 22.3.3 with `@angular/localize` (`loadTranslations`), `registerLocaleData` for `ru` and `uk`, and a `LOCALE_ID` provider. Tested: ICU `plural` with Russian `one`, `few`, `many` forms and a `select` message translated at runtime. It is not described in Angular's official i18n guide, which documents only build-time translation per locale. The API reference comment confirms runtime loading and that a language change needs a reload | High for the tested behavior; medium for long-term support, because the official guide does not cover it |
| Rust strings (tray, notifications, shell entries) | `fluent-bundle` 0.16.0 with `unic-langid` 0.9.6 and `fluent-langneg` 0.14.2, all Apache-2.0 OR MIT. Tested: correct Russian and Ukrainian plural categories | High |
| Tauri installers in Russian and Ukrainian | NSIS: both languages are built in (`Russian`, `Ukrainian`), one installer holds all selected languages. WiX (MSI): culture codes `ru-RU` and `uk-UA` are known to the bundler, but the bundler builds one MSI per language, and only four Tauri-specific strings need a `.wxl` file | High (read from the bundler source) |
| AGP `generateLocaleConfig` on both flavors | Documented since AGP 8.1, set in `androidResources {}` of the app module with `unqualifiedResLocale` in `res/resources.properties`. It applies from Android 13 (API 33) only; on API 19 to 32 the generated `android:localeConfig` attribute has no effect, so both flavors can enable it. Not built in this task | Medium: from documentation, not from a build |
| Cyrillic in Inter and JetBrains Mono | Complete for Russian and Ukrainian in the release files (checked in the font `cmap` tables). No font files exist in `design/` yet; the checked files are the official Inter 4.1 and JetBrains Mono 2.304 release archives | High |

## 1. Angular runtime translations with ICU messages

### Options

| Option | How it works | Consequence for WDT |
|---|---|---|
| Build-time i18n per locale (official guide) | `ng build --localize` makes one complete copy of the app per locale; translations are merged at build time | Three copies of the frontend inside the app bundle, and the app must load the folder of the chosen language. The guide says "compile once, then translate for each locale", but each locale still ships as its own distributable [A1] |
| Runtime loading (chosen) | One build. At startup the app fetches the translation map for the user's language, calls `loadTranslations(map)`, registers the locale data, then bootstraps with `LOCALE_ID` set | One `dist`; language change is a WebView reload, which D-33 already accepts [A2] |

### What the sources say

- The official i18n pages (`merge`, `deploy`, `locale-id`, `format-data-locale`, `prepare`) describe build-time translation only. The only mention of runtime use is the `ng add @angular/localize --use-at-runtime` option, which puts `@angular/localize` into `dependencies` [A1].
- The API comment of `loadTranslations` in `@angular/localize` 22.3.3 states that it loads translations "applied to the `$localize` tagged strings at runtime, in the browser", that translations are processed once when the string is first encountered, and that loading new translations later "will not change the translated text of messages that have already been translated". Message IDs and format are those of the "simple JSON" file written by `ng extract-i18n` [A2].
- `@angular/localize` 22.3.3 is MIT licensed [A3].

### Test (reproduced from the spike)

Environment: Angular CLI 22.3.1, `@angular/localize` 22.3.3, vitest 5.1.2, jsdom 31.3.0, Node 26.15.0. Template:

```html
<p id="plural" i18n="@@fileCount">{count(), plural, =0 {No files} one {{{count()}} file} other {{{count()}} files}}</p>
<p id="plain" i18n="@@title">Nearby devices</p>
<p id="kind" i18n="@@kind">Sent to {kind(), select, phone {a phone} other {a computer}}</p>
```

`ng extract-i18n --format json` produced (custom IDs `@@name` are kept; a nested ICU inside a sentence gets its own hash ID):

```json
{
  "fileCount": "{VAR_PLURAL, plural, =0 {No files} one {{INTERPOLATION} file} other {{INTERPOLATION} files}}",
  "title": "Nearby devices",
  "kind": "Sent to {$ICU}",
  "1787371118962280588": "{VAR_SELECT, select, phone {a phone} other {a computer}}"
}
```

The test registered `ru` locale data, called `loadTranslations` with a Russian map before the first render, rendered the component with `LOCALE_ID` `ru`, and printed the text. Result:

| count | rendered |
|---|---|
| 0 | Нет файлов |
| 1 | 1 файл |
| 2 | 2 файла |
| 5 | 5 файлов |
| 21 | 21 файл |
| 22 | 22 файла |
| 25 | 25 файлов |

The plain and `select` messages rendered "Устройства рядом" and "Отправлено на телефон". So ICU `plural` follows the CLDR Russian rules (`one`, `few`, `many`) at runtime, as D-33 requires.

Observed constraints:

- Order matters. The first run of the same test with no translations loaded cached the English text for that component; loading translations afterwards had no effect. After `clearTranslations()` the rendered text of an already-rendered component stayed Russian. This matches the API comment, and it is why the language change must reload the WebView (D-33).
- The locale data (`@angular/common/locales/ru`, `.../uk`) must be registered with `registerLocaleData`, or the plural rules fall back to English (observed: with `ru` as `LOCALE_ID` but English strings, 21 rendered with the "one" form, which shows the Russian rules were active).
- A message containing a nested ICU gets a second message with a generated numeric ID, so the translation file has more than one entry per sentence. Prefer a whole-sentence ICU, or give each ICU its own `@@id`.
- Not tested: a real WebView, `$localize` in TypeScript code, and `ng extract-i18n` in the production configuration. The test ran under jsdom.

### Recommendation

- Use `@angular/localize` with `--use-at-runtime`, runtime loading, one build. Pin `@angular/localize` to the same version as `@angular/core` (22.3.3 on 2026-12-13).
- Startup order: read the language setting from the Rust side, `import()` the translation JSON for it, call `loadTranslations`, `registerLocaleData`, then `bootstrapApplication` with `{ provide: LOCALE_ID, useValue: language }`.
- Keep `en` as the source (no translation file loaded), `ru` and `uk` as JSON maps committed to the repository.
- The parity test in D-33 can compare the keys and placeholders of the three maps (`ng extract-i18n` output against `ru.json` and `uk.json`).

Conflict with a decision: none. D-33 says "verify runtime loading with ICU messages in the current Angular major"; it works, with the caveat that the official guide does not document it.

## 2. Rust strings: Fluent

| Crate | Version | Released | License | Notes |
|---|---|---|---|---|
| fluent-bundle | 0.16.0 | 2025-05-22 | Apache-2.0 OR MIT | Formats messages; plural rules through `intl_pluralrules` |
| fluent | 0.17.0 | 2025-05-23 | Apache-2.0 OR MIT | Convenience re-export, not needed |
| fluent-syntax | 0.12.0 | 2025-05-22 | Apache-2.0 OR MIT | Pulled in by `fluent-bundle` |
| fluent-langneg | 0.14.2 | 2025-10-23 (0.13.1 was published a day later, 2025-10-24) | Apache-2.0 OR MIT | Negotiates the language between requested and available |
| unic-langid | 0.9.6 | 2025-05-09 | MIT OR Apache-2.0 | Language identifiers |
| intl_pluralrules | 7.0.2 | 2022-10-19 | Apache-2.0/MIT | CLDR plural rules; 2022 data |
| intl-memoizer | 0.5.3 | 2025-05-22 | Apache-2.0 OR MIT | Pulled in |
| fluent-templates | 0.15.1 | 2026-08-05 | MIT/Apache-2.0 | Optional helper that loads `.ftl` files from a folder; not needed for a small set of strings |
| sys-locale | 0.3.2 | 2024-11-01 | MIT OR Apache-2.0 | System language lookup, for the "System" setting |
| i18n-embed 0.16.0 (MIT), rust-i18n 4.2.4 (MIT), icu_plurals 2.4.0 (Unicode-3.0) | | | | Alternatives, not chosen |

All rows from crates.io, checked 2026-12-13 [R1].

Test (`fluent-bundle` 0.16.0, `unic-langid` 0.9.6, Rust 1.100.1): a message `files` with selectors `[one]`, `[few]`, `[many]`, `*[other]` for `ru` and `uk`, with `set_use_isolating(false)` for plain output. Results had no formatting errors:

- `ru`: 0 → "0 файлов", 1 → "1 файл", 2 → "2 файла", 5 → "5 файлов", 11 → "11 файлов", 21 → "21 файл", 22 → "22 файла", 25 → "25 файлов".
- `uk`: 0 → "0 файлів", 1 → "1 файл", 2 → "2 файли", 5 → "5 файлів", 11 → "11 файлів", 21 → "21 файл", 22 → "22 файли", 25 → "25 файлів".

These are the CLDR categories for both languages. Note: `fluent-bundle` wraps placeables in Unicode isolation marks by default. The test turned them off; whether the marks matter in Windows and Linux notification text was not tested.

Recommendation: `fluent-bundle`, `unic-langid`, `fluent-langneg`, `sys-locale`, with `.ftl` files embedded by `include_str!`. No `fluent-templates` (one more dependency for a few dozen strings). The `ftl` parity test (same message IDs and same variables in `en`, `ru`, `uk`) is a unit test over `fluent-syntax`. A different mechanism from Angular's is unavoidable: Angular's `@angular/localize` message format is not Fluent. D-33 already accepts this.

Risk: `fluent-rs` releases are mostly from May 2025; no release in the last 6 months. It is the reference Fluent implementation (project-fluent), so the risk is low.

## 3. Tauri installers in Russian and Ukrainian

Source: the Tauri bundler crate `tauri-bundler` 2.11.1 (2026-12-12, Apache-2.0 OR MIT) [R2] and the Tauri documentation page on Windows installers [R3].

| Installer | Finding |
|---|---|
| NSIS (`-setup.exe`) | Multi-language in one file. `bundle.windows.nsis.languages` lists the languages; `displayLanguageSelector: true` shows a chooser (by default the system language decides). The bundler ships translated Tauri strings as `languages/Russian.nsh` and `languages/Ukrainian.nsh` (present in 2.11.1 together with 22 other languages), and `customLanguageFiles` can override or add a language. Names are the NSIS names: `Russian`, `Ukrainian`, `English` |
| WiX (`.msi`) | Built with WiX 3.14.1 (`wix314-binaries.zip`). `bundle.windows.wix.language` takes a culture such as `ru-RU` or `uk-UA` (both are in the bundler's `languages.json` with their LCID and code page), but an array makes one MSI per language, named by suffix. The bundler's own strings are four (`LaunchApp`, `DowngradeErrorMessage`, `PathEnvVarFeature`, `InstallAppFeature`); `default-locale-strings.xml` supplies English for any that a `.wxl` file does not set. A `localePath` to a `WixLocalization` file with `Culture="ru-RU"` translates them |

Consequence for D-33 ("Installers offer the three languages"): the NSIS installer can offer all three in one file. The MSI cannot: it is three MSI files, or one `en-US` MSI. The product name stays "Wireless Data Transmission" (D-27). Recommendation: NSIS with `languages: ["English", "Russian", "Ukrainian"]` and the selector; MSI per language only if the owner wants MSI in Russian or Ukrainian, otherwise English MSI. Decision for the owner or architect: keep English-only MSI (smaller release set) or three MSI files.

Not verified: how the translated NSIS texts look on screen (not built; this host has no Windows).

## 4. AGP `generateLocaleConfig` on both flavors

Source: Android developer guide "Per-app languages" [A4].

- Since Android Studio Giraffe and AGP 8.1, `android { androidResources { generateLocaleConfig = true } }` makes AGP generate the `LocaleConfig` file and reference it from the final manifest. The set of languages comes from the `res` folders of the app module and its library dependencies (so the `android/localization` module with `values-ru` and `values-uk` is picked up). The default (unqualified) locale is set in `res/resources.properties` of the app module as `unqualifiedResLocale=en-US`. `compileSdk` must be 33 or higher (WDT uses 37). With the feature on, a hand-written `LocaleConfig` file makes the build fail.
- "The automatic per-app language feature supports apps that run Android 13 (API level 33) or higher." On earlier versions the system settings screen does not exist; the app follows the system language, which D-33 specifies. The generated manifest attribute `android:localeConfig` is a newer attribute and is ignored on older platforms (the guide says the feature applies from 33).
- AGP versions: AGP 9.4.1 (compatible set) and 9.5.3 both come after 8.1. The Gradle DSL name was checked only in the guide (AGP 9 documentation was not searched).
- Both flavors share the app module, so one setting covers legacy (minSdk 19) and modern (minSdk 24). If it is placed in `defaultConfig`-level code of the `app` module, no flavor-specific work is needed.
- Not built: no Android SDK on this host. Verification belongs to WP-0.3 or WP-0.4: build both flavors, then inspect the merged manifest for `android:localeConfig` and the generated `_generated_res_locale_config.xml` listing `en-US`, `ru` and `uk`.
- Related: the guide also describes `resourceConfigurations` in `defaultConfig`, which keeps translations of other libraries out of the APK. Its name in AGP 9 was not checked.

Conflict with a decision: none.

## 5. Cyrillic coverage in Inter and JetBrains Mono

`design/` contains `tokens.json`, `icons/` and `figma-export/` but no font files, so the check ran on the official release archives that WP-0.6 would bundle. Method: read the `cmap` table of each TrueType file and look up code points.

| File (archive) | Size | Basic Russian А to я, Ё, ё | Ukrainian Ґ ґ Є є І і Ї ї | U+02BC apostrophe | U+2019 | № | « » | combining acute U+0301 |
|---|---|---|---|---|---|---|---|---|
| Inter 4.1 `InterVariable.ttf` (2024-11-16, OFL-1.1) | 879,708 bytes | yes | yes | yes | yes | yes | yes | yes |
| Inter 4.1 `extras/ttf/Inter-Regular.ttf` (static) | 411,640 bytes | yes | yes | yes | yes | yes | yes | yes |
| JetBrains Mono 2.304 `fonts/ttf/JetBrainsMono-Regular.ttf` (2023-01-14, OFL-1.1) | 273,900 bytes | yes | yes | yes | yes | yes | yes | yes |
| JetBrains Mono 2.304 `fonts/variable/JetBrainsMono[wght].ttf` | 303,144 bytes | yes | yes | yes | yes | yes | yes | yes |

Other sizes from the Inter 4.1 archive: Medium 417,300, SemiBold 419,744 and Bold 420,428 bytes (static TTF), `InterVariable.woff2` 352,240 and `Inter-Regular.woff2` 111,268; JetBrains Mono `JetBrainsMono-Regular.woff2` 92,164.

Findings and consequences:

- Both families cover every Russian and Ukrainian letter in D-33, including ґ, є, і, ї. No fallback font is needed on the desktop.
- Apart from letters: U+02BC (the Ukrainian apostrophe) and the dash and quote marks used in typography are present.
- Android 4.4: DESIGN_TOKENS.md already chooses static Inter files for the legacy flavor. Whether variable fonts work on API 19 was not tested, and no source was read for it. The static `ttf` weights used by the design (400, 500, 600, 700) add about 1.7 MB to the legacy APK. Roboto (platform font on 4.4) covers Cyrillic, which D-33 states; this was not re-checked.
- The monospace font is used for codes, fingerprints and paths, which may contain Cyrillic file names; the check shows glyphs exist.

Limits: only the code points above were checked, not the shaping of Ukrainian locale-specific forms (`locl` features) in the browser. Inter has Cyrillic localization features; browsers apply them from the `lang` attribute, so the WebView `lang` should be set to `ru` or `uk`.

## Conflicts with decisions

None. Two items need a choice:

1. MSI languages: one English MSI, or one MSI each for `en-US`, `ru-RU`, `uk-UA` (section 3).
2. Whether the runtime-loading path of `@angular/localize` is acceptable while the official guide documents only build-time translation (section 1). The API comment of `loadTranslations` supports it, and the spike worked.

## New dependencies for the baseline

| Item | Version | Date | License | Source |
|---|---|---|---|---|
| @angular/localize | 22.3.3 | 2026-12-09 | MIT | [A3] |
| fluent-bundle | 0.16.0 | 2025-05-22 | Apache-2.0 OR MIT | [R1] |
| fluent-langneg | 0.14.2 | 2025-10-23 | Apache-2.0 OR MIT | [R1] |
| unic-langid | 0.9.6 | 2025-05-09 | MIT OR Apache-2.0 | [R1] |
| sys-locale | 0.3.2 | 2024-11-01 | MIT OR Apache-2.0 | [R1] |
| fluent-syntax | 0.12.0 | 2025-05-22 | Apache-2.0 OR MIT | [R1] (for the parity test) |
| tauri-bundler | 2.11.1 | 2026-12-12 | Apache-2.0 OR MIT | [R2] (bundled in the Tauri CLI) |

## Sources

- [A1] Angular i18n guide pages in the Angular repository: https://raw.githubusercontent.com/angular/angular/main/adev/src/content/guide/i18n/merge.md, `deploy.md`, `add-package.md`, `locale-id.md` (same folder); https://angular.dev/guide/i18n/merge. Fetched 2026-12-13.
- [A2] `@angular/localize` 22.3.3 package (API comment of `loadTranslations`, `clearTranslations`), downloaded from the npm registry on 2026-12-13: https://registry.npmjs.org/@angular/localize and the tarball it lists.
- [A3] https://registry.npmjs.org/@angular/localize/latest (version 22.3.3, MIT, 2026-12-13).
- [A4] Android developers, "Per-app languages": https://developer.android.com/guide/topics/resources/app-languages (fetched 2026-12-13).
- [R1] crates.io API: https://crates.io/api/v1/crates/fluent-bundle and the same path for `fluent`, `fluent-syntax`, `fluent-langneg`, `fluent-templates`, `intl_pluralrules`, `intl-memoizer`, `unic-langid`, `sys-locale`, `i18n-embed`, `rust-i18n`, `icu_plurals` (2026-12-13). Repository: https://github.com/projectfluent/fluent-rs
- [R2] `tauri-bundler` 2.11.1 source (`src/bundle/windows/nsis/languages/*.nsh`, `nsis/mod.rs`, `msi/languages.json`, `msi/default-locale-strings.xml`, `msi/mod.rs`): https://static.crates.io/crates/tauri-bundler/tauri-bundler-2.11.1.crate
- [R3] Tauri, Windows installer guide: https://v2.tauri.app/distribute/windows-installer/ (2026-12-13)
- [F1] Inter 4.1 release archive: https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip ; JetBrains Mono 2.304: https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip (downloaded 2026-12-13, checked with a small `cmap` reader, no font tools).
