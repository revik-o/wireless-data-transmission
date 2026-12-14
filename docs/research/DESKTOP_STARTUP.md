# Desktop cold start: facts behind D-57

Checked 2026-12-14. Answers the seven questions of the coordinator for D-57 (`docs/architecture/DECISIONS.md`) and `docs/architecture/PERFORMANCE.md`.

Test setup: a scratch Tauri app outside the repository (`/tmp/claude-1001/s/486527174779/scratchpad/ds`), Tauri crate `=2.13.1` and `tauri-build =2.8.1` (the versions in `VERSION_BASELINE.md`), with the resolved `wry` 0.58.2, `tao` 0.38.0, `tauri-runtime-wry` 2.14.0, `tauri-utils` 2.11.1. Host: Debian 13, WebKitGTK 2.54.3 (`pkg-config --modversion webkit2gtk-4.1`), Rust 1.100.1. The app ran on X11 only: a nested `Xephyr` server with `kwin_x11` as the window manager, `GDK_BACKEND=x11`, debug build, software rendering. Frames were recorded with `ffmpeg -f x11grab` at 60 frames per second. Input was injected through `libxdo`.

Not tested: Windows and WebView2 (no Windows machine), native Wayland (the host session is KWin on Wayland, the probe ran under X11), a release build, a real GPU. Every Windows statement below comes from documentation or from the Tauri, wry and tao source of the versions above, and is marked "Windows, not run".

Summary:

| # | Question | Answer | Tested |
|---|---|---|---|
| 1 | `background_color` covers window and WebView before first paint | Yes on Linux (measured). On Windows, by source: both layers | Linux X11 yes, Windows no |
| 2 | `build()` waits for WebView ready? Window before first paint? | `build()` does not wait for the page. Window is visible when it returns, before any page content | Linux yes, Windows source only |
| 3 | `data-tauri-drag-region` before app scripts | Yes: drag and double click work on a page with no script. Drag needs `core:window:allow-start-dragging`, which is not in `core:window:default`. Double click needs `core:window:allow-internal-toggle-maximize`, which is in the default set | Linux X11 yes, Windows no, Wayland no |
| 4 | Tauri hashes for inline `<style>` and inline SVG | No hashes for styles: Tauri adds a nonce to `<style>` elements. Inline scripts get hashes. Inline SVG elements need nothing. `style` attributes are blocked. Angular needs `ngCspNonce` | Linux yes |
| 5 | Query string kept in `WebviewUrl::App("index.html?language=uk")` | Yes | Linux yes, Windows source only |
| 6 | When `PageLoadEvent::Started` fires | After the main response starts to arrive, not at navigation start | Linux yes, Windows docs |
| 7 | FCP in WebKitGTK 2.54, LoAF in WebView2 | FCP yes. Long animation frames: not in WebKitGTK; WebView2 from runtime 123 by documentation | FCP measured, LoAF not run |

## 1. Window background color

- API: `WebviewWindowBuilder::background_color(Color)` sets both layers. The Tauri source (`tauri-2.13.1/src/webview/webview_window.rs`, line 1292) calls `window_builder.background_color(color)` and `webview_builder.background_color(color)`. The config key `backgroundColor` reaches the window layer through `tauri-runtime-wry` (`lib.rs` line 912) and the webview layer through `webview_attributes.background_color` (line 4565).
- Documentation (docs.rs, 2026-12-14): "Set the window and webview background color." Platform notes: Windows: the alpha channel is ignored for the window layer; on Windows 8 and newer a non-zero alpha on the webview layer is replaced by 255. macOS and iOS: not implemented for the webview layer. Linux: no note.
- Linux measurement (WebKitGTK, X11). A page that answers after 6 seconds keeps the WebView empty. A 3.5-second recording at 60 frames per second, window at 600 by 400, one pixel of the content area:

  | Run | Frames of the window area |
  |---|---|
  | without the option | frame 1 black (desktop), then rgb(32,35,38) for about 8 frames (about 130 ms), then white rgb(255,255,255) for the rest |
  | with `background_color(16,32,48)` | black (desktop), then rgb(16,32,48) from the first frame in which the window exists, unchanged until the page loads |

  So on WebKitGTK the option removes the dark-gray and the white frames. The first visible frame of the window is already the canvas color. The WebView layer comes from `webview.set_background_color` before the first load (`wry-0.58.2/src/webkitgtk/mod.rs`, line 302) and the window layer from tao (`tao-0.38.0/src/platform_impl/linux/window.rs`, line 298).
- Windows, not run, by source: wry passes the color to `ICoreWebView2ControllerOptions3::SetDefaultBackgroundColor` when the controller is created (`wry-0.58.2/src/webview2/mod.rs`, lines 436 to 458, alpha forced to 255 unless 0). If that interface is missing it calls `SetDefaultBackgroundColor` on the controller right after creation (line 501). The window layer is the Win32 client area: tao fills it in `WM_ERASEBKGND` with the color (`tao-0.38.0/src/platform_impl/windows/event_loop.rs`, line 1040), so the color shows while the WebView2 controller is still being created. WebView2 documents `DefaultBackgroundColor` as the color shown before a page is rendered. This still needs a screen recording on Windows 10 and 11 (WP-0.4c).
- Detail for WP-0.4c: the config key and the builder method are the same feature. In code, a color set with the builder is the one the D-57 Rust test checks. `set_background_color(None)` after creation resets the WebView to white (`tauri-runtime-wry`, line 1995), so do not call it.

## 2. Does window creation wait for the WebView?

- Linux, measured: `build()` returned 104 to 119 ms after it was called (several runs), `is_visible()` was `true`, and the first recorded frame of the window already existed with the canvas color. With a page that answers after 6 seconds, the window stayed on the canvas color for the whole wait and the page-load events came 6.2 seconds later. With an app page (`tauri://localhost/...`) the sequence was: build returns at +104 ms, `Started` at +135 ms, `Finished` at +149 ms. `build()` therefore waits for the creation of the WebView object and its web process, not for the page.
- Order of appearance: the window is mapped when it is created (`visible` defaults to true; docs.rs: "Whether the window should be immediately visible upon creation"), before any page content is painted.
- Windows, not run, by source: `wry` creates the environment and the controller and waits for both with `webview2_com::wait_with_pump` (`wry-0.58.2/src/webview2/mod.rs`, lines 412 and 470), so `build()` returns after the WebView2 browser process and controller exist, still before navigation completes. tao shows the window at creation (`win.set_visible(self.attributes.visible)`, `window.rs` line 1244), which is before the WebView2 controller exists, so the window layer color (section 1) is what the user sees first.
- Documented deadlock (docs.rs, `WebviewWindowBuilder::new`): "On Windows, this function deadlocks when used in a synchronous command and event handlers". Create the window in `setup` or in an async command.

## 3. `data-tauri-drag-region` before app scripts

- Mechanism: the window plugin registers `drag.js` as a plugin initialization script (`tauri-2.13.1/src/window/plugin.rs`, line 243, `js_init_script`; the script is `src/window/scripts/drag.js`). The browser runs initialization scripts at document creation, before any script of the page. The script adds a `mousedown` listener on `document`; a left click with `detail` 1 on a drag region calls `plugin:window|start_dragging`, with `detail` 2 it calls `plugin:window|internal_toggle_maximize`.
- Linux X11 measurement, a page with only an HTML strip carrying `data-tauri-drag-region` and no `<script>` at all:
  - Window with `core:window:allow-start-dragging` and `core:window:allow-internal-toggle-maximize`: a mouse drag of 100 by 80 pixels produced 10 `Moved` events and ended at +100,+80. A double click then produced `Moved` to 0,0 and `Resized` to the full screen (maximized).
  - Window with only `core:default`: the same drag produced no event (denied). The same double click maximized the window.
- Permissions (Tauri 2.13.1 `permissions/window/autogenerated/reference.md`): `core:window:default` contains `allow-internal-toggle-maximize` and does not contain `allow-start-dragging`. A capability must add `core:window:allow-start-dragging` for dragging. Double click maximize works with the default set. Both are checked per window label in the capability file.
- Behavior details from `drag.js` that matter for the splash and the title bar:
  - A bare `data-tauri-drag-region` triggers only for clicks directly on that element, not on its children. `data-tauri-drag-region="deep"` covers the whole subtree. `="false"` blocks.
  - Buttons, links, inputs, elements with `tabindex` other than -1 and some ARIA roles block dragging unless they carry the attribute themselves.
  - The double click always toggles maximize. The double click action of the system (D-46) is not read here; WP-0.4c keeps its own handler for that, or accepts this behavior.
- Not tested: Windows (WebView2 initialization scripts run before page scripts by documentation: "after the global object has been created, but before the HTML document has been parsed", `AddScriptToExecuteOnDocumentCreated`), native Wayland (`start_dragging` uses the compositor move request), and a window that is still loading.

## 4. Content security policy: inline styles, inline SVG, Angular critical CSS

Tested with `app.security.csp` = `default-src 'self'; connect-src 'self' ipc: http://ipc.localhost; style-src 'self' 'report-sample'; script-src 'self'; img-src 'self' data:`, no `unsafe-inline`.

- What the Tauri build does (`tauri-codegen` 2.8.1, `tauri-utils` 2.11.1, `tauri` 2.13.1 `manager/mod.rs`): every `<style>` element in an HTML asset gets a nonce attribute at build time (token `__TAURI_STYLE_NONCE__`), and the token is replaced by a random 128-bit nonce on every response, which is added to `style-src`. Hashes are computed for script assets (`.js`, `.mjs`) and for inline `<script>` blocks and added to `script-src`. There are no hashes for `<style>` contents (the `styles` hash list only carries the Tauri iframe style). Measured response header for the Angular test page:

  `style-src 'self' 'report-sample' 'nonce-<random>'` and `script-src 'self' 'sha256-...' ...` (nine hashes), no `unsafe-inline`.
  
  Docs (config reference, 2026-12-14): `dangerousDisableAssetCspModification` is `false` by default, and then "Tauri controls the CSP".
- Results on the probe page `csp.html`: an inline `<style>` element applied (nonce). An inline `<script>` block ran (hash). A `style="..."` attribute was blocked (`style-src-attr` violation) on an HTML element and on an SVG element. Inline `<svg>` markup rendered; presentation attributes such as `fill="rgb(...)"` applied (computed fill rgb(255,128,0)). So the splash may use inline SVG with presentation attributes and a `<style>` element, but no `style` attributes. For D-57 point 6: inline CSS in a `<style>` element passes without `unsafe-inline`; the fallback stylesheet is not needed.
- Angular 22 critical CSS inlining (`@angular/build` 22.3.1, default `optimization.styles.inlineCritical: true`). The production build of `desktop/frontend` emits an inline `<style>` with the critical CSS, a `<link rel="stylesheet" media="print" data-beasties-media="all">` and one inline `<script>` that sets the media to `all`. There is no inline event handler. Under the strict CSP above, all three passed with zero violations after the Tauri nonce and hash handling. Result: compatible.
- Problem found: Angular creates a `<style>` element at run time for every component with styles. On the real build, without further work, the strict CSP blocked those (`style-src-elem` violations for `.placeholder-screen[_ngcontent-...` and `.language-picker[...`). Fix that was measured: add `ngCspNonce="__TAURI_STYLE_NONCE__"` to `<wdt-application-root>` in `src/index.html`. Tauri replaces the token everywhere in the HTML with the same per-response nonce, Angular reads `ngCspNonce` and sets it on its style elements. Result: zero violations and the canvas color applied. Angular documents `ngCspNonce` and `CSP_NONCE` for this purpose (Angular CSP guide; not re-read in this session, the behavior was measured).
- Caveats: the nonce exists only in HTML assets served by the app protocol; a dev server (`devUrl`) is not rewritten, so the dev build needs a CSP without the nonce requirement or no CSP. The Angular option `security.autoCsp` (experimental, hash based on index.html scripts) was not tested and would add a second policy source; do not combine it with Tauri's policy.
- Windows: not run. Tauri sends the policy as a response header from the asset handler on every platform; the measured header came from the Linux build.

## 5. Query string in `WebviewUrl::App`

- Linux, measured: `WebviewUrl::App("index.html?language=uk".into())` loaded `tauri://localhost/index.html?language=uk`. The page-load event URL and `location.href` showed it, `location.search` was `?language=uk`, `URLSearchParams.get('language')` returned `uk`, and the asset handler served `index.html` normally (the query is ignored for file lookup).
- Source (`tauri-2.13.1/src/manager/webview.rs`, lines 477 to 494): the app URL is joined with the path through `Url::join`, which keeps a query string. The only special case is a path exactly equal to `index.html`, which becomes the bare root URL. With a query the path differs, so the join is used.
- Windows, not run: the app URL base is `http://tauri.localhost/` (or `https://` with `use_https_scheme`), the same join applies; no platform-specific code touches the query.

## 6. When `PageLoadEvent::Started` fires

- Tauri maps `wry::PageLoadEvent::Started` and `Finished` (`tauri-runtime-wry` lines 4760 to 4768).
- WebKitGTK: wry calls the handler with `Started` on `LoadEvent::Committed` and with `Finished` on `LoadEvent::Finished` (`wry-0.58.2/src/webkitgtk/mod.rs`, lines 492 to 498). WebKitGTK documents Committed as "The content started arriving for a page load" and its own `Started` ("a new load request has been made. No data has been received yet") is not used. Measured: with a server that delayed its response by 6 seconds, `Started` came 6.2 seconds after window creation, only when the response arrived, and `Finished` 7 to 22 ms later. With the app protocol: `Started` 31 ms after `build()` returned, `Finished` 14 ms after that.
- WebView2: wry uses `ContentLoading` for `Started` and `NavigationCompleted` for `Finished` (`wry-0.58.2/src/webview2/mod.rs`, lines 768 and 780). Microsoft documents `ContentLoading` as "WebView2 starts loading content for the new page", after `NavigationStarting` and `SourceChanged` and before `HistoryChanged`, `DOMContentLoaded` and `NavigationCompleted`; it "triggers before any content is loaded, including scripts added with AddScriptToExecuteOnDocumentCreated" (WebView2 reference and "Navigation events" page, 2026-12-14). The documentation does not say whether it waits for the response headers. Not run.
- Consequence for D-57 point 5: on neither WebView does `Started` mean "navigation requested". It is the moment content begins to arrive, so a hidden window shown at `Started` is shown just before the first paint. The 1,000 ms fallback is needed when the page never answers.

## 7. First contentful paint and long animation frames

- WebKitGTK 2.54.3, measured (`PerformanceObserver.supportedEntryTypes` inside the Tauri window): `event`, `first-input`, `largest-contentful-paint`, `mark`, `measure`, `navigation`, `paint`, `resource`. `performance.getEntriesByType('paint')` returned `first-contentful-paint` for every page tried (13 ms for a trivial page, 57 to 93 ms for the Angular build in a debug build). Time origin is the navigation start of the page, not process start, so DS2 must add the time from process start to navigation start (the page-load start mark in Rust).
- Not supported in WebKitGTK 2.54.3 (measured): `long-animation-frame` and `longtask` are absent from the supported list. Code that observes them must feature-detect with `supportedEntryTypes.includes(...)`.
- WebView2: Long animation frames shipped in Chrome 123 after an origin trial in 116 to 122 (Chrome for Developers, "Long animation frames"; the page lists Edge 123). WebView2 runs the Evergreen Chromium runtime, which tracks Edge Stable (Microsoft Learn distribution page, updated 2026-10-02), so a current runtime has it. Not run on Windows: feature detection with `supportedEntryTypes` is still required, since the runtime can be pinned or old.

## Consequences for the D-57 text

1. Point 4: the option covers both layers on Linux (measured) and, by source, on Windows. Keep the Windows recording in WP-0.4c.
2. Point 5: the hidden-window fallback is likely not needed on Linux (measured, no light frame), still to be recorded on Windows.
3. Point 6: inline `<style>` and inline SVG pass the strict CSP; no external stylesheet needed. No `style` attributes in the splash.
4. Point 7: add `ngCspNonce="__TAURI_STYLE_NONCE__"` to the root element, otherwise Angular's component styles are blocked.
5. Point 6 also: a bare `data-tauri-drag-region` ignores clicks on children; a splash strip that is empty works, an Angular title bar with child elements needs `deep` or the attribute on each child. The capability for the main window needs `core:window:allow-start-dragging`.
6. The query string stays (point 4 of D-57 and the `main.ts` read).

## Sources (all checked 2026-12-14)

- Tauri `WebviewWindowBuilder`: https://docs.rs/tauri/2.13.1/tauri/webview/struct.WebviewWindowBuilder.html
- Tauri configuration reference: https://v2.tauri.app/reference/config/
- Source read from the cargo registry: `tauri` 2.13.1, `tauri-runtime-wry` 2.14.0, `tauri-codegen` 2.8.1, `tauri-utils` 2.11.1, `wry` 0.58.2, `tao` 0.38.0 (crates.io, Apache-2.0 OR MIT; `tao` Apache-2.0)
- WebView2 events and scripts: https://learn.microsoft.com/en-us/microsoft-edge/webview2/reference/win32/icorewebview2 and https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/navigation-events
- WebView2 distribution: https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution
- WebKitGTK `LoadEvent`: https://webkitgtk.org/reference/webkit2gtk/stable/enum.LoadEvent.html
- Long animation frames: https://developer.chrome.com/docs/web-platform/long-animation-frames
- Paint timing (MDN, "Baseline widely available since April 2021"): https://developer.mozilla.org/en-US/docs/Web/API/PerformancePaintTiming
- Angular build options (`inlineCritical`, `autoCsp`): the schema inside `@angular/build` 22.3.1 in `desktop/frontend/node_modules`
- Measurements: the probe project and logs in the scratchpad named above (not in the repository)

## Unverified

- Everything on Windows and WebView2 (sections 1, 2, 3, 5, 6, 7), and the order of the first frames there.
- Native Wayland on Linux; the tests ran under X11.
- Release builds. Drag and first-frame timing were measured in a debug build.
- Whether `ngCspNonce` plus Tauri's token still works with the production Angular `ng build` hashes of `main.js`: it did with the build in this session (zero violations).
- The exact Angular CSP guide text; the behavior was measured instead.
