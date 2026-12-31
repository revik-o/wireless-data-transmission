# WP-0.FU146 reviews

## Engineer report, 2026-12-31: hang not reproduced, cause unknown

- API 19, private emulators, `am instrument`: 240 of 240 loops of the smoke class and 20 full suites of the unmodified code (7 new devices, 13 snapshot reloads), 101 of 101 each. No hang.
- The lead of the orchestrator is not supported: `ActivityScenario.launch`, `onActivity` and `close` call the unbounded `waitForIdleSync()` themselves, so the passing tests made it too, though none of them waited for idle after reporting `Connecting`. Where the test stood is unknown. (Wording corrected after the review.) The evidence of run 52931585677 shows only that the test never returned.
- Limit: every JUnit 4 test ends after 120 s with the stacks of all threads, through a `runnerBuilder` in the androidTest manifest, `core/*` classes included. Not covered: `@BeforeClass`, `@ClassRule`, other `@RunWith` runners (none in use). It extends the internal `AndroidJUnit4ClassRunner` of AndroidX.
- Workflow: logcat of the whole run, 25 minutes for the test step, on failure or cancel `kill -3`, `/data/anr`, `dumpsys activity` and `window`, all uploaded. On a fresh API 19 device `/data/anr/traces.txt` must exist with mode 0666 first; the step creates it.
- Planted hangs: two tests failed at 120 s with stacks, the other 101 passed. Main thread blocked for good (20 s limit in the copy): the run still ended.
- Results: legacy API 19 101 of 101 in 5 runs; modern API 37 90 of 90; `test lint detektMain detektTest ktlintCheck animalsnifferMain` green; style gate clean.
- Not verified: Gradle `connected*`, the step limit and the logcat line in CI; the traces of API 37 (the local image refuses `adb root`).
- Cost: about 1.3 GB of new virtual-device entries; the cache stood at 10.28 GB.
- The host: another user took the seat at 12:02, and `/dev/kvm` access moved with it; new emulators cannot start for `oleg-dev-2` until it returns.
- Changed paths: `.github/workflows/android-emulator.yml`; in `android/app/src/androidTest/`: `AndroidManifest.xml` and `kotlin/com/revik/wdt/app/{TimeLimitedClassRunner,TimeLimitedRunnerBuilder,TimeLimitedStatement}.kt`.

## Code review (sonnet), round 1, 2026-12-31: REQUEST_CHANGES

K = `android/app/src/androidTest/kotlin/com/revik/wdt/app`.

Blocking:

- C1 `K/TimeLimitedRunnerBuilder.kt:11`, `K/TimeLimitedStatement.kt:15`: no committed test (CLAUDE.md rule 8); if registration or class selection breaks, the limit disappears unnoticed. Add androidTest cases: a latch never counted down under a small limit fails with the test name and "Thread main"; `AssertionError` and `AssumptionViolatedException` arrive unchanged; an ordinary test sees `Thread.currentThread().name` equal to its display name (proves the limit is applied). No sleeps; on both flavors, in CI if KVM is still gone.
- C2 `K/TimeLimitedStatement.kt:9-13`: three fields, built positionally (CLAUDE.md rule 6): `builder().testStatement(..).testName(..).limitMilliseconds(..).build()`, used in `TimeLimitedClassRunner.kt:17`.

Non-blocking:

- C3 `K/TimeLimitedStatement.kt:30`: the timed-out thread survives (`waitForIdleSync` swallows the interrupt): `finally` and `@After` are skipped or run later beside other tests, for example the session status stays `Connecting` and a later smoke test fails. Recorded here: only the first timeout of a run is reliable.
- C4 `K/TimeLimitedRunnerBuilder.kt:21-23`: a reflection error silently gives a class with no limit: `Log.w` with the failure in `onFailure`.
- C5 `.github/workflows/android-emulator.yml:178-199`: with a dead guest, 8 or more calls of 30 s and 10 s exceed the 4 minutes; on cancel GitHub gives about 5 minutes to all remaining steps, so the upload could be lost: timeout 20 for each call, `timeout-minutes` 3.
- C6 `.github/workflows/android-emulator.yml:174`: not verified whether Gradle removes the app at the 25-minute step limit before `kill -3`. After an ordinary test failure the app is already uninstalled, so only `system_server` is dumped.

Fix pass 1: C1, C2, C4, C5; C3 and C6 are recorded limits.

## Engineer report, fix pass 1, 2026-12-31

- C1: 5 tests in the shared androidTest set (`TimeLimitedStatementTest`, `UnannotatedClassTimeLimitTest`): latch never released, both exception types unchanged, thread name for an annotated and an unannotated class. Planted: a wrong builder name in the manifest stops the whole run; without the manifest entry 2 of 5 fail.
- C2: builder. C4: `Log.w` with the failure. C5: 20 s for each call, 3 minutes for the step; worst case with a dead guest about 170 s of 180 s. C6: not settled, no AGP or Gradle sources at hand.
- Private emulators: API 19 106 of 106, API 37 95 of 95. `test lint detektMain detektTest ktlintCheck` and both androidTest builds green.

## Code review (sonnet), round 2, 2026-12-31: APPROVED

C1, C2, C4 and C5 confirmed; no defect from the fix pass. Accepted limit: after a cancel, if the emulator also ignores `kill` for 120 s, the 5 minutes that GitHub gives run out and the upload is lost.
