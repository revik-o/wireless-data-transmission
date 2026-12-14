# Reviews for WP-0.S4a

## Engineer report, round 0 (summary)

- Gradle project `spikes/S4/android/` with flavors `bare`, `phonestate`, `full`, phase script `scripts/run-phases.sh`, background script `scripts/run-background-check.sh`, captured logs in `results/api19`, `results/api26`, `results/api37`.
- All six phases pass on API 19, 26 and 37 (13 tests per level); the foreground-service observer sees RINGING, OFFHOOK and IDLE with the activity in the background on all three.
- Matrix changes: `TelephonyCallback` on API 31+ carries no number (the deprecated listener or broadcast does, with `READ_CALL_LOG`); `silenceRinger()` needs `MODIFY_PHONE_STATE` and is unsupported for a non-default dialer; `acceptRingingCall()` and `endCall()` still work on API 37; API 19 delivers the number only at RINGING; API 37 sends the broadcast twice.
- New AVD `WDT_API_26` (system image `android-26;default;x86_64`).
- Open: silence ringer alternatives; dependence on deprecated APIs for the number on API 31+; API 28 to 36 not measured; console token passed as an instrumentation argument.

## wdt-code-reviewer, round 1

Pending.
