# Feature: pairing and trusted devices

Owner: `wdt-architect`. Decisions D-28 (flows and copy), D-37 (export keys), D-91 (the code and the sender's question), D-92 (own key) and D-94 (the pairing screen). Wire messages: PROTOCOL.md 4.3 to 4.5, the pairing flow of 4.8 and the `pairing*` messages in section 6. References: `android-legacy-phone/08-pair-a-device.png`, `android-legacy-phone/06-incoming-request-new-device.png`, `desktop-windows/05-devices-and-pairing.png`.

The copy in this file is the English source (D-33). Each UI work package ships it in Russian and Ukrainian as well. Running text uses "WDT" as the short product name (D-27, confirmed by the owner in Q-24).

## 1. What changes against the references

The references show "OR ENTER THIS CODE" with six code boxes before any device has connected. Such a code would be unsafe without a PAKE (D-28). The code boxes move into the confirmation state, which appears only after the other device has connected. The QR code, the "Show code" and "Scan code" tabs, the expiry line, the Devices list and the incoming request dialog stay as designed.

## 2. Flows

### 2.1 Pair by QR code

1. Device A: Pair, then "Show code". The QR code carries the pairing payload of PROTOCOL.md 4.5. The token is used once and lives for 120 seconds at most. Each time the user opens this view it shows one new code. The code disappears after 120 seconds, or at once when the user leaves the view or WDT is no longer in front (the exact events: PROTOCOL.md 4.5, "The pairing screen"). No new code follows by itself: the view then offers "Show a new code". Nothing that the other device does closes the view. On Android the display stays on while a code is shown.
2. Device B: Pair, then "Scan code". It reads the QR code, connects, checks that the responder's fingerprint equals the one in the QR code, and sends the token.
3. Both devices show "Paired with <device>". There is no code to compare, because the QR code authenticates both directions. Device A asked its user nothing, so its notice also shows the fingerprint of the new device and stays until the user closes it, also when the code has gone.

### 2.2 Pair by comparing codes (no camera)

1. Device A: the user picks an unknown device in Nearby (row marked "New device") and chooses Pair, or adds a device by address. Device B must be visible to everyone or have "Show code" open (PROTOCOL.md 4.3). A hidden device B is not in Nearby even then, so the user of device A enters its address, which device B shows below the code.
2. The devices connect, complete the Noise handshake and exchange the values for the code. Both now show the same six-digit code (PROTOCOL.md 4.4).
3. Each user compares the codes and chooses "Codes match" or "Codes don't match". The first device to confirm shows a waiting state until the other one confirms.
4. Both confirmed: both devices store the other as trusted and show "Paired with <device>".
5. Either user chose "Codes don't match", or cancelled: neither device stores trust. A mismatch shows the security warning on both devices (error `sasMismatch`).
6. Both users start with each other at the same moment: the two attempts become one, and both see one code. When a user picks a device whose own request is already here, that request goes on and no second one starts (PROTOCOL.md 4.8 rule 1).

### 2.3 First transfer from an unknown device

When visibility is Everyone, an unknown device may send without pairing first. The receiver shows the incoming request with the code, the sender's `{fingerprint}`, Accept, Decline and "Trust this device" (`android-legacy-phone/06`, `desktop-windows/02`). The sender shows the same code while it waits (design gap G4).

The sender's user answers as well (D-91). Until this user has said that the codes match, or has chosen to send without a code, only the offer has gone out, and nothing of the files, also when the receiver has accepted already. The questions are in 3.6. This holds for every receiver that is not in the sender's trusted devices.

"Trust this device" trusts the sender for transfers only (PROTOCOL.md 4.3 and 7 item 2, D-76 point 19): it may send without a prompt when auto-accept allows it, and it may use several streams. It gets no clipboard items, no presence status and no phone alerts until the two devices pair (2.1 or 2.2). Its entry in the trusted devices says "Trusted for transfers" and offers Pair, which runs 2.1 or 2.2 and then upgrades the trust. Only the receiver trusts then. So the sender's next send to the same device asks without a code (3.6), each time, until the two devices pair.

## 3. Screen copy (English source)

Placeholders in braces are filled at runtime and never translated: `{deviceName}`, `{thisDeviceName}`, `{operatingSystem}`, `{ipAddress}`, `{thisAddress}` (the local address of this device, with the port when it is not 47001), `{count}`, `{remainingTime}`, `{fingerprint}` (the display form of PROTOCOL.md section 2, `SHA-256 4F:A2:91:0C:7E:13:B8:55`). `{deviceName}` comes from the other device: it is shown as plain text after the single-line cleaning of PROTOCOL.md 10.1.

### 3.1 Show code

| Element | Text |
|---|---|
| Phone screen title | Pair a device |
| Desktop panel title | Pair a new device |
| Desktop panel subtitle | Open WDT on the other device → Pair → Scan code. |
| Tabs | Show code · Scan code |
| QR caption | Scan with WDT on the other device |
| Expiry | Expires in {remainingTime} |
| After the code has gone | This code has expired. |
| Button in its place | Show a new code |
| Section label, replaces "OR ENTER THIS CODE" | NO CAMERA? |
| Section text, visibility Everyone | On the other device, open Nearby and pick {thisDeviceName}. Both screens then show the same code. |
| Section text, visibility Trusted only or Hidden, because the name of this device is not in Nearby then | This device does not show its name to others. On the other device, choose "Add device by address" and enter {thisAddress}. Both screens then show the same code. |
| Phone footer | Keys are exchanged directly between the two devices. No account, no cloud. |

### 3.2 Scan code

| Element | Text |
|---|---|
| Hint | Point the camera at the code on the other device. |
| Camera explanation, before the permission request | WDT uses the camera only to read pairing codes. |
| Fingerprint mismatch | This code does not belong to the device that answered. Pairing stopped. |
| Token expired, already used, or its view closed (`pairingRejected`) | This code has expired. Show a new code on {deviceName}. |
| The code has the key of this device (D-92) | This is the code of this device. Scan the code on the other device. If it is the code of the other device, both use a copy of the same WDT data: choose "Reset identity" on one of them. |

### 3.3 Confirm the code (both devices, after the connection)

| Element | Text |
|---|---|
| Title | Pair with {deviceName}? |
| Subtitle | {operatingSystem} · {ipAddress} |
| Fingerprint | {fingerprint} |
| Instruction | Check that {deviceName} shows the same code. |
| Code | Six boxes with a dash after the third digit, as designed ("482–913") |
| Primary button | Codes match |
| Secondary button | Codes don't match |
| Hint | Confirm on both devices. |
| Waiting after the local confirmation | Waiting for {deviceName} to confirm… |
| Waiting action | Cancel |

- "Cancel" is there from the start, also before the code. An answer belongs to the attempt that was on the screen when the user gave it (PROTOCOL.md 4.8 rule 3). A view never puts another device or another code under active buttons: it replaces the whole view.
- A request that disappears before the user has answered leaves one notice, "{deviceName} asked and stopped". Further ones raise its count, "{deviceName} asked and stopped ({count} times)", and add no second notice. It stays until the user closes it. The same notice serves offers of unknown devices.

### 3.4 Results

| Situation | Title | Text | Actions |
|---|---|---|---|
| Paired | Paired with {deviceName} | {deviceName} can now send to you without a prompt. | Done |
| Paired, on the device that showed the QR code | Paired with {deviceName} | {fingerprint}. {deviceName} can now send to you without a prompt. If you do not know this device, remove it in Devices. Stays until the user closes it. | Done |
| Codes did not match, or the check behind them failed (`sasMismatch`) | Pairing stopped | The codes did not match. Someone on this network may be trying to intercept the connection. Try again, and pair by QR code if you can. | Try again, Close |
| The other user cancelled | Pairing cancelled | {deviceName} cancelled pairing. | Close |
| No answer in time | Pairing timed out | {deviceName} did not confirm in time. Try again. | Try again, Close |
| The other device is pairing with someone else (`busy`) | Pairing not possible | {deviceName} is pairing with another device. Try again in a moment. | Try again, Close |
| Too many attempts (`rateLimited`) | Pairing not possible | {deviceName} takes no more pairing attempts right now. Open Pair on {deviceName}, wait a minute, then try again. | Close |

### 3.5 How pairing works

Desktop card on the Devices screen, and the help entry on phones:

> **How pairing works**
> The two devices connect directly and exchange keys. Scanning the QR code checks those keys for you. Without a camera, both screens show the same six-digit code after they connect. If the codes match, nobody is in the middle: confirm on both devices.

### 3.6 Sending to a device that is not trusted (gap G4, D-91)

The rules are in PROTOCOL.md 4.4 rule 11. The view has one of these forms:

| Form | When | Title | Text | Actions |
|---|---|---|---|---|
| Waiting | No code yet, or the user has answered "Codes match" and the other one has not accepted | Waiting for {deviceName} to accept | | Cancel |
| With a code | The code is there, also when the other user has accepted already | Does {deviceName} show the same code? | Six boxes, as in 3.3, and: Your files wait for your answer. | Codes match, Codes don't match, Cancel |
| Without a code, compared before | {deviceName} accepted without a code, and this user has confirmed a code with this device under this name | Send to {deviceName}? | {fingerprint}. You have compared codes with this device before. Pair the two devices once, and WDT will not ask again. | Send, Cancel |
| Without a code, any other device | {deviceName} accepted without a code | WDT cannot check that this is {deviceName} | {fingerprint}. There is no code to compare. Someone on this network may be answering in its place and would get your files. Cancel, and pair the two devices first. | Cancel, Send anyway |

- The last form looks like a warning, and the one before it does not. In the last form "Cancel" is the emphasized button. In both, no button is preselected for the Enter key.
- After a restart of WDT in the middle of such a send, one of the two forms without a code comes again, also when the user had answered before.

How it ends without the files:

| Situation | Title | Text | Actions |
|---|---|---|---|
| "Codes don't match", or the check behind the codes failed | Sending stopped | The codes did not match. Someone on this network may be trying to intercept the connection. No files were sent. | Close |
| No answer within 120 seconds | Sending cancelled | You did not answer in time. No files were sent. | Send again, Close |
| A fourth code would be needed for this send | Sending cancelled | The connection to {deviceName} was lost too often before the codes were compared. No files were sent. Send again, or pair the two devices first. | Send again, Close |

## 4. Rules

- The code appears only after the handshake and the exchange that follows it, never before a connection.
- When codes are compared, trust is stored only when both users confirmed. Message order (PROTOCOL.md 4.8, D-76 point 4): each side sends one `pairingConfirmation` when its user answers, stores trust once it has sent and received "Codes match", then sends one `pairingResult`. A side that receives a negative result after it stored trust restores the trust state from before the attempt (a device trusted before stays trusted). QR pairing sends no confirmation: the showing device sends its result after checking the token, and the scanning device answers with its own.
- Timeout: 120 seconds on each device from the pairing request until both results are exchanged; then "Pairing timed out" (3.4). The first device to confirm keeps showing its waiting state within that time.
- One attempt at a time holds the pairing place (PROTOCOL.md 4.8 rule 1): the one that this user started, or an incoming one with a code on the screen. Others get `busy` (3.4). An incoming attempt without a code holds nothing and is not shown.
  - A request with a valid token from this device's QR code, and a start by the local user, both take over an incoming attempt that the user has not answered yet, so a stranger cannot block pairing. The replaced attempt ends with `busy` on the other device.
  - An own start, or an attempt that the user has answered with "Codes match", is not taken over. The user cancels it first and then starts again, and the UI offers that cancel in place of a second start.
- After 5 incoming attempts of unknown devices in a row that had a code and brought no trust, WDT refuses further ones without a prompt. Opening "Show code", starting to pair, or an attempt that ends with trust sets this back. Trusted devices, QR codes and offers are not affected.
- A connection lost at the very end can leave the trust stored on one device only (PROTOCOL.md 4.8 rule 7). That device lists the other as trusted; the user can remove it or pair again.
- "Pairing screen open" in PROTOCOL.md 4.3 means that "Show code" shows a code: on the desktop the panel, not the Devices screen around it, and never "Scan code". This state is in the process and not in the view; the view reports that it was left or hidden (PROTOCOL.md 4.5, ARCHITECTURE.md section 4). With visibility Trusted only or Hidden, an unknown device may then only pair; it cannot send a transfer offer. Closing the screen ends the QR token and stops accepting new sessions of unknown devices. It ends no session and no attempt that is open. An unknown device that has not started pairing or an offer within 10 seconds of connecting is disconnected (PROTOCOL.md section 8).
- Screen readers read the code digit by digit ("4 8 2, 9 1 3"). Digits are ASCII digits in every language.
- Trust store: fingerprint, static public key, name, platform, trust source (`pairing` or `incomingOffer`), paired-at, last-seen, auto-accept flag. Removing a device deletes its entry on this device only, together with all that belongs to it: the auto-accept flag, the switches for phone alerts (CALLS.md, MESSAGES.md) and the memory that codes were compared with it. After a new pairing every switch has its default again. The removal at once closes every session with the device, drops what is queued for it and cancels unfinished transfers with it (PROTOCOL.md 4.3 "Trust changes"). "Reset identity" does the same for every device.
- Rate limits of PROTOCOL.md section 8 apply to pairing attempts from unknown devices.

## 5. Export keys (D-37)

"Export keys" (`desktop-windows/05`, and Devices on phones) writes one UTF-8 JSON file without a byte order mark. Default file name: `wdt-public-keys-<yyyy-MM-dd>.json`.

```json
{
  "formatVersion": 1,
  "exportedAtEpochMilliseconds": 1765650000000,
  "ownIdentity": {
    "deviceName": "ThinkPad X1",
    "platform": "windows",
    "deviceFingerprint": "64 lowercase hex characters",
    "staticPublicKey": "64 lowercase hex characters"
  },
  "trustedDevices": [
    {
      "deviceName": "Pixel 8",
      "platform": "android",
      "deviceFingerprint": "64 lowercase hex characters",
      "staticPublicKey": "64 lowercase hex characters",
      "pairedAtEpochMilliseconds": 1765600000000
    }
  ]
}
```

| Field | Type | Rule |
|---|---|---|
| `formatVersion` | integer | `1` |
| `exportedAtEpochMilliseconds` | integer | Time of export |
| `ownIdentity` | object | This device: `deviceName` (at most 64 characters), `platform` (`android`, `windows`, `linux`), `deviceFingerprint`, `staticPublicKey` |
| `trustedDevices` | array | One object per trusted device: the `ownIdentity` fields plus `pairedAtEpochMilliseconds`. May be empty |

- JSON rules of PROTOCOL.md section 1 and CROSS_LANGUAGE_NETWORKING.md section 3: camelCase names, lowercase hex, no `null`, unknown fields ignored when reading.
- `deviceFingerprint` is SHA-256 of the 32-byte `staticPublicKey` (PROTOCOL.md 2). A reader rejects a file in which any fingerprint does not match its key.
- No other fields. Private keys, pairing tokens and settings never appear. A structure test checks the exported file against this table, and the exporter's constructor accepts only the read-only public identity and trust store interfaces.
- Android saves through `ACTION_CREATE_DOCUMENT` (API 19 to 37, no storage permission). The desktop uses the system save dialog.
- Release builds have no import. The test-only `trust import <file>` of `wdt-cli` and `jvm-peer` adds the file's `ownIdentity` as a trusted device and ignores `trustedDevices`; the lab pre-pairs peers this way.
- WP-7.4 adds one valid and one invalid file (fingerprint mismatch) to `docs/protocol/vectors/export/`, read by both implementations.

## 6. Tests

- State holders: showing a QR code, expired, a new one by the button and none by itself, gone for each closing event of PROTOCOL.md 4.5, still there after a rotation and after a request of a peer, the notice with the fingerprint after a QR pairing, scanning, the own code scanned, fingerprint mismatch, token expired, QR address that is not local (shown as an invalid code), confirming, waiting, paired, codes did not match, cancelled, timed out, busy, taken over by a QR request or an own start, an own start that needs a cancel first, both users start at once, an answer to an attempt that is no longer shown (does nothing), the notice for withdrawn requests with its count, too many attempts, trusted for transfers then paired, removal while sessions are open.
- Sending to a device that is not trusted: each form of 3.6, the change between them, an acceptance before the user's answer, after a restart, no answer, a fourth code. No preselected button in the two forms without a code.
- Core, both languages: the pairing vectors of PROTOCOL.md section 11 item 19, and items 35 and 36.
- Interop (WP-1.10): pairing by comparing codes in all four pairings, the mismatch path, and the QR path with expired and reused tokens.
- Screenshots: the confirmation state and the forms of 3.6 on both Android UIs and on the desktop, in English, plus the Russian and Ukrainian smoke set (D-33).
- Manual: H1 steps 1.4 and 1.5.

## 7. Open points

| Point | Where it is settled |
|---|---|
| Desktop "Scan code" tab: webcam or hidden (gap G3) | Owner, design |
| Sender waiting screen and its questions (gap G4) | Owner, design; copy in 3.6 until then |
