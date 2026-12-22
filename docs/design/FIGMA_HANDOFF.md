# Figma handoff

How the owner gives the agents what the screenshots cannot: exact tokens, icons, fonts, and missing screens.

## 1. What the agents need

| Item | Why | Where it goes |
|---|---|---|
| Figma file link, and a node link for every frame | Lets agents and the design reviewer look up exact values | Section 4 of this file |
| Variables (colors, type, spacing, radii), dark and light modes | Becomes `design/tokens.json`, the single source for all three UIs (D-13) | `design/tokens.json` |
| Icons as SVG | Same icons on Android, Windows and Linux | `design/icons/` |
| Font family names, weights and licenses | Fonts ship inside the apps, no CDN | VERSION_BASELINE.md; the files are bundled in `desktop/frontend/src/fonts/` and `android/design-resources/src/main/res/font/`, the license texts in `tools/design-tokens/font-licenses/` |
| App icon layers and logo mark as SVG | Launcher icons, tray, installers. The icons are built today from the owner's existing logo and follow the app icon policy of DESIGN_INVENTORY.md section 3 | `design/brand/` |
| Missing screens from DESIGN_INVENTORY.md section 4 | Agents follow the closest screen until then | `app-refs/<folder>/` plus a row in DESIGN_INVENTORY.md |

## 2. Option A: Figma MCP server in Claude Code (best with a paid Dev or Full seat)

1. Install it once, for all your projects:
   `claude plugin install figma@claude-plugins-official`
   or, without plugins:
   `claude mcp add --scope user --transport http figma https://mcp.figma.com/mcp`
2. In Claude Code run `/mcp`, choose `figma`, then Authenticate and allow access.
3. Paste the file link and the frame links into section 4 below.
4. Ask the orchestrator to run a one-time export WP: read the variables, download icons and frames, and commit them under `design/` and `app-refs/`. After that, agents work from the files in the repository and call Figma only for spot checks.

Call limits depend on the Figma plan and seat. Starter plans and View or Collab seats get only a handful of calls per month. Full or Dev seats on paid plans get about 200 per day. On a Starter plan, use option B, or upgrade only for the export week.

## 3. Option B: manual export (works on any plan)

1. Frames: export every frame as PNG at 1x (the sizes in DESIGN_INVENTORY.md) into the matching `app-refs/` folder, using lowercase names with dashes, for example `07-clipboard-light.png`.
2. Variables: export the variable collections as JSON with the Design Tokens plugin into `design/figma-export/design-tokens.tokens.json`, then ask the orchestrator to normalize it into `design/tokens.json` as described in `DESIGN_TOKENS.md`.
3. Icons: export the icon sheet as SVG into `design/figma-export/Icons.svg`, or each icon component as its own SVG. They are normalized into `design/icons/`, file names in full lowercase words with dashes.
4. Fonts and brand: write the font names and weights in section 4, and add the logo and app icon SVGs to `design/brand/`.

## 4. Links and notes (owner fills this in)

- Figma file:
- Frames:
  - Android legacy phone:
  - Android modern phone:
  - Android tablet:
  - Desktop:
- Fonts: Inter 4.1 (UI), JetBrains Mono 2.304 (codes, fingerprints, paths), bundled since WP-0.6a
- Icon set: custom, 24 px, 1.75 px stroke, 75 icons in `design/icons/`
- Notes: variables, text styles, effects, the Foundations page and the icon sheet were exported on 2026-12-13 (`design/figma-export/`, see `DESIGN_TOKENS.md`). The plan allows one variable mode, so light values come from the Foundations page. Still missing: frame links, light-theme screens, and the source files for `design/brand/`. The app icons and the splash logo are built from the owner's existing logo (branch `v.2.0.0`, `Android/app/src/main/res/drawable/app_logo_100.xml` and the launcher foreground drawables): desktop in WP-0.4h (`desktop/frontend/src/assets/wdt-application-icon.svg`, `desktop/src-tauri/icons/`), Android in WP-0.6c (`android/app/README.md`). `design/brand/` should get the logo mark and the icon layers as SVG (G11).
