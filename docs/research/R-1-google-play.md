# R-1: Google Play

Owner: `wdt-researcher`. Task FU-3. Checked 2026-12-13. Feeds D-29 (distribution channels, items marked "verify") and the Android manifest decisions.

Play Console help pages are rendered by the fetch tool through a summarizing model; the quotes below are what that tool returned. Where it matters, the same fact was cross-checked on developer.android.com. Anything not found is marked as such.

## Summary

| Question | Finding | Confidence |
|---|---|---|
| SMS and call-log permissions for syncing calls to a computer | The Play policy (Permissions and APIs that Access Sensitive Information, SMS and Call Log section) lists "Cross-device synchronization or transfer of SMS or calls" as an exception use case, with the example "sync texts and phone calls across multiple devices (such as between phone and laptop)", for the SMS permissions and `READ_CALL_LOG`. It is an exception, not a right: the app must declare it in the Permissions Declaration Form, show that no alternative method exists, and pass review. Without default-handler status the exception is the only route | Medium. Two summaries of Play pages disagree in tone (one says the policy needs default-handler status, the other lists the exception). The dedicated policy page is trusted more; the owner's launch plan must still treat approval as uncertain |
| `connectedDevice` foreground service | Declaration in the manifest and in Play Console (App content) is required for apps targeting Android 14 and later. The manifest prerequisite is satisfied by declaring `CHANGE_WIFI_STATE`, `CHANGE_NETWORK_STATE` or `CHANGE_WIFI_MULTICAST_STATE`; no runtime permission is needed for them. Play review wants a video of the user pairing and connecting to the external device inside the app | High for the Android rules; medium for how Play review will read "local network" as an external device |
| Battery optimization exemption | Google Play prohibits requesting `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` unless the core function is broken by Doze. The Android table of acceptable cases lists only messaging apps that cannot use FCM, safety apps, task automation and peripheral companions with a persistent connection. A file transfer app with a foreground service is not on it. Recommendation: do not request the exemption; use the foreground service during transfers | High |
| Two bundles with different minSdk in one release | Not documented. New apps (created after August 2021) must publish app bundles; multiple APKs for different API levels are documented only for APKs and "legacy apps". No Play document was found that allows two bundles of the same package, with different minSdk, in one release. Treat the single listing with two flavors as unproven; see section 5 for options | Low, until tested in Play Console (internal testing track) |
| Does Play still install on API 19 to 23? | Play Console still lets an app declare minSdk 19 (no lower limit found in the policy pages read). The device side is the problem: the Play Store app and Google Play services on API 19 and 20 stopped receiving updates in 2023 (third-party reports, no official page found). Library minimums in Google Play services are rising: `play-services-base` minSdk 23 since 2025-09-10 and 24 since 2026-09-17. WDT uses no Play services, so this affects the store client only | Medium to low for old devices; high that WDT itself has no Play services dependency |
| Play App Signing with an existing upload key | Play App Signing is required for new apps. A developer can upload a copy of an existing key as the app signing key (PEPK tool encrypts it), or let Play generate one and use a separate upload key. The page recommends creating a new upload key; reusing the same key as upload key was not found documented either way | Medium |
| Target API requirement | New apps and updates must target API 36 or higher from 2026-08-31 (extension to 2026-11-01 existed). D-32 uses targetSdk 37, which is fine | High |

## 1. SEND_SMS, READ_CALL_LOG and related permissions

- Play Console Help, "Use of SMS or Call Log permission groups" [G1]: apps must be the default SMS, Phone or Assistant handler to request these permissions, and "Google Play may grant a temporary exception to apps that aren't default handlers, but only when the permission enables a listed core function and there's currently no alternative method to provide the core functionality". The exceptions table includes "Cross-device synchronization or transfer of SMS or calls", with the example of apps that sync texts and phone calls across devices (such as between phone and laptop). The eligible permissions are the SMS permissions and `READ_CALL_LOG`. The page requires the declaration in Play Console (Permissions Declaration Form); changing the use requires a new form; apps without a form may be removed.
- Play Console Help, "Permissions and APIs that Access Sensitive Information" [G2] repeats: default handler requirement, "approved core app functionality" only, stop using the permission when no longer the handler, and "you may not use alternative methods (including other permissions, APIs, or third-party sources)".
- Platform note: `READ_PHONE_STATE` and notification access are not in this restricted group, so call events obtained by those routes are not covered by this policy section; whether WDT's call-event feature can avoid `READ_CALL_LOG` is a design question, not researched here.
- Practical rule for D-29: the Play flavor of the call feature cannot be assumed. The plan should have a fallback (feature off in the Play build, on in F-Droid and direct builds) if the exception is refused. D-29 should carry that explicitly.

## 2. `connectedDevice` foreground service

- Android documentation, foreground service types [A1]: from Android 14 each foreground service must declare a type in the manifest and request the `FOREGROUND_SERVICE_<TYPE>` permission. For `connectedDevice`: `android:foregroundServiceType="connectedDevice"` and `FOREGROUND_SERVICE_CONNECTED_DEVICE`. Prerequisite (at least one): a manifest declaration of `CHANGE_NETWORK_STATE`, `CHANGE_WIFI_STATE`, `CHANGE_WIFI_MULTICAST_STATE`, `NFC` or `TRANSMIT_IR`; or a granted Bluetooth or UWB runtime permission; or a USB permission request. The description is "interactions with external devices that require a Bluetooth, NFC, IR, USB, or network connection". `CHANGE_WIFI_MULTICAST_STATE` is already needed for mDNS discovery, so no runtime prompt is added.
- Alternatives named on the page: `dataSync` (data upload, download, import or export, fetch data, local file processing) and `remoteMessaging` (transfer text messages between devices). WDT may use `dataSync` for the file transfer itself and `connectedDevice` for the paired-device connection; one service has one declared type set. Android documentation does not say which fits better; decide in the architecture and keep the declared use cases consistent with the video.
- Play Console (App content, foreground service types) [G3]: for each declared type give a description, the user impact if the system defers or interrupts the task, a video link, and a use case. For `connectedDevice` the video "must show the user pairing and connecting to an external device directly inside the app ... not system settings" (WDT's QR pairing fits). For `dataSync` the use case must be user-initiated and the video must show the user starting the transfer.
- Not checked: the Android 15 time limit for `dataSync` services (it exists; its exact length was not read this session). Check it before choosing `dataSync` for long transfers.

## 3. Battery optimization exemption

- Android documentation, Doze and App Standby [A2]: apps that satisfy an acceptable use case may use `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`; most apps use the settings intent `ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS`. "Google Play policies prohibit apps from requesting direct exemption from Power Management features ... unless the core function of the app is adversely affected."
- Acceptable cases in the table: messaging and calling apps that cannot use FCM, safety apps, task automation, and peripheral companion apps whose core function is a persistent connection to provide internet access. Not acceptable: periodic sync with a peripheral.
- WDT: an active foreground service holds the process and the network during a transfer, so the exemption is not needed. Do not declare `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` in the Play build. A "keep reachable while idle" listener would be the case that needs it; D-29 and the discovery design should not depend on it. Sending the user to the settings screen is permitted (no special permission).

## 4. Target API and Play listing rules

- "New apps and app updates must target Android 16 (API level 36) or higher to be submitted to Google Play" from 2026-08-31; existing apps need API 35 or higher to stay available to new users on newer Android versions; an extension to 2026-11-01 could be requested [G4]. Apps below the target stay available only to devices on the same or older Android version. WDT targets 37, so no conflict.

## 5. Two flavors, one Play listing

Documents read:

- "Multiple APK support" [A3]: Play can serve different APKs per API level under one listing if the package name and the signing key are the same, each APK has its own version code, and the APK with the higher minSdk has the higher version code. The page opens with: if you publish to Google Play "you should build and upload an Android App Bundle".
- Play Console release help [G5]: "Legacy apps (created before August 2021) can add app bundles or APKs"; the page does not say how many bundles a release can hold or whether bundles may differ in minSdk.
- Android App Bundle FAQ [A4]: AAB is required for private apps published to managed Google Play; nothing on two bundles per release.
- Search for "two bundles different minSdk" found no authoritative source (2026-12-13).

Conclusion: the supported pattern is one bundle per application ID. A bundle's minSdk is one value (the lowest across modules); Play then serves split APKs to each device. Therefore two flavors with different minSdk (19 and 24) and different UI cannot both be inside one bundle (they are separate builds with separate manifests).

Options for D-29 (the architect decides; each was not tested):

| Option | Description | Risk |
|---|---|---|
| A | Publish only the `modern` flavor bundle (minSdk 24) on Play; distribute `legacy` (minSdk 19) through F-Droid and direct APK | Simple. Legacy users on Play are excluded; but Play Store clients on API 19 to 23 are unreliable anyway (see below), so the loss is small |
| B | Two Play listings (different application IDs, for example a `.legacy` suffix) | Works with documented rules. Two listings, two review histories, no automatic upgrade path from legacy to modern when a device is updated, and a second set of Play Console declarations |
| C | One listing, two bundles or an AAB plus legacy APK | Not documented for new apps; test in Play Console internal testing before relying on it. If Play rejects it, fall back to A or B |

Recommendation: plan for A, test C early in an internal testing track, and keep B as the fallback.

## 6. Play on API 19 to 23

- Play Console accepts minSdk 19 (no lower floor in the policy pages read).
- Third-party report (GSMArena) on the 2023 end of Google Play services support for Android 4.4; no official Google page on it was found (the Android developers release-notes page lists Google Play services library minimum SDK changes: 23 on 2025-09-10 and 24 on 2026-09-17 [A5]).
- A device on API 19 to 22 with an old Play Store may still install and update apps from an older client; not verified. The facts established for WDT are only these: WDT's own code has no Play services dependency, Play Console accepts minSdk 19, and the Play Store client's actual behavior on these devices was not tested.

## 7. Play App Signing with an existing key

- Play App Signing page [G6] and the app bundle FAQ [A4]: upload key (kept by the developer, used to sign the bundle, can be reset if lost) and app signing key (held by Google, signs the delivered APKs). A developer can supply an existing app signing key by encrypting it with the PEPK tool and uploading it, so the delivered APKs keep the same signature as other channels. The FAQ confirms: "you can generate a key locally and upload a copy of it to Play. That way, you can use the same key used by Google Play when you build your app for other app stores", and the alternative of downloading Google-signed APKs for other stores.
- The page says: "Creating a new upload key is recommended." Using the same key as upload key and app signing key was not found documented as forbidden.
- New apps may choose their own key when creating the app; apps created before August 2021 can use the key upgrade option, which requires a legacy APK in each release.
- Relevance to F-Droid (R-2): for the same signature on both channels, upload the project's own key as the app signing key (the F-Droid developer-signed route needs that key). The consequence is that the key copy leaves the owner's control; this is a security trade-off for the owner. The alternative is different signatures per channel, which prevents cross-channel updates. D-29 and D-37 (keys) should record the choice.

## Conflicts with decisions

None found. Items D-29 should record: (1) SMS and call-log exception is not guaranteed; (2) option A, B or C for two flavors (section 5); (3) the signing key choice (section 7); (4) do not request the battery-optimization exemption.

## New dependencies for the baseline

None (policy research only).

## Sources

- [G1] Play Console Help, SMS and Call Log permission policy: https://support.google.com/googleplay/android-developer/answer/10208820 (fetched 2026-12-13)
- [G2] Play Console Help, Permissions and APIs that Access Sensitive Information: https://support.google.com/googleplay/android-developer/answer/9888170 (fetched 2026-12-13)
- [G3] Play Console Help, foreground service requirements: https://support.google.com/googleplay/android-developer/answer/13392821 (fetched 2026-12-13)
- [G4] Play Console Help, target API level requirements: https://support.google.com/googleplay/android-developer/answer/11926878 (fetched 2026-12-13)
- [G5] Play Console Help, prepare and roll out a release: https://support.google.com/googleplay/android-developer/answer/9859348 and https://support.google.com/googleplay/android-developer/answer/7159011 (fetched 2026-12-13)
- [G6] Play Console Help, Play App Signing: https://support.google.com/googleplay/android-developer/answer/9842756 (fetched 2026-12-13)
- [A1] Foreground service types: https://developer.android.com/develop/background-work/services/fgs/service-types (fetched 2026-12-13)
- [A2] Doze and App Standby: https://developer.android.com/training/monitoring-device-state/doze-standby (fetched 2026-12-13)
- [A3] Multiple APK support: https://developer.android.com/google/play/publishing/multiple-apks (fetched 2026-12-13)
- [A4] App bundle FAQ: https://developer.android.com/guide/app-bundle/faq (fetched 2026-12-13)
- [A5] Google Play services release notes: https://developers.google.com/android/guides/releases (first 100000 characters read, 2026-12-13)
- GSMArena, end of Play services support for KitKat: https://m.gsmarena.com/google_drops_play_services_support_for_android_kitkat_44-news-59296.php (reported by a search result, not fetched)
