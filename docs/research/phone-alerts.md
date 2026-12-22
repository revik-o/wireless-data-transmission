# Phone alerts research (FU-55, D-73, D-74)

Checked 2026-12-22. Question source: D-73 (several phones, incoming SMS, "Phone alerts") and D-74. Source code was read in shallow clones (PipeWire master 16f84d0e, 2026-12-21; BlueZ master fc302ab6, 2026-12-18; Tauri master) and AOSP. Nothing was run with two phones: the Linux rows are Source (read) or Unverified.

## 1. PipeWire 1.4+ and BlueZ with two phones on HFP at once

| Question | Answer | Basis |
|---|---|---|
| Is one computer allowed two HFP audio gateways at once? | The model allows it. PipeWire's `org.pipewire.Telephony` interface (`spa/plugins/bluez5/README-Telephony.md`) describes "the currently connected audio gateways" in the plural and exports one `AudioGateway1` object and one `AudioGatewayTransport1` object per device. `org.pipewire.Telephony` is PipeWire's own interface, not BlueZ's: BlueZ's `org.bluez.Telephony1` document has no SCO or transport interface (checked). | Source (read), S1, S2 |
| Two SCO links | `backend-native.c` accepts an incoming SCO connection and finds the RFCOMM session whose remote address and adapter address match the connecting peer, so each phone has its own transport; "audio already connected" (`t->fd >= 0`) is checked per transport. Controllers limit the number of simultaneous SCO links (often 2 or 3): Unverified, depends on the adapter. | Source (read), S1 |
| Sink and source choice | Each device gets its own card with the profile `audio-gateway` (`bluez5-device.c`), so each phone has its own nodes; PipeWire does not pick one for the other. WDT must choose which phone's nodes carry the call, by node or device identifier, and never rely on the default sink. Node naming and default routing with two phones: Unverified. | Source (read), S1 |
| `AudioGatewayTransport1.RejectSCO` | A read-write boolean on `org.pipewire.Telephony.AudioGatewayTransport1` (also `State`, `Codec`, method `Activate`). When it is true, `backend-native.c` logs "rejecting SCO, AudioGatewayTransport1.RejectSCO=true" and returns without using the incoming SCO connection. Its initial value comes from `impl->default_reject_sco`. Use: set `true` on every phone except the one chosen for the call, so a second phone that starts audio does not steal the sound. What the rejected phone sees is Unverified. | Source (read), S1 |
| PipeWire version | Master is 1.7.0. Telephony exists from 1.4.0 (D-31). The first release that has `RejectSCO` was not determined: Unverified, check the 1.4 to 1.6 tags before WP uses it. | S1 |

Contradiction check: D-73 says several phones at once; nothing found contradicts it. The unverified parts (SCO limit, node naming, `RejectSCO` behavior) need a lab with two phones before the design depends on them.

## 2. Android restricted settings for SMS and call log on sideloaded and F-Droid installs

Correction to the premise: "restricted settings" is two separate mechanisms.

| Mechanism | Covers | Sideload and F-Droid | Basis |
|---|---|---|---|
| Hard-restricted permissions (API 29 and later) | `RECEIVE_SMS`, `SEND_SMS`, `READ_SMS`, `RECEIVE_MMS` and `READ_CALL_LOG` all carry `permissionFlags="hardRestricted"` in the framework manifest | An app cannot hold them unless they are allowlisted. The `PackageInstaller.SessionParams` documentation says "Initially, all restricted permissions are allowlisted", so a normal session install (the system installer, F-Droid) keeps them; only an installer that narrows the list removes them. | Source (read), S3, S4 |
| Enhanced confirmation ("Allow restricted settings") | Android 13 and 14 (the original restricted settings): accessibility and notification access as reported by Kaspersky and Google's support page; SMS is not listed there. From Android 15 (`android15-release` of the Permission module) and Android 16: `SEND_SMS`, `RECEIVE_SMS`, `READ_SMS`, `RECEIVE_MMS`, `RECEIVE_WAP_PUSH`, the SMS permission group, device admin, accessibility, notification access, overlay, usage stats and the SMS and dialer roles. `READ_CALL_LOG` is not in the list on main, android16 or android15 (checked: no match). | An app is guarded when its package source is a local or downloaded file, or when its installer is neither allowlisted nor preinstalled. F-Droid is a store app, not on the platform's allowlist, so its installs are guarded. The user unlocks it in Settings, Apps, the app, three-dot menu, "Allow restricted settings". Android 13 and 14 SMS behavior: Unverified (the Android 14 branch file was not found). | Source (read), S5, S6 |

Consequence for D-73: on Android 15 and later, a sideloaded or F-Droid WDT cannot get the SMS permission prompt to work until the user allows restricted settings; WDT must detect the refusal, explain the steps, and open the app's settings page. `READ_CALL_LOG` needs no such step. Play distribution is deferred (D-45), so the Play SMS policy is not involved here.

## 3. Android 16 and later withholding one-time-code SMS from non-default SMS apps

- Android 16 and earlier: only messages carrying an SMS Retriever hash are delayed three hours for most apps; the default SMS app and the app that owns the hash are exempt (S7: "In previous versions of Android, this protection was primarily focused on the SMS Retriever format"). So Android 16 does not withhold standard one-time-code SMS from WDT. The task text says Android 16; the official page says Android 17.
- Android 17 (API 37), all apps regardless of target version: WebOTP-format messages are withheld for three hours from apps that are not the intended recipient. Android 17, apps with `targetSdk` 37 or higher: standard OTP SMS are also withheld for three hours, `SMS_RECEIVED_ACTION` is not sent and provider queries are filtered. Exempt: the default SMS app, "default SMS assistant", "connected device companion apps" and similar (S7, S8). Whether WDT can qualify as a companion app exempt from the delay is not stated: Unverified.
- Consequence: WDT targeting API 37 or higher shows code messages on the computer three hours late. Options: keep `targetSdk` below 37 (a later Play release would require a higher target), or document the limit in the Phone alerts setting. A decision for the owner; it touches D-73.

## 4. Multipart SMS in one broadcast and the dual-SIM extra

- Multipart: the framework joins the parts before it broadcasts. `InboundSmsHandler` (android-4.4_r1 and main) dispatches one `SMS_RECEIVED` broadcast per complete message; its `pdus` extra holds one PDU per part. WDT calls `Telephony.Sms.Intents.getMessagesFromIntent` (API 19) and concatenates the bodies of the returned `SmsMessage` array. Source (read), S9, S10. A receiver must not assume one PDU.
- Dual SIM: main puts `android.telephony.extra.SUBSCRIPTION_INDEX` and `subscription` (the `PhoneConstants.SUBSCRIPTION_KEY` value; the key string is from memory) and `android.telephony.extra.SLOT_INDEX` and `phone` into the intent (`putPhoneIdAndSubIdExtra`, `putSubscriptionIdExtra`). `SubscriptionManager.EXTRA_SUBSCRIPTION_INDEX` is public from API 26 (docs). The android-4.4_r1 `InboundSmsHandler` puts only `pdus` and `format`, so API 19 has no subscription extra from the platform; vendor builds add their own: Unverified. Plan: read `subscription` with a fallback to the default SMS subscription, and label the SIM only when the extra is present.

## 5. `TAURI_ENV_DEBUG` for `beforeBuildCommand` with `cargo tauri build --debug`

Yes. The Tauri CLI environment variable list says `TAURI_ENV_DEBUG` is `true` for the `dev` command or `build --debug`, and not set at all otherwise, so check for presence, not for `false`. The config schema repeats it for `beforeDevCommand`, `beforeBuildCommand` and `beforeBundleCommand`. Source (read), S11. Not run here.

## Sources

- S1. PipeWire: https://gitlab.freedesktop.org/pipewire/pipewire (`spa/plugins/bluez5/telephony.c` lines 120 to 135, 690 to 705, 853, 940 to 947, 1264; `backend-native.c` lines 2955 to 2980; `bluez5-device.c` line 2273; `README-Telephony.md`), master at 2026-12-21, checked 2026-12-22
- S2. BlueZ: https://github.com/bluez/bluez/blob/master/doc/org.bluez.Telephony.rst , checked 2026-12-22
- S3. AOSP framework manifest: https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/res/AndroidManifest.xml , checked 2026-12-22
- S4. `PackageInstaller.SessionParams.setWhitelistedRestrictedPermissions`: https://developer.android.com/reference/android/content/pm/PackageInstaller.SessionParams , checked 2026-12-22
- S5. Enhanced confirmation service: https://android.googlesource.com/platform/packages/modules/Permission/+/refs/heads/main/service/java/com/android/ecm/EnhancedConfirmationService.java (also `android15-release`, `android16-release`), checked 2026-12-22
- S6. Google support, restricted settings: https://support.google.com/android/answer/12623953 ; Kaspersky: https://www.kaspersky.com/blog/android-restricted-settings/49991/ , checked 2026-12-22
- S7. Android 17 behavior changes, all apps: https://developer.android.com/about/versions/17/behavior-changes-all , checked 2026-12-22
- S8. Android 17 behavior changes, apps targeting 17: https://developer.android.com/about/versions/17/behavior-changes-17 , checked 2026-12-22
- S9. `InboundSmsHandler` main: https://android.googlesource.com/platform/frameworks/opt/telephony/+/refs/heads/main/src/java/com/android/internal/telephony/InboundSmsHandler.java ; and tag android-4.4_r1, checked 2026-12-22
- S10. `SubscriptionManager` main and the API reference page for `EXTRA_SUBSCRIPTION_INDEX`: https://developer.android.com/reference/android/telephony/SubscriptionManager , checked 2026-12-22
- S11. Tauri `crates/tauri-cli/ENVIRONMENT_VARIABLES.md` line 54 and `crates/tauri-utils/src/config.rs` lines 4470 to 4486: https://github.com/tauri-apps/tauri , master, checked 2026-12-22
