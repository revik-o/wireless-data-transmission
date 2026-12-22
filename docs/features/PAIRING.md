# Feature: pairing and trusted devices

Owner: `wdt-architect`. Decisions D-28 (flows and copy) and D-37 (export keys). Wire messages: PROTOCOL.md 4.3 to 4.5, the pairing flow of 4.8 and the `pairing*` messages in section 6. References: `android-legacy-phone/08-pair-a-device.png`, `android-legacy-phone/06-incoming-request-new-device.png`, `desktop-windows/05-devices-and-pairing.png`.

The copy in this file is the English source (D-33). Each UI work package ships it in Russian and Ukrainian as well. Running text uses "WDT" as the short product name (D-27, confirmed by the owner in Q-24).

## 1. What changes against the references

The references show "OR ENTER THIS CODE" with six code boxes before any device has connected. Such a code would be unsafe without a PAKE (D-28). The code boxes move into the confirmation state, which appears only after the other device has connected. The QR code, the "Show code" and "Scan code" tabs, the expiry line, the Devices list and the incoming request dialog stay as designed.

## 2. Flows

### 2.1 Pair by QR code

1. Device A: Pair, then "Show code". The QR code carries the pairing payload of PROTOCOL.md 4.5. The token lives 120 seconds and is used once. While the screen stays open, a new QR code replaces an expired one automatically.
2. Device B: Pair, then "Scan code". It reads the QR code, connects, checks that the responder's fingerprint equals the one in the QR code, and sends the token.
3. Both devices show "Paired with <device>". There is no code to compare, because the QR code authenticates both directions.

### 2.2 Pair by comparing codes (no camera)

1. Device A: the user picks an unknown device in Nearby (row marked "New device") and chooses Pair, or adds a device by address. Device B must be visible to everyone or have its pairing screen open (PROTOCOL.md 4.3).
2. The devices connect and complete the Noise handshake. Both now show the same six-digit code (PROTOCOL.md 4.4).
3. Each user compares the codes and chooses "Codes match" or "Codes don't match". The first device to confirm shows a waiting state until the other one confirms.
4. Both confirmed: both devices store the other as trusted and show "Paired with <device>".
5. Either user chose "Codes don't match", or cancelled: neither device stores trust. A mismatch shows the security warning on both devices (error `sasMismatch`).

### 2.3 First transfer from an unknown device

When visibility is Everyone, an unknown device may send without pairing first. The receiver shows the incoming request with the code, the sender's `{fingerprint}`, Accept, Decline and "Trust this device" (`android-legacy-phone/06`, `desktop-windows/02`). The sender shows the same code while it waits (design gap G4).

"Trust this device" trusts the sender for transfers only (PROTOCOL.md 4.3 and 7 item 2, D-76 point 19): it may send without a prompt when auto-accept allows it, and it may use several streams. It gets no clipboard items, no presence status and no phone alerts until the two devices pair (2.1 or 2.2). Its entry in the trusted devices says "Trusted for transfers" and offers Pair, which runs 2.1 or 2.2 and then upgrades the trust.

## 3. Screen copy (English source)

Placeholders in braces are filled at runtime and never translated: `{deviceName}`, `{thisDeviceName}`, `{operatingSystem}`, `{ipAddress}`, `{remainingTime}`, `{fingerprint}` (the display form of PROTOCOL.md section 2, `SHA-256 4F:A2:91:0C:7E:13:B8:55`). `{deviceName}` comes from the other device: it is shown as plain text with control and bidirectional formatting characters replaced (PROTOCOL.md section 10).

### 3.1 Show code

| Element | Text |
|---|---|
| Phone screen title | Pair a device |
| Desktop panel title | Pair a new device |
| Desktop panel subtitle | Open WDT on the other device → Pair → Scan code. |
| Tabs | Show code · Scan code |
| QR caption | Scan with WDT on the other device |
| Expiry | Expires in {remainingTime} |
| Section label, replaces "OR ENTER THIS CODE" | NO CAMERA? |
| Section text | On the other device, open Nearby and pick {thisDeviceName}. Both screens then show the same code. |
| Phone footer | Keys are exchanged directly between the two devices. No account, no cloud. |

### 3.2 Scan code

| Element | Text |
|---|---|
| Hint | Point the camera at the code on the other device. |
| Camera explanation, before the permission request | WDT uses the camera only to read pairing codes. |
| Fingerprint mismatch | This code does not belong to the device that answered. Pairing stopped. |
| Token expired or already used | This code has expired. Show a new code on {deviceName}. |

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

### 3.4 Results

| Situation | Title | Text | Actions |
|---|---|---|---|
| Paired | Paired with {deviceName} | {deviceName} can now send to you without a prompt. | Done |
| Codes did not match | Pairing stopped | The codes did not match. Someone on this network may be trying to intercept the connection. Try again, and pair by QR code if you can. | Try again, Close |
| The other user cancelled | Pairing cancelled | {deviceName} cancelled pairing. | Close |
| No answer in time | Pairing timed out | {deviceName} did not confirm in time. Try again. | Try again, Close |
| The other device is pairing with someone else (`busy`) | Pairing not possible | {deviceName} is pairing with another device. Try again in a moment. | Try again, Close |
| Too many attempts (`rateLimited`) | Pairing not possible | Too many pairing attempts. Wait a minute, then try again. | Close |

### 3.5 How pairing works

Desktop card on the Devices screen, and the help entry on phones:

> **How pairing works**
> The two devices connect directly and exchange keys. Scanning the QR code checks those keys for you. Without a camera, both screens show the same six-digit code after they connect. If the codes match, nobody is in the middle: confirm on both devices.

### 3.6 Sender waiting for an unknown device to accept (gap G4)

| Element | Text |
|---|---|
| Title | Waiting for {deviceName} to accept |
| Instruction | {deviceName} shows this code. Tell the other person to check it. |
| Code | Six boxes, as in 3.3 |
| Action | Cancel |

## 4. Rules

- The code appears only after the handshake, never before a connection.
- Trust is stored only when both users confirmed. Message order (PROTOCOL.md 4.8, D-76 point 4): each side sends one `pairingConfirmation` when its user answers, stores trust once it has sent and received "Codes match", then sends one `pairingResult`. A side that receives a negative result after it stored trust restores the trust state from before the attempt (a device trusted before stays trusted). QR pairing sends no confirmation: the showing device sends its result after checking the token, and the scanning device answers with its own.
- Timeout: 120 seconds on each device from the pairing request until both results are exchanged; then "Pairing timed out" (3.4). The first device to confirm keeps showing its waiting state within that time.
- One attempt at a time: a device that is already pairing answers `busy` (3.4). Exception (PROTOCOL.md 4.8 rule 1): a request with a valid token from this device's QR code takes over an incoming code-comparison attempt that the local user has not answered yet, so a stranger cannot block QR pairing. The replaced attempt ends with `busy` on the other device.
- A connection lost at the very end can leave the trust stored on one device only (PROTOCOL.md 4.8 rule 7). That device lists the other as trusted; the user can remove it or pair again.
- A pairing screen that is open counts as "pairing screen open" for the trust check of PROTOCOL.md 4.3. With visibility Trusted only or Hidden, an unknown device may then only pair; it cannot send a transfer offer. Closing the screen stops accepting unknown sessions that were not already confirmed. An unknown device that has not started pairing or an offer within 10 seconds of connecting is disconnected (PROTOCOL.md section 8).
- Screen readers read the code digit by digit ("4 8 2, 9 1 3"). Digits are ASCII digits in every language.
- Trust store: fingerprint, static public key, name, platform, trust source (`pairing` or `incomingOffer`), paired-at, last-seen, auto-accept flag. Removing a device deletes its entry on this device only, and at once closes every session with it, drops what is queued for it and cancels unfinished transfers with it (PROTOCOL.md 4.3 "Trust changes"). "Reset identity" does the same for every device.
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

- State holders: showing, expired and renewed QR code, scanning, fingerprint mismatch, token expired, QR address that is not local (shown as an invalid code), confirming, waiting, paired, codes did not match, cancelled, timed out, busy, taken over by a QR request, too many attempts, trusted for transfers then paired, removal while sessions are open.
- Core, both languages: the pairing vectors of PROTOCOL.md section 11 item 19.
- Interop (WP-1.10): pairing by comparing codes in all four pairings, the mismatch path, and the QR path with expired and reused tokens.
- Screenshots: the confirmation state on both Android UIs and on the desktop, in English, plus the Russian and Ukrainian smoke set (D-33).
- Manual: H1 steps 1.4 and 1.5.

## 7. Open points

| Point | Where it is settled |
|---|---|
| Desktop "Scan code" tab: webcam or hidden (gap G3) | Owner, design |
| Sender waiting screen (gap G4) | Owner, design; copy in 3.6 until then |
