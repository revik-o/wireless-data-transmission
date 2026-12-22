# WP-0.FU60: Flaky API 19 instrumented tests (activity destroy takes about 46 s)

- Owner agent: wdt-android-engineer
- Lane: A android
- Path scope: `android/` (expected: `android/app/src/androidTestLegacy/`, possibly `android/app/src/main/`, `android/ui-legacy/`, `android/presentation/`)
- Tags: reliability
- Depends on: WP-0.6c, committed
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

The legacy instrumented suite passes reliably on a headless API 19 emulator. Today it fails at random in two places:

- `LegacyLauncherSmokeTest`: each `ActivityScenario.close` takes about 46 s to destroy the launcher activity, against a 45 s limit, so one of its 3 tests fails at random. A build from before WP-0.6a shows the same 46 s destroy (WP-0.6a report).
- `LegacyBundledFontsTest`: hung headless on API 19 in the WP-0.6c run, although it passed 5 of 5 in the WP-0.6a round 2 run.

A flaky test is a bug (CLAUDE.md). Find out why destroying the activity takes about 46 s on API 19 and fix the cause. Do not raise the limit or add retries.

## Hypotheses to check first (do not assume)

- Something keeps the main thread or the activity alive until a timeout of about 45 s: a Flow collector not cancelled with the lifecycle, a blocking call in `onDestroy` or `onStop`, a service bind or unbind, or the event stream (`LegacyEventStreamTest` exists).
- Espresso or ActivityScenario idling waiting for an animation, a `Handler` message or a looper that never idles, such as a repeating `postDelayed`, a progress spinner or a blinking cursor.
- The emulator itself: compare with `am start -W` followed by `am force-stop`, and a plain `finish()` timed by `adb logcat` `ActivityManager` lines.

## Acceptance criteria

1. The root cause is named, with evidence: logcat excerpts, timings, or a thread dump (`kill -3` on the app process) taken during the stall.
2. The fix removes the cause. The destroy time on API 19 drops to well under 5 s, measured and reported.
3. The full `connectedLegacyDebugAndroidTest` suite passes 3 runs in a row on your own fresh API 19 AVD. Report the per-run results. This is a confirmation, not a rerun-until-green: any failure stops the WP and gets reported with its traces.
4. API 37 modern instrumented tests still pass on your own fresh API 37 AVD.
5. The Android gate commands and the style gate pass.

## Notes from the orchestrator

- Use your own AVDs with a separate AVD folder and your own adb and emulator ports. Never use the owner's AVDs or his adb on port 5037.
  - Gradle connected tests ignore a private adb port (WP-0.6c finding). Install the APKs and run `am instrument -w` through your own adb server.
  - Put the AVDs under the scratchpad. Auto mode may block deleting them afterwards; report that if it happens and do not work around it.
- Keep the traces of every failure.
- Report under 25 lines: cause, evidence, fix, CHANGED PATHS, commands with results.
