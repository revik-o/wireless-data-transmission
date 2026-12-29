# Feature: text messages on the computer

Owner: `wdt-architect`. Decision D-73 (owner request OR-9, owner answers Q-56, Q-57, Q-58 and Q-61 of 2026-12-22), next to D-14 for calls. The settings and the rules for several phones are shared with calls: `docs/features/CALLS.md`, sections "Settings" and "Several phones". Wire messages: PROTOCOL.md 6 and 6.1. No design exists yet, see "Needs design".

## What the user gets

- When a phone receives an SMS, every trusted computer that the phone shares messages with shows it: the phone's name, the sender (the contact name when known, otherwise the number or the sender name), the text and the time.
- With several phones, the messages of each, labelled with the phone's name.
- A history per phone on the computer, in memory only, for 7 days and at most 200 messages (Q-56).
- Not in v2.0: replying to a message from the computer (Q-57; wanted later, see "After v2.0"), MMS, RCS chats, messenger apps, messages that arrived while the phone had no session with the computer for more than 10 minutes, and marking a message as read on the phone.

## Why it works this way

- Android sends every received SMS as the broadcast `Telephony.Sms.Intents.SMS_RECEIVED_ACTION` to each app that holds `RECEIVE_SMS`. Since API 19 an app that is not the default SMS app still receives it but cannot abort it, so WDT reads messages without replacing the user's SMS app.
- `READ_SMS` and the SMS provider are not used: WDT forwards messages as they arrive and never reads the inbox.
- A notification listener would also cover messenger apps and RCS, but it needs special access in system settings, sees the notifications of every app, depends on layouts that each app changes at will, and Android 15 hides one-time codes from it. It is a possible later feature of its own (D-73, alternatives).

## Android side

- Switch "Messages on this computer", per trusted computer, off by default (Q-58). Turning it on shows a short explanation, then requests `RECEIVE_SMS` (a run-time permission from API 23; granted at install on API 19 to 22). `READ_CONTACTS`, shared with calls, adds the contact name; without it the sender is shown as delivered.
- Restricted settings (D-73 status note of 2026-12-22): from Android 15 (API 35), when WDT was installed from a file (GitHub Releases) or by F-Droid, the system refuses `RECEIVE_SMS` until the user turns on "Allow restricted settings" on WDT's system settings page. WDT detects the refusal, explains the steps and opens that page. Android 13 and 14: unverified.
- One-time codes (D-73 status notes, accepted by the owner in Q-61): from Android 17 (API 37) the system holds SMS with a one-time code back from WDT for 3 hours, because WDT is not the default SMS app and targets API 37. WDT accepts this: codes stay on the phone, and WDT does not try to become the default SMS app.
- The receiver foreground service (D-23) registers the broadcast receiver in code while the switch is on for at least one computer, and unregisters it when the switch is off for all. There is no manifest receiver, so nothing runs when the service does not, and the implicit broadcast limits of API 26 and later do not apply.
- One broadcast is one message: `Telephony.Sms.Intents.getMessagesFromIntent` (API 19) returns its parts, whose bodies are joined in order. `senderAddress` is the display originating address of the first part. `receivedAtEpochMilliseconds` is the phone's clock when the broadcast arrives, not the service centre time. The text is NFC-normalized (PROTOCOL.md section 1), and a text over 16,384 bytes is cut at a character boundary with `textTruncated` set. When the encoded message would still pass the control message limit, because JSON escapes lengthen it, the text is cut further in the same way. `senderAddress` and the contact name are at most 256 bytes; a longer contact name is cut at a character boundary (PROTOCOL.md 6.1 rule 7, section 8).
- Each message gets a new `messageIdentifier` and goes, as `phoneMessage`, to every computer whose switch is on and whose subscription is enabled. Unacknowledged messages wait in memory, at most 50 alerts per computer and 10 minutes (PROTOCOL.md 6.1).
- WDT never writes message text to storage and never logs it or the sender. The phone's own SMS app shows its notification as usual.

## Capability matrix

Nothing here is measured yet: every cell is D (platform documentation). WP-6.5 runs API 19, 26 and 37 on emulators with `adb emu sms send <number> <text>`.

| Capability | Android 4.4-5.1 (API 19-22) | 6.0-7.1 (23-25) | 8.0-12L (26-32) | 13-17 (33-37) |
|---|---|---|---|---|
| Receive the SMS broadcast without being the default SMS app | yes, `RECEIVE_SMS` granted at install (D) | yes, run-time permission (D) | yes, run-time permission; the receiver is registered in code, so the implicit broadcast limits do not apply (D) | yes, run-time permission (D). API 35+: installed from a file or by F-Droid, only after "Allow restricted settings" (source read). API 37: messages with a one-time code arrive 3 hours late, if at all (D, accepted in Q-61) |
| All parts of a long message in one broadcast | yes: the framework joins the parts and sends one broadcast per message, one PDU per part (source read, FU-55) | same | same | same |
| Contact name | `READ_CONTACTS` and `PhoneLookup`, as for calls (CALLS.md) | same | same | same |
| SIM that received the message (dual SIM) | not used in v2.0; on API 19 the platform adds no SIM extra, vendor builds may (source read) | not used in v2.0 | not used in v2.0; `SubscriptionManager.EXTRA_SUBSCRIPTION_INDEX` from API 26 (D) | same |
| MMS, RCS, messenger apps | no | no | no | no |

## Desktop

- Toast and system notification: the phone's name, the sender, the text and the time. With "Message text in notifications" off (computer setting, on by default), the system notification says only "New message from <sender>", because Windows and KDE keep notifications in their own history. The in-app toast and the history still show the text. A click opens the message in the history.
- History, in memory only (Q-56): per phone, the messages of the last 7 days, at most 200, newest first, grouped by phone with a filter for one phone, shared with missed calls (CALLS.md). A restart of the app clears it, as do "Clear", turning "Phone alerts" off for that phone, and forgetting the device. Read and unread exist only on the computer.
- Action on a message: Copy text. Reply is not offered in v2.0 (Q-57).
- One-time codes (Q-61): the "Phone alerts" group shows a short note that messages with one-time codes stay on phones with Android 17 and later.
- Message text and sender names come from a peer: the frontend renders them as plain text, never as HTML, and links in them are not clickable and get no preview. Before they reach a view or a system notification, they pass the cleaning of PROTOCOL.md 10.1: message text as several lines, sender names as a single line.
- All labels are externalized in English, Russian and Ukrainian (D-33). Message text and names are never translated.

## Privacy

- Message text leaves the phone only for trusted computers that both allow it: the phone's "Messages on this computer" and the computer's "Phone alerts" (PROTOCOL.md 6.1). It travels only on encrypted presence sessions. Removing a device deletes its switch on this side together with its entry; after a new pairing "Messages on this computer" is off again (CALLS.md, "Settings").
- The phone holds an unacknowledged message in memory for at most 10 minutes. The computer holds messages in memory for at most 7 days and 200 per phone. WDT writes no message text to disk on either side; the operating system's notification history is governed by "Message text in notifications".
- One-time codes are not detected by WDT. From Android 17 the system holds them back from WDT for 3 hours (section "Android side"). Every message that arrives follows the same rules; detection by text patterns is unreliable across languages and senders, and a missed code would give false assurance.
- Logs never contain message text, sender addresses or phone numbers (ARCHITECTURE.md section 6).

## Store policy (D-29, D-45)

`RECEIVE_SMS` is in the SMS permission group, which Google Play limits to default handlers and listed exceptions; "cross-device synchronization or transfer of SMS or calls" is the exception that applies (CALLS.md, store table). Google Play is deferred (D-45 point 10), so every v2.0 build from GitHub Releases and F-Droid has incoming messages. If a later Play review refuses the permission, the Play build omits this feature only.

## Needs design

- The message toast and the system notification, with and without text.
- The history per phone with its filter, shared with missed calls, and an unread count.
- The "Messages on this computer" switch on the phone, with its explanation before the permission dialog, and the steps for "Allow restricted settings".
- The note on one-time codes in the "Phone alerts" group (Q-61).

## After v2.0

- Reply to a message from the computer. The owner wants it in a later version (Q-57). Version 1 of the protocol leaves room for it without a change (PROTOCOL.md section 12). A decision entry settles the phone's switch, the permission and the messages when it is planned; until then the computer offers Copy text only.

## Tests

- Emulator (WP-6.5), API 19, 26 and 37: a short message, a message long enough to arrive in several parts, a message with Cyrillic text and an emoji, the permission denied, the switch off for every computer (the receiver is unregistered), and a message that arrives while no computer is connected and is sent after a reconnect within 10 minutes. API 37 also: a message with a one-time code, plain and in WebOTP format, recording whether and when the broadcast arrives after the hold; and the refusal by restricted settings on an APK installed from a file through the system installer (an `adb install` may not count as a file install).
- Core, both languages: text cut at a character boundary at 16,384 bytes with `textTruncated`, NFC normalization, the queue and the duplicate rule of PROTOCOL.md 6.1, vector item 17.
- Desktop: history limits (the 201st message, a message older than 7 days), every way of clearing, the notification without text, plain-text rendering of a message containing HTML, and a sender name with a bidirectional override.
- Interop (WP-1.10): `phoneMessage` and its acknowledgement in all four pairings.
- Manual at H3: SMS to both of the owner's phones while both are connected to the Linux computer and to the Windows computer, and one SMS while the computer's network is off for a few minutes.
