# Reviews for WP-0.S4a

## Engineer report, round 0 (summary)

- Gradle project `spikes/S4/android/` with flavors `bare`, `phonestate`, `full`, phase script `scripts/run-phases.sh`, background script `scripts/run-background-check.sh`, captured logs in `results/api19`, `results/api26`, `results/api37`.
- All six phases pass on API 19, 26 and 37 (13 tests per level); the foreground-service observer sees RINGING, OFFHOOK and IDLE with the activity in the background on all three.
- Matrix changes: `TelephonyCallback` on API 31+ carries no number (the deprecated listener or broadcast does, with `READ_CALL_LOG`); `silenceRinger()` needs `MODIFY_PHONE_STATE` and is unsupported for a non-default dialer; `acceptRingingCall()` and `endCall()` still work on API 37; API 19 delivers the number only at RINGING; API 37 sends the broadcast twice.
- New AVD `WDT_API_26` (system image `android-26;default;x86_64`).
- Open: silence ringer alternatives; dependence on deprecated APIs for the number on API 31+; API 28 to 36 not measured; console token passed as an instrumentation argument.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. `README.md:72`: no proposed matrix for `docs/features/CALLS.md` in the file (brief acceptance 3). Add it in the CALLS.md column layout, measured and documented levels marked apart, with a corrections list (`TelephonyCallback` without number, silence ringer refused, API 19 number only at RINGING, API 37 double broadcast, `READ_PHONE_STATE` needed for registration on 19 and 37 but not 26).
2. `scripts/run-background-check.sh:101-119`, `scripts/run-phases.sh:20,49`: no cleanup trap; a failure leaves a live call, the service running and a Gradle daemon. Trap EXIT INT TERM cancelling the call and force-stopping the app; `--no-daemon` or stop in the trap.

Non-blocking:
- `TelephonyCallbackObserver.kt:20` hard-codes a null number, so the assertion cannot fail on it; cite the `onCallStateChanged(int)` signature as the evidence.
- Null versus empty number backed by logs only (`ObservationQueries.kt:18` uses `orEmpty()`).
- Deprecation: "deprecated since API 29" per `api-versions.xml`; line 62 omits it for `endCall`.
- Contacts phase holds `WRITE_CONTACTS` too; revoke it after the fixture insert or note it.
- `CallLifecycle.kt:9-16` ignores wait results and reads the skip count after `cancel()`.
- Fixed sleeps in `AnswerEndSilenceTest.kt:110`, `CallLogNumberTest.kt:38`, `run-background-check.sh:104-117`.
- `CallObserverHost.kt:20`: unnamed lambda parameter in `.also { ... }`.
- Background script asserts only listener states; also assert `TELEPHONY_CALLBACK` on 37 and the resumed launcher; explain `mFocusedActivity` on API 19.
- Console token visible in process lists through `am instrument -e` (low risk, local emulator).
- Test count is 12 per level, not 13.
- Small DRY and annotation items (`REGISTERED` constant, `"registered"` literal, import order, `@RequiresApi`).
- SMS arrival not shown on one emulator; moved to checkpoint H3 (orchestrator accepts this deviation).

Spot-checks confirmed: API 37 number via the deprecated listener with and without `READ_CALL_LOG`; `silenceRinger` refused with `MODIFY_PHONE_STATE`; `endCall` on API 37 for ringing and active calls; background observer importance; one emulator at a time (AVD timestamps); no token in any file; git hygiene; build without warnings.

## Engineer report, round 1 fixes (summary, 2026-12-15)

A fresh engineer found almost every round 1 finding already fixed by the cut-off session. This session sorted the imports in `TelephonyCallbackObserver.kt` and added a README note explaining the fixed sleeps. `sh -n` passes on both scripts, `assembleFullDebug assembleFullDebugAndroidTest` passes, and the style gate is clean (79 files). The emulator phases were not rerun because measured behavior did not change.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

Blocking: none. Blocking 1 is resolved: the matrix at README.md:70-93 uses the CALLS.md columns with M and D marks, followed by eight corrections. Blocking 2 is resolved: the EXIT trap at run-phases.sh:18-26 and run-background-check.sh:14-21, with INT and TERM exiting 130 and 143, Gradle with `--no-daemon`. All non-blocking items are fixed. The reviewer ran the background script's new assertions against the stored results for API 19, 26 and 37, and all pass.

Non-blocking: README.md:76-83 marks API 21-25 as D only in the "Show incoming call" row; other rows give "(M 19)" and "(M 26)" without saying that 21-25 and 27 come from the docs. Add a note when the table moves into CALLS.md.
