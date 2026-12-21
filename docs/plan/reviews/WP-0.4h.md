# Reviews: WP-0.4h, Desktop splash: owner's logo from the first frame, no gray window

## wdt-code-reviewer (sonnet), round 1, 2026-12-21

VERDICT: REQUEST_CHANGES (evidence gap, no code defect).
- Blocking: acceptance criterion 1 had no per-combination method or result, because the gray frame was not reproduced and no trace mark recorded when the window becomes visible. Add a `windowShown` mark in `WindowReveal::reveal_once` and report the winner per combination. (fixed in round 2)
- `window_reveal.rs:25-31`: a failed `show()` kept the flag set, so nothing retried. (fixed in round 2)
- `initial_window_visibility*.rs`: three files for one boolean; KISS. (fixed in round 2: `MainWindowFactory::VISIBLE_AT_CREATION`)
- `styles.scss:15`: `--color-logo` #ebebef to #ffffff is the owner logo's white glyph, not a token mapping. (design inventory note, FU-57)
- Logo path data in four places, tied together by tests. (accepted)
Correct: exactly-once reveal via `AtomicBool::swap`, later navigations ignored, timer task bounded, D-57 point 6 compliance of `index.html`.

## wdt-code-reviewer (sonnet), round 2 confirmation, 2026-12-21

VERDICT: APPROVE. All three findings resolved. Non-blocking: `main_window_factory.rs:91` test compares the constant with the same `cfg!` expression (cannot fail); `window_reveal.rs:35-52` narrow retry race if the last trigger sees the flag before a failed trigger resets it (very unlikely; left). Checks: `cargo test -p wdt-desktop` 158 passed, clippy, fmt, style gate 17 files clean.

Engineer trace evidence (private nested kwin_wayland and Xephyr, software rendering, 3 runs per combination): every run revealed by `pageLoadStarted`; windowCreated to windowShown 49 to 77 ms; windowShown to first contentful paint 27 to 46 ms; 2 to 4 canvas-only frames before the splash; no gray or other frame in 12 recordings. The owner's gray frame (real GPU, KDE Wayland) was not reproduced; the owner checks it on his machine.

## wdt-design-reviewer (sonnet), 2026-12-21

VERDICT: APPROVE. Blocking: none.
- Logo match: the owner's paths, plate #191919, glyph #ffffff, proportions within a few percent. Centering correct, nothing shifts when the title bar arrives. Title copy and weight correct. Glyph contrast about 17:1; the plate on the canvas is 1.10:1, decorative, the owner's color.
Non-blocking:
- Title bar lockup differs from `app-refs/desktop-windows/01-nearby.png` (reference: white disc with dark glyph and a "v2.0" badge; build: bare white glyph and "WDT"). Record the bare glyph as the owner's choice in DESIGN_INVENTORY.md; the badge belongs to WP-3.1. (FU-57)
- Plate corner radius rx=16 of 108 versus about 11% in the owner's icon (about 5 px at 1x). (accepted)
- The title renders in a fallback font: Inter is not bundled yet (predates this WP; WP-0.6 bundles fonts).
- Inline splash colors are literals; a test against `design/tokens.json` would stop drift. (FU-57, with WP-0.6)
