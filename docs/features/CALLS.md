# Feature: calls on the computer

Owner: `wdt-architect`. Decision D-14. Finalized after spike WP-0.S4. No design exists yet, see DESIGN_INVENTORY gaps.

## What the user gets

- When the phone rings, every trusted computer with WDT shows the caller: name, number, and photo when available.
- From the computer: answer, decline, silence the ringer, or reply with a text message.
- On Linux, with the phone paired over Bluetooth, the conversation itself runs through the computer's microphone and speakers, the way a car kit works.
- On Windows, answering from the computer answers the call on the phone. The audio stays on the phone or on its own headset.

## Why it works this way

Android does not let ordinary apps capture or inject call audio. The only standard way to move call audio to another device is Bluetooth Hands-Free Profile (HFP). Car kits and Microsoft Phone Link use it. So there are two channels:

1. The WDT session (presence connection) carries call events and commands, with rich data such as contact names.
2. Bluetooth HFP carries audio, and also standard answer and hang-up commands. The computer acts as the hands-free unit.

On Windows, the platform API for the hands-free role (`PhoneLineTransportDevice`) needs a restricted capability and refuses third-party apps, so Windows uses channel 1 only.

## Capability matrix (to be confirmed by WP-0.S4)

| Capability | Android 4.4-7.1 (API 19-25) | 8.0-8.1 (26-27) | 9 (28) | 10-17 (29-37) |
|---|---|---|---|---|
| Show incoming call with number | yes (`READ_PHONE_STATE`) | yes | yes (+ `READ_CALL_LOG`) | yes (+ `READ_CALL_LOG`) |
| Caller name and photo | yes (`READ_CONTACTS`) | yes | yes | yes (verify API 37 contacts restrictions) |
| Answer through WDT command | no public API | yes (`acceptRingingCall`) | yes | yes, deprecated API (verify on 37) |
| Decline or end through WDT command | no public API | no | yes (`endCall`) | yes, deprecated API (verify on 37) |
| Silence ringer | verify | verify | verify | verify |
| Reply by SMS | yes (`SEND_SMS`) | yes | yes | yes |
| Audio on Linux computer through HFP | yes, any version (Bluetooth standard) | yes | yes | yes |

When a command is not supported, the phone answers `callCommandResult` with `outcome: unsupported`, and the computer UI hides or disables that action.

## Linux hands-free

- Requirements: the phone is paired with the computer in the system Bluetooth settings; PipeWire with the BlueZ plugin, the `hfp_hf` role enabled, and the Bluetooth telephony D-Bus service (`org.pipewire.Telephony`) available. BlueZ's experimental `org.bluez.Telephony1` interface is the alternative. WP-0.S4 confirms versions and required configuration.
- Answer and hang up go through the telephony service, so the audio is routed to the computer automatically.
- Matching the Bluetooth phone to the WDT device: Android hides its own Bluetooth address from apps. So the computer matches by the caller number arriving on both channels within a few seconds. The user can also link them manually on the Devices screen.
- When HFP is unavailable, Linux falls back to the Windows behavior.

## Android side

- Observer: `PhoneStateListener` on API 19-30, `TelephonyCallback` on API 31+, running inside the receiver foreground service.
- Permissions are requested only when the user turns on "Calls on this computer" for a trusted device, each with a short explanation.
- Events go only to trusted devices that have calls enabled. Contact photos are scaled to fit 32 KiB.

## Desktop UX (needs design)

- Incoming call toast with caller, Answer, Decline, Message.
- Call window during the call: caller, duration, audio route (computer or phone), Hang up when supported.
- Missed call notification.
- Settings per device: show calls, allow answering, SMS replies.

## Tests

- Emulator: `adb emu gsm call <number>`, `adb emu gsm accept <number>`, `adb emu gsm cancel <number>` on API 19, 26 and 37.
- Linux: the telephony client is tested against a mocked D-Bus service.
- Manual: checkpoint H3 with a real phone, Linux over Bluetooth, and Windows.
