# WP-0.FU146: an instrumented test on API 19 hangs until the job limit

- Owner agent: wdt-android-engineer
- Lane: E (lanes A and B idle), because the evidence part touches a workflow
- Path scope: `android/app/src/androidTest/`, `android/app/src/androidTestLegacy/`, `android/app/src/androidTestModern/`, `android/app/src/main/` and `android/ui-legacy/src/main/` only for a proven cause there, `android/app/build.gradle.kts` and `android/build-logic/` only for a test timeout, `.github/workflows/android-emulator.yml` only for the evidence at a hang
- Tags: none
- Size: at most 300 changed lines

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit.

## Problem

Run 52931585677 (accc963): on API 19, `LegacyLauncherSmokeTest.renderedSessionStatusFollowsTheReportedStatusOnThisDevice` hung for 3,440 s until the job limit of 60 minutes; 20 of 101 tests had run, the three other tests of the class had passed in under 1.1 s each. The same code was green on a712455. `LegacyBundledFontsTest` hung once in WP-0.6c; WP-0.FU60 fixed a wait of 45 s with a different cause (`reviews/WP-0.FU60.md`) and left that hang as a watch item. CI kept no logcat and no thread dump, so there is no evidence of where it stood. Kept: `~/.cache/wdt-ci-evidence/52931585677/` (emulator log, test XML, job log). In that run the virtual device had just been created and then booted from its new snapshot; the green runs restored an older one.

## Scope

1. Cause first. Read the test, `ActivityScenario` and Espresso behaviour on API 19, and what the test waits for without a limit. Reproduce on a private emulator with a loop of this class, then of the full legacy suite, also with a freshly made snapshot. When it hangs: logcat, `kill -3` of the test and the app process for `/data/anr/traces.txt`, `dumpsys activity`, `dumpsys window`.
2. Fix the cause when it is found. If at least 200 loops of the class and 20 full suites show no hang, say so plainly; do not present a guess as the cause, and do not hide it behind a retry.
3. In every case: a limit for each instrumented test, well under the job limit, that fails with the stacks of all threads (for example the `timeout_msec` argument of the AndroidX runner, or a rule; check that it works on API 19 and that it breaks no test that needs the main thread). The measured crypto and vector tests take up to 10 s on CI.
4. In every case: the emulator job keeps a logcat for the whole run and, after a failure or a cancel, `/data/anr/traces.txt`, in the artifact it uploads already. A separate limit for the test step ends well before the job limit, so that the steps after it still run.
5. The virtual-device key contains a hash of the workflow file: say what this change costs in new cache entries.

## Rules

- Never the owner's ADB server on 5037, never the owner's emulator or display: private ports, headless, own `ANDROID_AVD_HOME` under `~/.cache/wdt-fu146`. See LESSONS_LEARNED.md for emulators and ADB.
- No rerun until green, no `@Ignore`, no retry rule, no `Thread.sleep`.
- No `${{ }}` inside `run`.

## Acceptance

- A planted hang (a test that waits forever, in the copy) fails within its limit on API 19 with the stacks of all threads, and the rest of the suite still runs.
- Full legacy suite on API 19 and modern suite on API 37, with numbers; `./gradlew test lint detektMain detektTest ktlintCheck`; style gate.
- Report under 30 lines: evidence, cause or an honest "not reproduced" with the counts, fix, planted hang, commands with results, CHANGED PATHS.
