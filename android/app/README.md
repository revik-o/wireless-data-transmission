# Application module

## Launcher icons

The icon is the owner's logo, the same one the desktop uses (`desktop/frontend/src/assets/wdt-application-icon.svg`).

- Adaptive icon, API 26 and later: `src/main/res/mipmap-anydpi-v26/launcher_icon.xml` and `launcher_icon_round.xml`. Background color `launcher_icon_background` (`#191919`, the logo plate), foreground and monochrome layer `drawable-v26/launcher_icon_foreground.xml`. The glyph is the SVG's `foreground` group at scale 1.0 of the 108 viewport. Measured from the paths at 20 px per dp, the farthest glyph point (a corner of "WDT") is 25.2 dp from the center, well inside the 33 dp safe circle, and the glyph is 46% x 57% of the 72 dp visible area, matching the owner's icon (45% x 57%).
- Legacy rasters, API 19 to 25: `src/main/res/mipmap-<density>/launcher_icon.png` (rounded square plate, 5/6 of the canvas, so 40 dp of 48 dp with a transparent margin, like the owner's icon at 79%) and `launcher_icon_round.png` (full circle plate, platform norm), 48, 72, 96, 144 and 192 px. PNG, because both have transparent corners.

Regenerate the rasters from this directory (ImageMagick 7, `magick`):

```
SVG=../../desktop/frontend/src/assets/wdt-application-icon.svg
for pair in mdpi:48 hdpi:72 xhdpi:96 xxhdpi:144 xxxhdpi:192; do
  density=${pair%%:*}; pixels=${pair##*:}
  plate=$((pixels*5/6))
  magick -background none -density 1152 $SVG -resize ${plate}x${plate} -gravity center -extent ${pixels}x${pixels} PNG32:src/main/res/mipmap-$density/launcher_icon.png
  sed 's|<rect id="background" width="108" height="108" rx="16"|<circle id="background" cx="54" cy="54" r="54"|' $SVG \
    | magick -background none -density 1152 svg:- -resize ${pixels}x${pixels} PNG32:src/main/res/mipmap-$density/launcher_icon_round.png
done
```

Tests: `LauncherIconManifestTest` (merged manifest, Robolectric, both flavors), `LegacyLauncherIconTest` (API 19 bitmap size) and `ModernLauncherIconTest` (API 37 adaptive layers).
