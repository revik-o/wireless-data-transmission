# Feature: calls on the computer

Owner: `wdt-architect`. Decision D-14. Updated on 2026-12-15 with the results of spike WP-0.S4: the Android half (WP-0.S4a, `spikes/S4/android/README.md`, emulator logs in `spikes/S4/android/results/`) and the Linux and Windows research half (WP-0.S4b, `docs/research/spike-S4-calls.md`). Updated on 2026-12-21 by D-73 (owner request OR-9): several phones on one computer, the "Phone alerts" setting, which settings live on the phone, and Linux hands-free with two phones. The owner confirmed the settings and the in-memory history on 2026-12-22 (Q-56, Q-58). Incoming text messages are in `docs/features/MESSAGES.md`. No design exists yet, see DESIGN_INVENTORY gaps.

## What the user gets

- When the phone rings, every trusted computer with WDT shows the caller: name, number, and photo when available.
- Several phones at once, for example the owner's two: a computer shows the calls of every trusted phone whose "Phone alerts" is on, each labelled with the phone's name. Incoming text messages from the same phones: MESSAGES.md.
- From the computer: answer, decline or end the call, or reply with a text message, as far as the phone's Android version allows (matrix below). Silencing the ringer is not offered: Android allows it only to the default phone app or the system.
- On Linux, with the phone paired over Bluetooth, the conversation itself runs through the computer's microphone and speakers, the way a car kit works.
- On Windows, answering from the computer answers the call on the phone. The audio stays on the phone or on its own headset. The owner accepted this limit (Q-08).

## Why it works this way

Android does not let ordinary apps capture or inject call audio. The only standard way to move call audio to another device is Bluetooth Hands-Free Profile (HFP). Car kits and Microsoft Phone Link use it. So there are two channels:

1. The WDT session (presence connection) carries call events and commands, with rich data such as contact names.
2. Bluetooth HFP carries audio, and also standard answer and hang-up commands. The computer acts as the hands-free unit.

On Windows, v2.0 uses channel 1 only ("remote control only", Q-08): the phone sends call events over the WDT session, the computer sends answer and hang-up commands, and the audio stays on the phone or its headset. This works on every Windows 11 build (the only supported Windows, D-66) and needs no packaging change. Windows does document an API for the hands-free role: `PhoneLineTransportDevice`, available on every Windows 11 build, with `PhoneLine` and `PhoneCall`. It is not used, because:

- it needs the restricted capability `phoneLineTransportManagement` and package identity, which an NSIS or MSI installation does not have; it would need an MSIX or sparse package;
- one app holds the registration of a phone (Phone Link may already hold it), and the Windows privacy setting "Phone calls" must allow it;
- reports from 2026 show unexplained `DeniedBySystem` and `E_ACCESSDENIED` failures on current Windows 11 builds, while one third-party app is reported working on Windows 11 21H2.

The documentation does not say that third-party apps are refused. The API is a possible later feature, behind a real-hardware test on the oldest Windows 11 feature update still in service and on a current Windows 11 build, with an MSIX or sparse package. Nothing on Windows was run in WP-0.S4b (no Windows host); the sources are in `docs/research/spike-S4-calls.md`.

## Capability matrix

Measured by WP-0.S4a on emulators. "M" marks a level that the spike ran (API 19, 26 and 37). "D" marks a level taken from the platform documentation and `api-versions.xml`, not run: API 21 to 25, API 27, API 28 and API 29 to 36. API 20 (Android 4.4W) runs only on watches and is not a target. The Linux audio row is not part of the spike; checkpoint H3 checks it with a real phone.

| Capability | Android 4.4-7.1 (API 19-25) | 8.0-8.1 (26-27) | 9 (28) | 10-17 (29-37) |
|---|---|---|---|---|
| Show incoming call with number | yes, `READ_PHONE_STATE`; without it the registration fails (M 19). The number is only present at RINGING (M 19). API 21-25: D | yes, `READ_PHONE_STATE` (M 26). Without it the state arrives but not the number (M 26). API 27: D | `READ_PHONE_STATE` + `READ_CALL_LOG` (D) | `READ_PHONE_STATE` + `READ_CALL_LOG`, from the deprecated `PhoneStateListener` or the broadcast (M 37). `TelephonyCallback` has no number. API 29-36: D |
| Caller name and photo | yes, `READ_CONTACTS` (M 19). API 21-25: D | yes (M 26). API 27: D | yes (D) | yes (M 37): no restriction on `PhoneLookup` display name or photo thumbnail. API 29-36: D |
| Answer through WDT command | no public API (M 19). API 21-25: D, `TelecomManager` exists from API 21 but `acceptRingingCall` only from API 26 | yes, `acceptRingingCall` with `ANSWER_PHONE_CALLS` (M 26). API 27: D | yes (D) | yes, deprecated since API 29 and still honoured (M 37). API 29-36: D |
| Decline or end through WDT command | no public API (M 19). API 21-25: D | no public API (M 26; the method is API 28). API 27: D | yes, `endCall` with `ANSWER_PHONE_CALLS` (D) | yes, ringing and active calls, deprecated since API 29 and still honoured (M 37). API 29-36: D |
| Silence ringer | no public API (M 19). API 21-25: not run; `silenceRinger` exists from API 23 (D) and is treated as on API 26 | no: `SecurityException`, needs `MODIFY_PHONE_STATE` (M 26). API 27: D | no (D, same permission) | no: `SecurityException`, needs `MODIFY_PHONE_STATE`, which only the default dialer or the system holds (M 37) |
| Reply by SMS (off by default, Q-14) | yes, `SEND_SMS` (M 19). API 21-25: D | yes (M 26). API 27: D | yes (D) | yes (M 37). Delivery to a recipient is not shown here, see H3 |
| Observer runs in the receiver foreground service with the app in the background | yes (M 19). API 21-25: D | yes (M 26). API 27: D | yes (D) | yes, `connectedDevice` type (M 37). API 29-36: D |
| Audio on Linux computer through HFP | yes, any version (Bluetooth standard) | yes | yes | yes |

When a command is not supported, the phone answers `callCommandResult` with `outcome: unsupported`, and the computer UI hides or disables that action. Silence ringer is unsupported on every level for an app that is not the default dialer, so protocol version 1 has no such command (D-76 point 12): `callCommand` offers only `answer`, `decline` and `replyWithMessage`, and the computer never shows a silence action.

## Linux hands-free

- Service: PipeWire's Bluetooth telephony service `org.pipewire.Telephony` on the user session bus. It exists since PipeWire 1.4.0 (2025-03-06), runs inside WirePlumber's BlueZ plugin and is on by default. Versions checked on 2026-12-14: Debian 13 ships PipeWire 1.4.2; Arch and Fedora 45 ship 1.6.12. So every supported distribution has it.
- Requirements: the phone is paired with the computer in the system Bluetooth settings and connects its HFP profile; the computer is the hands-free unit, the phone the audio gateway. The WirePlumber defaults already fit: `bluez5.roles` includes `hfp_hf`, `bluez5.hfphsp-backend` is `native`, and `bluez5.telephony-dbus-service` is true. No configuration change is needed on a default Debian 13, Arch or Fedora desktop.
- What the client uses: it watches the service on the session bus, follows `InterfacesAdded`, `InterfacesRemoved` and `PropertiesChanged` from `/org/pipewire/Telephony` and its audio gateway objects (`ag0`, ...), reads `State` and `LineIdentification` of `org.pipewire.Telephony.Call1`, and calls `Answer` (valid only in state `incoming`) or `Hangup`. PipeWire routes the audio to the computer by itself. Audio routing with a real phone is checked at H3.
- BlueZ `org.bluez.Telephony1` (BlueZ 5.86 and later) is not used in v2.0: it is experimental (`bluetoothd` needs `Experimental = true`), it competes with PipeWire's own HFP code for the same phone, and Debian 13 has BlueZ 5.82 without it. Its `Call1` object has the same shape, so the Rust client sits behind a trait, and a BlueZ backend can be added later.
- Matching the Bluetooth phone to the WDT device: Android hides its own Bluetooth address from apps. So the computer matches by the caller number arriving on both channels within a few seconds, comparing `LineIdentification` with the number from the WDT session after normalisation (spaces, country prefix, and `withheld` for a hidden number). The user can also link them manually on the Devices screen.
- Packaging: the deb and rpm packages run as normal processes on the session bus (D-63, D-72). Flatpak and Snap stay out, because their sandboxes block the service (D-29).
- When HFP is unavailable, Linux falls back to the Windows behavior.
- Two phones (D-73 point 7):
  - Each phone paired over Bluetooth has its own audio gateway object (`ag0`, `ag1`). The first unambiguous match by number stores a link from the gateway's `Address` to the WDT device, and later calls use the link without matching. A match is ambiguous when two phones without a link ring with the same normalised number within the matching window, or when the number is `withheld`; nothing is stored then, and the user can link them on the Devices screen.
  - At most one call uses the computer's microphone and speakers at a time. A call on another phone during that time is answered through the WDT session, and its audio is meant to stay on that phone. The call window shows the route that the gateway's transport reports, never an assumed one.
  - Research FU-55 (D-73 status note of 2026-12-22, `docs/research/phone-alerts.md`, source read): `RejectSCO` is a read-write property of PipeWire's own `org.pipewire.Telephony.AudioGatewayTransport1`, not of BlueZ. A transport with `RejectSCO` true refuses an incoming SCO connection. Each phone has its own transport, card (profile `audio-gateway`) and nodes, so WDT picks the call's nodes by the phone's node or device identifier and never relies on the default sink. While one call holds the computer's audio, WDT sets `RejectSCO` on the other phones' transports.
  - Still unverified: the first PipeWire release with `RejectSCO` (WP-6.3 checks the 1.4 to 1.6 tags before relying on it), how many SCO links the adapter carries at once, and what a refused phone does. H3 runs both phones; if `RejectSCO` does not keep the second phone's audio there, H3 records what happens and a status note on D-73 decides.

## Android side

- Observer, running inside the receiver foreground service:
  - Call state: `PhoneStateListener` on API 19-30, `TelephonyCallback` on API 31+.
  - Number on API 31+: `TelephonyCallback` gives the state only, because `CallStateListener.onCallStateChanged(int)` has no number. The service therefore also uses the deprecated `PhoneStateListener` or the `ACTION_PHONE_STATE_CHANGED` broadcast, with `READ_CALL_LOG`. Both still work on API 37 with targetSdk 37. WP-6.1 treats their removal in a later Android version as a risk.
  - API 19: the number arrives only with RINGING, in the listener and in the broadcast. Later states carry an empty or null number, so the service keeps the number from the RINGING event.
  - API 37: with `READ_CALL_LOG` the broadcast arrives twice for every state change, once without and once with the number. The service de-duplicates by state.
  - Registration needs `READ_PHONE_STATE` on API 19 and 37 (`SecurityException` without it), but not on API 26, where the listener works without it and delivers states with an empty number. Capability reporting handles both.
- Answer and end: `acceptRingingCall` (`since="26" deprecated="29"` in `api-versions.xml`) and `endCall` (`since="28" deprecated="29"`) are deprecated since API 29 and still work on API 37. `silenceRinger` (API 23) is not deprecated but needs `MODIFY_PHONE_STATE`, so it is not used.
- Permissions are requested only when the user turns on the switch that needs them for a trusted computer (section "Settings"), each with a short explanation shown before the system dialog (Google Play prominent disclosure, D-29).
- SMS reply has its own switch, "Text replies from this computer", off by default (Q-14). `SEND_SMS` is requested only when the user turns it on.
- Restricted settings (D-73 status note of 2026-12-22): from Android 15 (API 35), when WDT was installed from a file or by F-Droid, the system refuses `SEND_SMS` until the user turns on "Allow restricted settings" on WDT's system settings page; WDT detects the refusal, explains the steps and opens that page. `READ_CALL_LOG` is not guarded, so "Calls on this computer" needs no extra step.
- Events go only to trusted computers that "Calls on this computer" allows and whose subscription is enabled (PROTOCOL.md 6.1). Contact photos are scaled to fit 32 KiB.
- `phoneAlertState` tells each computer what the phone shares with it and which commands it carries out now. It is sent again when a switch or a permission changes.
- Missed calls are acknowledged by the computer. The phone keeps an unacknowledged missed call in memory, at most 50 alerts per computer and 10 minutes, and sends it again on the next presence session (PROTOCOL.md 6.1).

## Settings (D-73, owner answer Q-58)

The phone decides what leaves it and what it does. The computer decides what it shows. A permission can only be requested on the phone, so every switch that needs one is on the phone.

| Where | Switch | Default | Effect | Permissions requested when turned on |
|---|---|---|---|---|
| Phone, per trusted computer | Calls on this computer | Off | Sends call events to that computer | `READ_PHONE_STATE`, `READ_CALL_LOG`, `READ_CONTACTS` (optional: without it only the number is shown) |
| Phone, per trusted computer | Answer from this computer | Off | Carries out answer and decline from that computer. Shown on API 26 and later; decline needs API 28 (matrix) | `ANSWER_PHONE_CALLS` |
| Phone, per trusted computer | Messages on this computer | Off | Sends incoming text messages (MESSAGES.md) | `RECEIVE_SMS`, and `READ_CONTACTS` for names |
| Phone, per trusted computer | Text replies from this computer | Off (Q-14) | Sends the SMS reply to a call from that computer | `SEND_SMS` |
| Computer, per trusted phone | Phone alerts: "Show calls and messages from this phone" | On | Subscribes to that phone's calls and messages. Off: the phone sends none, and the computer deletes that phone's alert history | none |
| Computer | Message text in notifications | On | Off: system notifications say only who sent a message (MESSAGES.md) | none |

- "Phone alerts" appears on the phone's page of the Devices screen, and in a "Phone alerts" group of desktop Settings that lists every trusted device announcing `callEvents` or `messageEvents`, each with its switch. Under each phone a status line says what the phone shares, from its `phoneAlertState`, for example "Calls and messages are off on this phone. Turn them on in WDT on the phone."
- "Per trusted computer" and "per trusted phone" mean devices trusted by pairing. A device trusted only from an incoming transfer has no presence session, so it shows none of these switches until the two devices pair (PROTOCOL.md 4.3 and 6.1 rule 9, D-76 point 19). Removing a device stops its alerts at once and deletes its switches on this side, in the same step as its entry (ARCHITECTURE.md section 4). After a new pairing they have their defaults again, so on the phone every switch is off. The switches on the other side stay with the entry there, but without trust on both sides nothing is sent.
- The computer has no answering or reply switch. Each action appears only when `callCommandsAllowed` lists it.
- The computer's switch is on by default because the phone's switches start off: a phone sends nothing until its user turns a switch on for that computer.
- All labels are externalized in English, Russian and Ukrainian (D-33). The work package that adds them writes the Russian and Ukrainian strings, and the owner reviews them (Q-27).

## Several phones (D-73)

- Each phone is independent: its own presence session, settings, subscription and calls. The computer keys a call by the phone's fingerprint and the `callIdentifier`.
- Every toast, call window, notification and history entry names its phone (the device name the user sees on the Devices screen).
- Two ringing calls on two phones show two toasts stacked with the newest on top, each with its own actions. There is no queue.
- An action on one call never touches the other. Answering phone A's call does not decline, silence or hold phone B's call, which keeps ringing until its caller gives up or the user acts on it.
- Two active calls show two call windows, each with its own route and Hang up.
- History, in memory only (owner answer Q-56): per phone, the missed calls of the last 7 days, at most 200, grouped by phone with a filter for one phone. A restart of the app clears it, as do "Clear", turning "Phone alerts" off for that phone, and forgetting the device. Messages share the same history (MESSAGES.md).
- Windows: remote control for each phone. Linux: section "Linux hands-free".

## Store policy constraints (D-29, D-45)

Google Play is deferred (D-45 point 10, owner answer Q-32): v2.0 ships the Android app through GitHub Releases and F-Droid, every build keeps every call feature, and no Play declaration is prepared. The table records what a later Play release must declare, so the design needs no change then.

| Permission | Used for | Google Play | Plan |
|---|---|---|---|
| `READ_PHONE_STATE` | Call state | Not in a restricted group; allowed with an in-app explanation | Requested when calls are turned on |
| `READ_CALL_LOG` | Caller number on API 28+ | Call log group limited to default handlers. "Cross-device synchronization or transfer of SMS or calls" is a listed exception: Permissions Declaration Form, no alternative method, approval in review (R-1). Approval is uncertain | Requested when calls are turned on; without it, the computer shows "Unknown number" on API 28+ |
| `READ_CONTACTS` | Caller name and photo | Allowed with an in-app explanation | Requested when calls are turned on; without it, only the number is shown |
| `ANSWER_PHONE_CALLS` | Answer and decline | Not in the SMS or call log groups that the restricted policy covers; allowed with an in-app explanation (confirm at the first Play review) | Requested when "Answer from this computer" is turned on |
| `SEND_SMS` | SMS reply | SMS group limited to default handlers; the same listed exception, declaration and review as `READ_CALL_LOG` | Requested only when "Text replies from this computer" is turned on |
| `RECEIVE_SMS` | Incoming messages on the computer (MESSAGES.md, D-73) | SMS group; the same listed exception, declaration and review | Requested only when "Messages on this computer" is turned on |

When Play work starts, the first Play submission declares these permissions under that exception (D-45). If Google Play refuses `READ_CALL_LOG`, `SEND_SMS` or `RECEIVE_SMS`, the Play build drops only the refused permission and the feature that needs it (caller number on API 28+, SMS reply, or incoming messages) through a `distributionChannel` flavor dimension added at that time (D-29, D-45). Call state, caller name, answer and decline stay. GitHub Releases and F-Droid keep the full feature set. Every feature already handles a missing permission: the phone reports the capability as unsupported, and the computer hides the action.

## Desktop UX (needs design)

- Incoming call toast with the phone's name, caller, and the actions the phone allows: Answer, Decline, Message.
- Two toasts stacked when two calls ring, and two call windows when two calls are active (section "Several phones").
- Call window during the call: phone, caller, duration, audio route (computer or phone, as reported), Hang up when supported.
- Missed call notification with the phone's name.
- History per phone with a phone filter, shared with messages.
- Settings: the "Phone alerts" group and the row on the phone's page (section "Settings"). This replaces the earlier per-device "show calls, allow answering, SMS replies" on the computer (D-73 point 2).
- All call texts in English, Russian and Ukrainian (D-33). Caller names and numbers are shown as received, never translated.

## Tests

- Emulator: `adb emu gsm call <number>`, `adb emu gsm accept <number>`, `adb emu gsm cancel <number>` on API 19, 26 and 37. The background check runs without instrumentation, because under instrumentation API 19 keeps the process at importance `FOREGROUND` (`spikes/S4/android/README.md`, "Limits of this spike").
- Linux: the telephony client is tested against a mock `org.pipewire.Telephony` service on a private `dbus-daemon` (`dbus-run-session`, or `dbus-daemon --session --print-address --fork` on CI), never on the session bus of the machine. The mock serves `Call1` objects with the real wire shape, including the `InvalidState` error on a second `Answer`. Where `libspa-bluez5.so` is installed, a contract test compares the mock's introspection XML with the XML embedded in that library. A property-change stream starts with the current value, which the client skips.
- Phone alerts (6.1): no events before the first subscription or while it is disabled, `phoneAlertState` after each switch and permission change, a command outside `callCommandsAllowed` refused as unsupported, a missed call sent again after a reconnect and dropped as a duplicate, the queue limits. Two phones: two `jvm-peer` or `wdt-cli` phones against one computer in the interop suite, two ringing calls, answering one leaves the other ringing.
- Linux two phones: the mock `org.pipewire.Telephony` serves `ag0` and `ag1` with calls at the same time; the link from `Address` to a device, the ambiguous match that stores nothing, and the route shown from the transport state.
- Manual: checkpoint H3 with real phones (both of the owner's), Linux over Bluetooth, and Windows. H3 also checks that an SMS reply reaches the recipient, which one emulator cannot show, and calls to both phones at the same time, with both phones' HFP connected to the Linux computer.
