# Lessons learned

One line per lesson: date, area, what went wrong or what worked, and what to do next time. Newest first. Agents read this before starting a work package in the same area.

- 2026-12-14, Rust: guards that read Rust source use `syn`, not text scanning (WP-0.4d: a text scanner missed Option in tuple positions, qualified paths and cfg_attr). Run guard mutations with `cargo test --no-fail-fast`, or the first failing test binary hides the others.
- 2026-12-14, testing: a test written to prove a fix must be shown failing against the old code (mutation check). WP-0.4b's first stream test counted microtask ticks and passed on the broken code too; wait on a real later event instead.
- 2026-12-14, frontend: Prettier's default whitespace mode changes Angular i18n messages; use `htmlWhitespaceSensitivity: strict` in `.prettierrc`.
- 2026-12-14, benchmarks: JVM timings need hundreds of warm-up iterations and every timer must exclude setup such as key generation. WP-0.S1 first reported a JVM handshake twice too slow (3 warm-ups) and a Rust handshake that included key generation; both were caught only by reviewers rerunning the numbers.
- 2026-12-14, Android: JVM tests cannot see API-level bugs in `core/*`. Animal Sniffer found `ConcurrentHashMap.computeIfAbsent` (API 24) in committed `EventStream` on its first run, and only the API 19 device test reproduced the crash. Run `animalsnifferMain` before reporting.
- 2026-12-14, build: a check that reports nothing proves nothing. WP-0.3 shipped a lint guard and a ktlint setup that checked no files, and WP-0.3b's guard test did not rerun when the catalog changed. Show every new check failing on a deliberate violation, run with `--rerun-tasks`, and declare every file a test reads as a task input.
- 2026-12-14, desktop: Tauri cannot trigger Windows 11 snap layouts from HTML; a native child window over the maximize button must answer `HTMAXBUTTON` (R-4, D-46).
- 2026-12-14, orchestration: a usage limit stopped three agents mid-task at night. Their work survived in the working tree and SendMessage resumed them; RESUME.md now covers the case where the session itself is lost.
- 2026-12-13, tooling: the workstation has no pip or venv, so the style gate's tree-sitter wheels are not installed. Extract the pinned wheels from tools/style-gate/requirements.txt into the scratchpad and run the gate with PYTHONPATH pointing there; change nothing in the system.
- 2026-12-13, Rust: a tokio broadcast receiver reports `Lagged(n)` when it falls behind. Never map it to `None`: surface it to the subscriber, or a terminal event can vanish silently (WP-0.4a review).
- 2026-12-13, planning: Android multicast cannot be tested between the emulator and the host (NATed network). Cover discovery with fakes in unit tests and on real Wi-Fi at H1.
- A decision that prescribes a test must name the exact clock or file semantics: D-59 point 7 compared CLOCK_MONOTONIC with `/proc/uptime` (CLOCK_BOOTTIME, counts suspend), which fails on any machine that has slept; CI runners never sleep, so only a reviewer caught it (WP-0.4c, one extra round).
- Rust integration-test helpers go in `tests/support/` and return `Result`; `allow-unwrap-in-tests` does not cover them (WP-0.4c).
- detekt 2.0 alpha: the plain `detekt` task has no type resolution and silently skips rules such as `ForbiddenMethodCall`; the Android gate runs `detektMain detektTest` (WP-0.3c).
- Angular's i18n lint flags static SVG attributes such as `d` and `stroke-linecap`; bind `[attr.d]` and put stroke styles in SCSS (WP-0.4f).
- Engineers mark new files with `git add -N` so the lane report has no `??` lines (WP-0.4f).
- The branch guard reads `2>&1` after a git command as a redirect to a file named `2`; drop the redirect or run the command without it (WP-0.4f).
- Tauri event `listen` and command `invoke` are both async; query state only after the listen registration resolves, or an event can be lost between them (WP-0.4f).
- `tasks.named { taskName -> ... }` (Gradle 8.6+, incubating, no warning on 9.8.1) keeps task lookup lazy; its lambda parameter is the name String, not a Task (WP-0.3d).
- Codex in `--sandbox workspace-write` cannot run Gradle (no `~/.gradle` writes, no network) and reports code as working without compiling it; the orchestrator must compile and test after every Codex run (WP-0.3d, three runs for about 10 lines).
- Copilot CLI with path-scoped `write(...)` rules, `shell(npm run)`/`shell(npm test)` and `shell(git)` denied can test its own frontend work; its reports matched the orchestrator's reruns (WP-0.4g, 2 runs, 1 real finding from review).
- 2026-12-15, WP-0.S2a: the style gate excludes `spikes/**` (configuration.json line 18), so "style gate clean" on spike code checks nothing. Spike briefs must ask reviewers to read for comments, abbreviations and builder use by hand.
- 2026-12-15, WP-0.S2a and WP-0.S2b: network tests that assert "nothing arrived" or print SKIPPED must prove the path was alive first. A dead reader, a dead listener process or a probe that turns errors into skips makes them pass silently. Reviewers caught this in both halves of spike S2.
- 2026-12-21, WP-0.S6: WebKitGTK 2.54.3 ignores unprefixed `user-select: none`; a title bar also needs `-webkit-user-select: none` (WP-3.1 Angular CSS too), and screenshot double-clicks must land on the title text, not on empty bar space, or the defect stays hidden.
- 2026-12-21, WP-0.S6: KWin draws a fullscreen backdrop window above later windows; a shadow positive control needs a maximized backdrop.
- 2026-12-21, WP-0.S6: for a real style check of spike code, run the gate with a scratch copy of `tools/style-gate/configuration.json` without the `spikes/**` exclusion (pinned wheels in the scratchpad); the gate's "N files checked" counts excluded files. Spike briefs should ask for this run; it would have saved three review rounds of naming fixes.
- 2026-12-21, WP-0.S6: without `tree_sitter` installed, `style_gate.py` crashes (exit 1) instead of exiting 3, and the post-tool-use hook treats exit 1 as non-blocking, so local edits pass unchecked (FU-39). CI installs the requirements and is not affected.
