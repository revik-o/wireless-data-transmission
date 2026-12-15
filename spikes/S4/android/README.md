# Spike S4, Android half: calls feasibility on API 19, 26 and 37

Own Gradle project, not part of `android/`. Same Gradle 9.8.1 wrapper, Kotlin 2.5.0, AGP 9.5.3 and AndroidX test pins as `spikes/S1/android/`. minSdk 19, targetSdk and compileSdk 37 (37.1). No multidex is needed. Set `sdk.dir` in `local.properties` (ignored by git).

## What it contains

| Part | Purpose |
|---|---|
| `app/src/main` | Observers for `PhoneStateListener`, `TelephonyCallback` (API 31+) and the `ACTION_PHONE_STATE_CHANGED` broadcast; `CallObserverService`, a foreground service (`connectedDevice`) that hosts them; `TelecomCommands` (accept, end, silence); `CallerNameLookup` (`PhoneLookup`); `SmsReplySender`; a blank `ForegroundProbeActivity` |
| flavors `bare`, `phonestate`, `full` | Manifest permission sets. `bare` declares no telephony, contacts or SMS permission. `phonestate` declares `READ_PHONE_STATE` only. `full` declares `READ_PHONE_STATE`, `READ_CALL_LOG`, `READ_CONTACTS`, `ANSWER_PHONE_CALLS`, `SEND_SMS` and `WRITE_CONTACTS` (only to insert the test contact; see the limits below). API 19 grants permissions at install, so the permission steps there are different flavors. |
| `app/src/androidTest` | One test package per permission phase: `nopermission`, `phonestate`, `calllog`, `contacts`, `answer`, `sms`. Each test first asserts which permissions it runs with. A JUnit rule (`CallScenarioRule`) cancels any call before and after each test. Waits for an expected state poll with a deadline; a fixed wait is used only where the test proves that nothing happens (the `nopermission` phase, refused commands, and the settle time after a registration or a call reset). Expected values are pinned for API 19, 26 and 37 (`MeasuredOnApiLevels`) and a test fails on any other level. |
| `scripts/run-phases.sh` | Builds, then runs the phases in order on the emulator named by `ANDROID_SERIAL`. API 23 and later: installs `full` and grants permissions between the phases. API 19: installs `bare`, `phonestate` and `full` in turn. Writes `results/api<level>/<phase>.txt` and `sms-radio-log.txt`. Builds with `--no-daemon`. An `EXIT` trap, also run on Ctrl-C and `kill`, cancels the simulated call and force-stops the app and the test package. |
| `scripts/run-background-check.sh` | No instrumentation: starts the service from the activity, sends the activity to the background with the home key, simulates a call, waits for the service log lines, then asserts the states of the listener (and of the callback on API 31+), that the launcher is the resumed activity and that the service is a foreground service. Same cleanup trap. Writes `results/api<level>/background-check.txt`. |
| `results/` | The captured output of the last run on each level |

The tests drive the call with the emulator console. The device connects to `10.0.2.2:<console port>` and authenticates with the token in `~/.emulator_console_auth_token`; the scripts pass both as instrumentation arguments (`consolePort`, `consoleToken`). On API 37 the test harness needs the runtime permission `ACCESS_LOCAL_NETWORK` for that socket (the script grants it). It has nothing to do with calls. `adb emu gsm list` prints only `OK` on these emulators, so call state is checked through the observed states.

## Emulators

| API | System image | AVD |
|---|---|---|
| 19 | `system-images;android-19;default;x86` | `WDT_API_19` (existing) |
| 26 | `system-images;android-26;default;x86_64` (AOSP image, installed into `~/Android/Sdk`) | `WDT_API_26`, created with `avdmanager create avd -n WDT_API_26 -k "system-images;android-26;default;x86_64" -d pixel` |
| 37 | `system-images;android-37.0;google_apis_playstore;x86_64` | `Medium_Phone_API_37.0` (existing) |

## Commands

All commands run in `spikes/S4/android/`. One emulator at a time.

    $ANDROID_HOME/emulator/emulator -avd WDT_API_26 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect
    ANDROID_SERIAL=emulator-5554 ./scripts/run-phases.sh
    ANDROID_SERIAL=emulator-5554 ./scripts/run-background-check.sh
    adb -s emulator-5554 emu kill
    ./gradlew --stop

The six phases hold 12 tests (2, 2, 1, 2, 4, 1). Run `run-phases.sh` before `run-background-check.sh`: the second script uses the `full` flavor with all permissions that the first one leaves installed.

## Results (all phases pass on all three levels)

Permission needed per capability, as measured. "listener" is `PhoneStateListener`, "callback" is `TelephonyCallback`, "broadcast" is `ACTION_PHONE_STATE_CHANGED`. "Empty" means the empty string, "null" means no extra. The two differ on the same call: on API 37 the listener delivers an empty string and the broadcast delivers no extra; the tests assert the difference.

### Call state and number

| Case | API 19 | API 26 | API 37 |
|---|---|---|---|
| No permission, listener | `SecurityException` at registration (needs `READ_PHONE_STATE`) | works, states only, empty number | `SecurityException` at registration |
| No permission, callback | n/a | n/a | `SecurityException` at registration |
| No permission, broadcast | registers, delivers nothing | registers, delivers nothing | registers, delivers nothing |
| `READ_PHONE_STATE` only, listener | state and number at RINGING, empty number at OFFHOOK and IDLE | state and number in all states | state, empty number |
| `READ_PHONE_STATE` only, broadcast | state, number at RINGING only | state and number | state, null number |
| `READ_PHONE_STATE` only, callback | n/a | n/a | state only |
| plus `READ_CALL_LOG`, listener | same as above | same as above | state and number in all states |
| plus `READ_CALL_LOG`, broadcast | same as above | same as above | two broadcasts per change: one without number, one with number |
| plus `READ_CALL_LOG`, callback | n/a | n/a | state only |

The callback never carries a number because its interface has none: `TelephonyCallback.CallStateListener` declares only `onCallStateChanged(int)` (checked with `javap` on the API 37.1 `android.jar`), whereas `PhoneStateListener.onCallStateChanged(int, String)` has the number. The observer code records `null` for the callback, so the test shows the signature, not a measurement. `PhoneStateListener` is `deprecated="31"` in `api-versions.xml` and still delivers the number on 37.

### Commands and services

| Capability | API 19 | API 26 | API 37 |
|---|---|---|---|
| Caller name and photo, `PhoneLookup` with `READ_CONTACTS` | works (name, 775 byte thumbnail) | works (341 bytes) | works (815 bytes); no restriction seen on display name or thumbnail; without the permission `SecurityException` |
| Answer, `acceptRingingCall()` with `ANSWER_PHONE_CALLS` | no public API (`TelecomManager` is API 21, the method API 26): not available, call stays ringing | works, call goes OFFHOOK; without the permission `SecurityException` | works, call goes OFFHOOK; deprecated since API 29 in `api-versions.xml`, still honoured; without the permission `SecurityException` |
| Decline a ringing call, `endCall()` with `ANSWER_PHONE_CALLS` | no public API (method is API 28) | no public API (method is API 28) | works, returns `true`, state goes IDLE; deprecated since API 29, still honoured |
| End an active call, `endCall()` | no public API | no public API | works, returns `true`, state goes IDLE; deprecated since API 29, still honoured |
| Silence ringer, `silenceRinger()` (API 23, not deprecated) | no public API | `SecurityException`: needs `MODIFY_PHONE_STATE` (signature permission) | `SecurityException`: needs `MODIFY_PHONE_STATE`; the call keeps ringing |
| SMS, `sendTextMessage` with `SEND_SMS` | sent report `RESULT_OK`, radio log `SEND_SMS` success | same | same, radio log `SMS Outgoing Status = Success`; without the permission `SecurityException` |
| Observer in a foreground service, activity in the background | works (headless check) | works | works (`connectedDevice` type, `types=0x10`, `CHANGE_WIFI_MULTICAST_STATE` declared); listener and callback both saw the whole call |

## Proposed matrix for docs/features/CALLS.md

Replaces the table "Capability matrix (to be confirmed by WP-0.S4)", in its column layout. "M" marks a level measured by this spike on an emulator (API 19, 26 and 37, with the logs in `results/`). "D" marks a level taken from the platform documentation and `api-versions.xml` and not run. The Linux row is not part of this spike and stays as it is.

| Capability | Android 4.4-7.1 (API 19-25) | 8.0-8.1 (26-27) | 9 (28) | 10-17 (29-37) |
|---|---|---|---|---|
| Show incoming call with number | yes, `READ_PHONE_STATE`; without it the registration fails (M 19). The number is only present at RINGING (M 19). API 21-25: D | yes, `READ_PHONE_STATE` (M 26). Without it the state arrives but not the number (M 26) | `READ_PHONE_STATE` + `READ_CALL_LOG` (D) | `READ_PHONE_STATE` + `READ_CALL_LOG`, from the deprecated `PhoneStateListener` or the broadcast (M 37). `TelephonyCallback` has no number. API 29-36: D |
| Caller name and photo | yes, `READ_CONTACTS` (M 19) | yes (M 26) | yes (D) | yes (M 37): no restriction on `PhoneLookup` display name or photo thumbnail. API 29-36: D |
| Answer through WDT command | no public API (M 19) | yes, `acceptRingingCall` with `ANSWER_PHONE_CALLS` (M 26) | yes (D) | yes, deprecated since API 29 and still honoured (M 37). API 29-36: D |
| Decline or end through WDT command | no public API (M 19) | no public API (M 26; the method is API 28) | yes, `endCall` with `ANSWER_PHONE_CALLS` (D) | yes, ringing and active calls, deprecated since API 29 and still honoured (M 37). API 29-36: D |
| Silence ringer | no public API (M 19) | no: `SecurityException`, needs `MODIFY_PHONE_STATE` (M 26) | no (D, same permission) | no: `SecurityException`, needs `MODIFY_PHONE_STATE`, which only the default dialer or the system holds (M 37) |
| Reply by SMS | yes, `SEND_SMS` (M 19) | yes (M 26) | yes (D) | yes (M 37). Delivery to a recipient is not shown here, see H3 |
| Observer runs in the receiver foreground service with the app in the background | yes (M 19) | yes (M 26) | yes (D) | yes, `connectedDevice` type (M 37). API 29-36: D |
| Audio on Linux computer through HFP | unchanged | unchanged | unchanged | unchanged |

Corrections to the current text of CALLS.md and `ANDROID_PLATFORM_MATRIX.md`:

1. "Observer: `TelephonyCallback` on API 31+" is not enough. The callback gives the state only, because `CallStateListener.onCallStateChanged(int)` has no number. For the number on API 31+ the service also needs the deprecated `PhoneStateListener` or the `ACTION_PHONE_STATE_CHANGED` broadcast, with `READ_CALL_LOG`. Both still work on API 37 with targetSdk 37. WP-6.1 must treat their removal as a risk.
2. "Silence ringer: verify" becomes "unsupported for an app that is not the default dialer" on 26 and 37 (`MODIFY_PHONE_STATE`), and no public API on 19. The computer UI hides the action and the phone answers `callCommandResult` with `unsupported`.
3. API 19: the number is delivered only at RINGING (listener and broadcast). Later states carry an empty or null number, so the service must keep the number from the RINGING event.
4. API 37: with `READ_CALL_LOG` the broadcast arrives twice for every state change, once without and once with the number. De-duplicate by state.
5. Registration needs `READ_PHONE_STATE` on API 19 and 37 (`SecurityException`), but not on API 26, where the listener works without it and delivers states with an empty number. The "capability reporting" code must handle both.
6. Deprecation: `acceptRingingCall` is deprecated since API 29 (`api-versions.xml`, `since="26" deprecated="29"`), `endCall` too (`since="28" deprecated="29"`), and `silenceRinger` is not deprecated. `ANDROID_PLATFORM_MATRIX.md` already says "since API 29" for answer and for decline; CALLS.md says only "deprecated API" and should say "since API 29". The calls still work on API 37.
7. "Verify API 37 contacts restrictions": none seen for `PhoneLookup` name and photo thumbnail with `READ_CONTACTS`.
8. SMS arrival at a recipient is not verified on a single emulator. It moves to checkpoint H3 with a real phone.

## Limits of this spike

- Under instrumentation, API 19 keeps the process at importance `FOREGROUND` even after the home key, so the instrumented background test expects that value there. `run-background-check.sh` runs without instrumentation and is the evidence for all three levels. The script does not print `mFocusedActivity`: on API 19 it names the last app activity that had focus, not the one in front. The resumed activity line (`mResumedActivity`, or `topResumedActivity` on API 29 and later) must name the launcher, and the script asserts that.
- The test fixture contact needs `WRITE_CONTACTS`, and runtime permissions cannot be revoked inside the test (revoking kills the instrumented process). So the `contacts`, `answer` and `sms` phases hold `WRITE_CONTACTS` as well as `READ_CONTACTS`. The refusal without `READ_CONTACTS` is shown by the `nopermission` phase, where neither is held. A phase with `WRITE_CONTACTS` and no `READ_CONTACTS` was not run.
- API 28 to 30 and 31 to 36 were not run. Statements about those levels come from the platform documentation.
- SMS arrival at a recipient is not shown (a message to the emulator's own number is not looped back, and only one emulator runs at a time). Evidence is the `RESULT_OK` sent report and the radio log lines.
- Fixed sleeps that remain: `sleep 2` in `run-background-check.sh` after the hang up (lets the service write the IDLE line before the log is read; the script then asserts every state), `sleep 0.5` and `sleep 1` in its polling loops, and the fixed windows in the tests named in the first table (`NEGATIVE_WINDOW_MILLISECONDS` proves that nothing happens, `SETTLE_MILLISECONDS` and `IDLE_SETTLE_MILLISECONDS` let a registration or a call reset finish). Each is bounded and none replaces an assertion.
- The console token travels in the `am instrument` arguments, so it is visible in the process list of the workstation while a phase runs. Acceptable for a local emulator console; do not reuse the scripts against a shared host.
- `TelephonyCallbackObserver` uses `@TargetApi`, not `@RequiresApi`, to avoid the `androidx.annotation` dependency in a spike. The production module should use `@RequiresApi`.
