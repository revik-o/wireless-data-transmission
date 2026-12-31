# WP-0.FU146 reviews

## Engineer report, 2026-12-31: hang not reproduced, cause unknown

- API 19, private emulators, `am instrument`: 240 of 240 loops of the smoke class and 20 full suites of the unmodified code (7 new devices, 13 snapshot reloads), 101 of 101 each. No hang.
- The lead of the orchestrator is refuted: `ActivityScenario.launch`, `onActivity` and `close` call the unbounded `waitForIdleSync()` themselves, so the passing tests made it too. The evidence of run 52931585677 shows only that the test never returned.
- Limit: every JUnit 4 test ends after 120 s with the stacks of all threads, through a `runnerBuilder` in the androidTest manifest, `core/*` classes included. Not covered: `@BeforeClass`, `@ClassRule`, other `@RunWith` runners (none in use). It extends the internal `AndroidJUnit4ClassRunner` of AndroidX.
- Workflow: logcat of the whole run, 25 minutes for the test step, on failure or cancel `kill -3`, `/data/anr`, `dumpsys activity` and `window`, all uploaded. On a fresh API 19 device `/data/anr/traces.txt` must exist with mode 0666 first; the step creates it.
- Planted hangs: two tests failed at 120 s with stacks, the other 101 passed. Main thread blocked for good (20 s limit in the copy): the run still ended.
- Results: legacy API 19 101 of 101 in 5 runs; modern API 37 90 of 90; `test lint detektMain detektTest ktlintCheck animalsnifferMain` green; style gate clean.
- Not verified: Gradle `connected*`, the step limit and the logcat line in CI; the traces of API 37 (the local image refuses `adb root`).
- Cost: about 1.3 GB of new virtual-device entries; the cache stood at 10.28 GB.
- The host: another user took the seat at 12:02, and `/dev/kvm` access moved with it; new emulators cannot start for `oleg-dev-2` until it returns.
