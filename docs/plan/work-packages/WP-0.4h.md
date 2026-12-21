# WP-0.4h: Desktop splash: owner's logo from the first frame, no gray window (owner report 2026-12-21)

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `desktop/src-tauri/` (window creation, icons), `desktop/frontend/src/index.html`, `desktop/frontend/src/index-html.spec.ts`, the title bar logo component and its tests under `desktop/frontend/src/app/` if the logo appears there, `desktop/frontend/e2e/` screenshot baselines that change
- Tags: ui
- Depends on: WP-0.4c, WP-0.4f, WP-0.4e, committed
- Size estimate: S to M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Goal

The owner started the desktop app on his workstation (Debian 13, KDE Plasma on Wayland). On a cold start he sees a gray window first, and the splash appears a few milliseconds later. The splash also shows a placeholder mark instead of his logo. He wants his logo and the title "Wireless Data Transmission" visible as soon as the window appears.

After this WP:
- The window never shows anything but the splash on Linux, X11 and Wayland, in both the debug and the release build.
- The splash, the title bar lockup and the window and app icons use the owner's existing logo.

## Background

D-57 (`docs/architecture/DECISIONS.md`, points 4 to 6) already plans for this:
- **Point 4:** the canvas color fills the window before the first WebView frame, via `background_color`.
- **Point 5:** the window is created visible. The fallback order applies to any platform whose first frames show anything other than the canvas color or the splash: create the window hidden, and show it at `PageLoadEvent::Started` or after 1,000 ms, whichever comes first.
- **Point 6:** the static splash lives inside `index.html`.

The Linux facts were measured only under X11. Native Wayland was never recorded. The owner's gray frame is therefore exactly the case where the fallback order applies.

## Scope

1. **Reproduce first, without touching the owner's session.**
   - Use a private nested `kwin_wayland --virtual` session (or `--windowed` inside a private Xephyr on a spare display), with a private `XDG_RUNTIME_DIR` and a private D-Bus, following `spikes/S5/desktop/linux/scripts/private_session.sh` and the WP-0.S5a lessons.
   - Run the app natively on Wayland (`GDK_BACKEND=wayland`) and under X11. Do this for the debug build as `cargo tauri dev` starts it (dev server), and for the release build (`cargo tauri build --no-bundle`).
   - Record what the first frames show where you can capture them. Otherwise use the D-57 startup trace marks (`WDT_STARTUP_TRACE`): the time from the window becoming visible to the first splash paint.
   - Say which combinations show a non-canvas frame.
2. **Fix.**
   - Apply the D-57 point 5 fallback order where the recording or trace shows a non-canvas frame: Wayland at least, and the dev-server debug build if it shows one.
   - If the canvas color simply does not reach the window on Wayland, also fix that per point 4 (for example the GTK window background), and say which fix removed the gray.
   - Keep the window geometry final before it appears, and keep the 1,000 ms timer.
   - Report the Linux order you chose, so the architect can write the D-57 status note.
3. **Owner's logo.**
   - The owner expects the look of his launcher icon. Read `git show origin/v.2.0.0:Android/app/src/main/res/mipmap-hdpi/ic_launcher.webp` (save it to the scratchpad and view it). The vector sources on the same branch are:
     - `Android/app/src/main/res/drawable/app_logo_100.xml`
     - `drawable/ic_launcher_foreground.xml`
     - `drawable/ic_launcher_foreground_16_9.xml`
     - `mipmap-anydpi-v26/ic_launcher.xml` with its background
   - Convert the vector drawable paths to SVG faithfully: same paths, same colors, no redraw.
   - Use it as inline SVG in the `index.html` splash (D-57 point 6: no request, no `style` attribute, presentation attributes only). Use it in the Angular title bar lockup if that shows a logo mark today.
   - Regenerate `desktop/src-tauri/icons/*` (window, taskbar and bundle icons) from the SVG with `cargo tauri icon`, or report why not.
   - Read only from the old branch with `git show`; never check it out.
4. **Tests.**
   - Update `index-html.spec.ts`: the splash contains the logo SVG and the product name, and has no `style` attribute.
   - Add a unit test for the visibility rule if it is a function: hidden until `Started`, timer fallback.
   - Update any Playwright screenshot baseline that changes.
   - Run the startup measurement once on the release build (CLAUDE.md "Desktop startup performance", spare display only) and report DS1 to DS4 against the WP-0.4e baseline (114, 211, 242 and 433 ms medians).

## Out of scope

- Android icons and `design/` (the OR-6 lane E WP does those later and will take this SVG as its source; put a copy of the SVG at `desktop/frontend/src/assets/` or wherever the frontend keeps it, and report its path).
- Any change to DECISIONS.md, the CSP rules of D-57 point 6, the title bar layout, and the Windows side beyond keeping it compiling.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/DECISIONS.md` D-57 points 4 to 7, D-65 points 1 and 2, D-27, D-34
- `docs/architecture/PERFORMANCE.md` section 3 (DS1 to DS5)
- `docs/knowledge/LESSONS_LEARNED.md`: the private session, style gate and WP-0.4f lines
- `app-refs/` desktop title bar frames for the lockup

## Acceptance criteria

1. Release and debug builds on Wayland and X11 in the private session show no frame other than the canvas color or the splash, by recording or by trace. The report names the method and the result per combination.
2. The splash shows the owner's logo, converted from his vector drawable, and the title, from the first splash frame.
3. The window and app icons are the owner's logo.
4. Frontend lint, unit and e2e tests and the Rust checks in CLAUDE.md pass, and the style gate is clean.
5. DS1 to DS4 are no worse than the baseline by more than 10 percent. If the fallback order delays DS1 by design, say by how much and why.

## Commands to run

- `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`
- `cd desktop/frontend && npm run lint && npm test && npm run e2e`
- The desktop startup performance command in CLAUDE.md, on a spare display only
- `python3 tools/style-gate/style_gate.py check --changed --scope=desktop`

## Notes from the orchestrator

- Never touch the owner's display (`:0`, `wayland-0`), session bus, runtime folder, clipboard or processes. Every GUI run happens in a private nested session. Stop only processes you started, by process id. During WP-0.S5a the owner's session was touched three times; do not repeat it.
- Save one screenshot of the splash, debug build in the private session, to the scratchpad for the design reviewer, and report its path.
- Report under 40 lines (OR-5): commands with results, CHANGED PATHS (mark new files with `git add -N`), the chosen visibility order per platform, DS numbers, the screenshot path, SHARED FILE CHANGES PROPOSED.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
