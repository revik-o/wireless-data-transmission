# Reviews: WP-0.FU60, Flaky API 19 instrumented tests (activity destroy about 46 s)

## wdt-code-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. Blocking: none.
Cause verified from the logs: `fu60-smoke1.logcat` shows "Unable to instantiate activity ...InstrumentationActivityInvoker$EmptyActivity: ClassNotFoundException" in the test process `com.revik_o.wdt.test`. That process loads only the primary dex of the test APK and installs no MultiDex, so the system waited about 45 s of pause, starting-window and destroy timeouts.
Fix verified: the legacy flavor's `multiDexKeepProguard` feeds the androidTest main-dex list. That list now holds the Bootstrap, Empty and EmptyFloating invoker activities, while the app's own main-dex list is unchanged (release builds are unaffected).
Results: 3 consecutive full legacy runs OK (17 tests each, 3.3 to 3.6 s); API 37 OK (6 tests); the new regression test failed at 45.8 s without the fix.
Non-blocking:
- The 5 s wall-clock limit has a 7x margin over the observed 0.7 s.
- The `LegacyBundledFontsTest` hang seen in WP-0.6c is covered only by the three green runs: the font test uses ActivityScenario, which probably explains it, but this is not proven. Watch item: report it with traces if it recurs.
- The test name repeats the 5 s value of its constant.
