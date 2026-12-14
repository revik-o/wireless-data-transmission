# WP-0.S4a: Spike S4, Android calls feasibility on API 19, 26 and 37

- Owner agent: wdt-android-engineer
- Lane: A android
- Path scope: `spikes/S4/android/` (its own Gradle project, not part of `android/`)
- Tags: none (spike; the permission findings feed the later security review of WP-6.1)
- Depends on: WP-0.3 (committed)
- Size estimate: S to M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

Confirm or correct the Android columns of the capability matrix in `docs/features/CALLS.md`. On real emulators, find out what a non-default-dialer app can observe and do with an incoming call on API 19, 26 and 37. The answer is a table per capability and API level, backed by instrumented tests and logs.

## Scope

- A minimal test app in `spikes/S4/android/` with minSdk 19 and targetSdk 37, using Views or no UI, plus instrumented tests and an `adb`-driven script.
- Simulate calls on the emulator with `adb emu gsm call <number>`, `adb emu gsm accept <number>` and `adb emu gsm cancel <number>`.
- Check each of these on API 19, API 26 and API 37:
  1. **Call state observed**, without and with `READ_PHONE_STATE`:
     - `PhoneStateListener` on API 19 to 30;
     - `TelephonyCallback` on API 31 and up;
     - whether the observer works from a foreground service with the app in the background, the way the receiver service will run.
  2. **Incoming number delivered:** with `READ_PHONE_STATE` alone, and with `READ_CALL_LOG` added on API 28 and up.
  3. **Caller name** from `ContactsContract.PhoneLookup` with `READ_CONTACTS`. Insert a test contact for the number. On API 37, check for any new contacts restriction.
  4. **Answer:** `TelecomManager.acceptRingingCall()` with `ANSWER_PHONE_CALLS` on API 26 and up, and whether it is deprecated or still works on API 37. On API 19, record that there is no public API.
  5. **Decline or end:** `TelecomManager.endCall()` on API 28 and up, and whether it works on API 37.
  6. **Silence the ringer:** `TelecomManager.silenceRinger()` on API 23 and up, and what needs which permission.
  7. **SMS reply:** `SmsManager.sendTextMessage` with `SEND_SMS`. On the emulator, check that the message arrives through `adb emu` or the emulator console log.
  8. The exact permission prompts and failure modes on each level: `SecurityException`, silent no-op, or deprecation that is still honoured.
- **AVDs:** `WDT_API_19` and `Medium_Phone_API_37.0` exist. Create an API 26 x86 or x86_64 AVD in `~/.android` with the system image installed into `~/Android/Sdk`, the same way Q-30 allowed for API 19. Record the image and AVD names.
- **Report:** `spikes/S4/android/README.md` with the commands, plus proposed text: a filled Android capability matrix for `docs/features/CALLS.md`.

## Out of scope

- Linux PipeWire telephony and Windows hands-free. The researcher does WP-0.S4b, and lane B does the Rust part later.
- Production modules and `docs/`. Propose any text in the report.

## Inputs to read

- `docs/features/CALLS.md`
- `docs/architecture/ANDROID_PLATFORM_MATRIX.md`
- `docs/architecture/DECISIONS.md` D-29, D-45 (Play deferred, point 10)
- `docs/research/VERSION_BASELINE.md`
- `spikes/README.md`
- `docs/knowledge/LESSONS_LEARNED.md`

## Acceptance criteria

1. Every cell of the Android columns of the matrix has a result per API level (19, 26, 37): works, works with permission X, unsupported, or deprecated but works. Each result is backed by a passing instrumented test or a captured log.
2. The observer works from a foreground service while the app is in the background, on all three levels, or the report says where it does not.
3. The proposed matrix text for `docs/features/CALLS.md` notes any correction to the current table.

## Required tests

- Instrumented tests per capability, driven by the `adb emu gsm` script. Run one emulator at a time with `ANDROID_SERIAL`.
- Reliability: none.

## Commands to run

- the spike's Gradle commands and the call script, documented in its README

## Notes from the orchestrator

- Spike code is excluded from the style gate, but use full names, no comments, and named lambda parameters, even in spike code. Reviewers check them by hand.
- Use the same Kotlin, AGP and Gradle versions as `android/`, and the same legacy test pins on API 19 (see `spikes/S1/android/` for a working setup).
- Stop the emulators and Gradle daemons you start.
- Report sections: SUMMARY, CHANGED PATHS, COMMANDS RUN with results, MATRIX (proposed), NEW DEPENDENCIES, OPEN QUESTIONS.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
