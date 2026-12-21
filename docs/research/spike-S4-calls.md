# Spike S4, research half (WP-0.S4b): calls on Linux and Windows

Checked 2026-12-14 and 2026-12-15 on this host (Debian 13, PipeWire 1.4.2, WirePlumber 0.5.8, BlueZ 5.82, user D-Bus session). WP-0.S4a adds the Android section at the end of this file. Windows could not be tested: there is no Windows host, so every Windows statement below comes from Microsoft documentation, Microsoft Q&A threads and one GitHub issue, each marked.

## Summary

| Question | Answer |
|---|---|
| Linux: is there a D-Bus API for HFP call state and control today? | Yes. `org.pipewire.Telephony` on the user session bus, since PipeWire 1.4.0 (2025-03-06), on by default, running on this host now |
| Linux: BlueZ `org.bluez.Telephony1` as an alternative? | Exists since BlueZ 5.86 (2026-02-08), marked experimental, needs `Experimental = true`, and its HFP profile competes with PipeWire's own HFP code. Not usable together with PipeWire's telephony today. Treat as a future alternative |
| Linux: versions shipped | Debian 13: PipeWire 1.4.2, BlueZ 5.82 (no `Telephony1`). Arch and Fedora 45: PipeWire 1.6.12, BlueZ 5.88 |
| Linux: can Rust be tested without a phone? | Yes, against a mock service on a private `dbus-daemon`. Round trip tried here with zbus 6.6.0. The real service cannot be driven without an AG |
| Windows: public API for the hands-free role? | Yes, documented: `PhoneLineTransportDevice` (Windows 10 1903 and later) plus `PhoneLine` and `PhoneCall` (answer, reject, end). It needs the capability `phoneLineTransportManagement` (a restricted capability) and package identity. A third-party app has done it on Windows 11 21H2; newer Windows builds produce failures nobody has explained. Not tested here |
| Fallback | Windows stays "remote control only" (channel 1 of CALLS.md): the phone sends call events over the WDT session and the computer sends answer and hang-up commands. This is the product behavior in D-29 and Q-08 and needs no change |

## Linux

### PipeWire `org.pipewire.Telephony`

Introduction. PipeWire release notes: "A new Telephony D-BUS API compatible with ofono was added" in 1.3.82 (2025-02-06, the 1.4 release candidate) and 1.4.0 (2025-03-06); 1.5.81 (2025-10-16) lists "Telephony improvements" ([P1]). The service code in `spa/plugins/bluez5/telephony.c` has the same switch in 1.4.0, 1.4.2 and 1.6.12 (`service_enabled = true` by default, checked in each tag) ([P2]).

Where it runs. The service lives inside the SPA bluez5 plugin, which WirePlumber loads. On this host `busctl --user list` shows `org.pipewire.Telephony` owned by the `wireplumber` process, and `GetModems()` returns an empty dictionary because no phone is connected. It is on the session bus by default.

Configuration (WirePlumber 0.5 `monitor.bluez.properties`, template `wireplumber.conf.d.examples/bluetooth.conf`; keys read in `telephony.c` and `bluez5-dbus.c`) ([P2], [P3]):

| Key | Default | Meaning |
|---|---|---|
| `bluez5.roles` | HFP hands-free (`hfp_hf`) and audio gateway on, plus A2DP and BAP | `hfp_hf` must stay in the list. In code, the native backend's default is `HFP_HF | HFP_AG` |
| `bluez5.hfphsp-backend` | `native` | Must be `native` (or `any`). `none` disables HFP; `ofono` and `hsphfpd` use other services. PipeWire master adds `bluez-telephony` (see below) |
| `bluez5.telephony-dbus-service` | true | Set false to turn the service off. Log line "Bluetooth Telephony service disabled by configuration" |
| `bluez5.telephony.use-system-bus` | false | Put the service on the system bus instead |
| `bluez5.telephony.provide-ofono` | false | Register as `org.ofono` on the system bus, drop-in for ofono; forces the system bus |
| `bluez5.telephony.default-reject-sco` | not documented in the template | Read in `telephony.c`; effect on audio routing not tested |

So on a default Debian 13, Arch or Fedora desktop no configuration change is needed. The user must have the phone paired and the phone must connect its HFP profile to the computer (the computer is the hands-free unit, the phone is the audio gateway). Not tested here: a real phone connection, because none was available.

Interfaces (read from the installed `libspa-bluez5.so` 1.4.2, introspection XML embedded in the binary, and `README-Telephony.md` in PipeWire master) ([P4], [P5]). The README of 1.4.0 says `Dial` returns an object; the 1.4.2 XML has no output argument, so it returns nothing. Trust the XML.

| Object | Path | Interfaces |
|---|---|---|
| Manager | `/org/pipewire/Telephony` | `org.ofono.Manager` (`GetModems` with signature `a{oa{sv}}` on 1.4.2, a dictionary, not ofono's `a(oa{sv})`: WP-0.S4c found this on the live bus; signals `ModemAdded`, `ModemRemoved`), `org.freedesktop.DBus.ObjectManager`, `Introspectable` (verified live) |
| Audio gateway (one per connected phone) | `/org/pipewire/Telephony/ag0`, `ag1`, ... | `org.pipewire.Telephony.AudioGateway1` and `org.ofono.VoiceCallManager`, `ObjectManager`, `Properties` |
| Call | `/org/pipewire/Telephony/ag0/call0`, ... | `org.pipewire.Telephony.Call1` and `org.ofono.VoiceCall`, `Properties` |
| Transport (audio) | under the AG | `org.pipewire.Telephony.AudioGatewayTransport1` |

`org.pipewire.Telephony.Call1`:

| Member | Kind | Type | Notes |
|---|---|---|---|
| `Answer()` | method | | Only valid when `State` is `incoming`; otherwise error `org.pipewire.Telephony.Error.InvalidState` (seen as `org.freedesktop.DBus.Error.Failed` carrying that text in the mock) |
| `Hangup()` | method | | Incoming call: `ATH`; waiting call: UDUB (`CHLD=0`). Releasing the active call with a waiting call present turns the waiting call into `incoming` |
| `LineIdentification` | property | `s` | Caller number (CLIP) for incoming calls; dialled number for outgoing; `withheld` when the caller hides the number |
| `IncomingLine` | property | `s`, optional | Called line, for multi-line subscribers |
| `Name` | property | `s` | Name from the network, if sent |
| `Multiparty` | property | `b` | |
| `State` | property | `s` | `active`, `held`, `dialing`, `alerting`, `incoming`, `waiting`, `disconnected` |

Changes arrive as `org.freedesktop.DBus.Properties.PropertiesChanged` on the call object. New and finished calls arrive as `InterfacesAdded` and `InterfacesRemoved` from the AG object's `ObjectManager`. The ofono-compatible copies are `CallAdded`, `CallRemoved` on `VoiceCallManager` and `PropertyChanged` on `VoiceCall`.

`org.pipewire.Telephony.AudioGateway1`: `Dial(s number)` (characters `[0-9+*#,ABCD]`, 1 to 80), `SwapCalls`, `ReleaseAndAnswer`, `ReleaseAndSwap`, `HoldAndAnswer`, `HangupAll`, `CreateMultiparty`, `SendTones(s)`; property `Address` (`s`, the phone's Bluetooth address). `AudioGatewayTransport1`: properties `State`, `Codec` (`y`), `RejectSCO` (`b`, read and write), method `Activate`.

What the Rust client needs: watch `org.pipewire.Telephony` on the session bus; subscribe to `InterfacesAdded` and `PropertiesChanged`; read `State` and `LineIdentification` of a call; call `Answer` or `Hangup`. The audio goes to the computer by itself, because PipeWire creates the SCO transport as a sink and source. Audio routing was not tested.

Matching with the WDT session. The AG object has the phone's Bluetooth address (`Address`), but Android hides its own address from apps, so CALLS.md matches the phone by the caller number arriving on both channels. `LineIdentification` is the value to compare. `withheld` and numbers the phone formats differently (spaces, country prefix) need normalisation; not tested.

### BlueZ `org.bluez.Telephony1`

- Introduced in BlueZ 5.86 ("Add support for Telephony interface"), tag dated 2026-02-08. HFP answer support and simple 3-way calls came in 5.85 (2025-11-21), caller line identification in 5.84 ([B1], [B2]). 5.88 is the newest release (2026-11-05).
- Documentation: `doc/org.bluez.Telephony.rst` and `doc/org.bluez.Call.rst` (dated May 2025). Service `org.bluez` on the system bus. Object path `/org/bluez/hci0/dev_<ADDRESS>/telephony#`, call objects below it ([B3]).
- Interface marked experimental. The HFP hands-free profile in `profiles/audio/hfp-hf.c` has `.experimental = true`, so `bluetoothd` must run with `-E` or `Experimental = true` in `main.conf` ([B4]).
- `org.bluez.Telephony1`: methods `Dial(uri)` (returns the call path; HFP uses `tel:` URIs), `SwapCalls`, `ReleaseAndAnswer`, `ReleaseAndSwap`, `HoldAndAnswer`, `HangupAll`, `HangupActive`, `HangupHeld`, `CreateMultiparty`, `SendTones`; properties `UUID`, `SupportedURISchemes`, `State`, `Service`, `Signal`, `Roaming`, `BattChg`, `OperatorName`, `InbandRingtone`.
- `org.bluez.Call1`: methods `Answer`, `Hangup`; properties `LineIdentification`, `IncomingLine`, `Name`, `Multiparty`, `State` (adds `response_and_hold` to the PipeWire list). Same shape as the PipeWire Call1.
- Conflict: PipeWire's native backend registers its own HFP profile with BlueZ. BlueZ's `hfp-hf` plugin registers the same role. Only one of them can serve a phone. PipeWire master (commit 2026-11-30, "bluez5: add BlueZ Media1 telephony HFP audio backend", `backend-bluez-telephony.c`, selected with `bluez5.hfphsp-backend = "bluez-telephony"`) is the work that lets PipeWire handle only the audio endpoints while BlueZ handles the call signalling. It is not in any release: tag 1.6.12 (2026-11-26) returns 404 for that file ([P6]). Until a release ships it and distributions enable BlueZ experimental mode, `Telephony1` cannot be the primary path.
- Debian 13 has BlueZ 5.82, which does not have the interface.

Recommendation. Implement the client for `org.pipewire.Telephony` (the object model of `Call1` is the same as `org.bluez.Call1`, so a second backend later is a path and name change). Keep it behind a trait so the Rust crate can add BlueZ later.

### Versions shipped (checked 2026-12-14)

| Distribution | PipeWire | WirePlumber | BlueZ | Source |
|---|---|---|---|---|
| Debian 13 (trixie) | 1.4.2-1 | 0.5.8-2 | 5.82-1.1 | sources.debian.org, and installed on this host |
| Debian forky and sid | 1.6.12-1 | 0.5.19-1 (forky), 0.5.21-1 (sid) | 5.88-1 | sources.debian.org |
| Arch (extra) | 1.6.12-1 (2026-11-27) | 0.5.21-1 (2026-12-10) | 5.88-1 (2026-11-10) | Arch JSON API |
| Fedora 45 (stable) | 1.6.12-1.fc45 (2026-11-27) | 0.5.19-1.fc45 | 5.88-1.fc45 (2026-11-09) | Bodhi |

Every row has PipeWire 1.4.0 or newer, so `org.pipewire.Telephony` exists everywhere. No row has a PipeWire release with the `bluez-telephony` backend.

Packaging limits (from D-decisions already in the repository): Flatpak and Snap stay out because their sandboxes block the service (OS_INTEGRATION.md). Not tested: whether the AppImage can reach the session bus service (it can, as a normal process).

### Testing without a phone

- The real service cannot be exercised: telephony objects exist only after a phone completes the HFP service-level connection. BlueZ's own tests use a virtual controller (`emulator/btvirt`), which by design needs the kernel `/dev/vhci` device and usually root; I did not try it and did not check whether it can emulate an HFP audio gateway, so treat it as unavailable for CI.
- Mock service. A private `dbus-daemon` (`dbus-run-session`) plus a Rust mock that claims `org.pipewire.Telephony` and serves `Call1` objects reproduces the real wire shape. Tried with zbus 6.6.0 and tokio 1.54.2 (both in `VERSION_BASELINE.md`): the mock served `/org/pipewire/Telephony/ag0/call0` with `State = incoming` and `LineIdentification = +380501234567`; a client proxy read both, called `Answer` (state became `active`, the property change reached the client as a signal), got `InvalidState` on a second `Answer`, then `Hangup` gave `disconnected`. Output of the probe:

```text
number=+380501234567 state=incoming
signal state=active
second answer error: org.freedesktop.DBus.Error.Failed: org.pipewire.Telephony.Error.InvalidState
signal state=disconnected
```

- zbus 6.6.0 API notes learned from the compile errors: `connection::Builder::address`, `.name` and `.serve_at` are not `Result`-returning, and `#[proxy(...)]` rejects `gen_blocking`. The first value of a property-change stream was the current value, not a change, so the client must skip it.
- CI: the Linux runner has `dbus-daemon`, so the test spawns it with `dbus-daemon --session --print-address --fork` (or uses `dbus-run-session`) and passes the address to both sides; no session bus of the runner is touched. On a developer machine with a real `org.pipewire.Telephony` running (like this host), a private bus avoids the name clash.
- Contract test between the mock and the real interface: compare the mock's introspection XML with the XML embedded in `libspa-bluez5.so`; the strings are extractable with `strings` (done by hand here, not automated).

### Rust client prototype (WP-0.S4c, 2026-12-21)

- `spikes/S4/desktop/`: a zbus 6.8.0 client whose `subscribe()` returns a `Stream` of typed events (service appeared or gone, audio gateway added or removed, call added with line identification, call state changed, call removed), `answer` and `hang_up` on `Call1`, and the typed `InvalidState` error in both wire forms. Owner changes and the snapshot race are decided by a pure function (`owner_decision.rs`) with unit tests. Review: `docs/plan/reviews/WP-0.S4c.md`.
- Tested against a zbus mock on a private `dbus-daemon --nofork --print-address --config-file=<minimal config without service directories> --address=unix:path=<temporary directory>/bus`; 36 tests, repeated runs stable. A read-only probe on this host (PipeWire 1.4.2, no phone): service present, `GetModems` returns 0 modems.
- Linux rows now measured (M) against the mock: incoming call with number and state, answer, answer on an active call (InvalidState), hang up, gateway loss, service loss and return. Still for checkpoint H3: a real phone over Bluetooth, real call objects, audio routing.
- For WP-6.3: signals queued during a snapshot apply after it (state briefly stale); the zbus `MessageStream` queue limit and overflow behaviour are unexamined (set `max_queued` and test a burst).

## Windows 10 and 11

### What the platform offers

| API | What it gives | Capability | Source |
|---|---|---|---|
| `Windows.ApplicationModel.Calls.PhoneLineTransportDevice` | The Bluetooth device that carries a phone line ("currently only supported for use with bluetooth devices"). Members: `GetDeviceSelector`, `FromId`, `RequestAccessAsync`, `RegisterApp`, `IsRegistered`, `Connect(Async)`, `AudioRoutingStatus`, `InBandRingingEnabled`. Windows 10 1903 (10.0.18362) and later | `phoneLineTransportManagement` on `RequestAccessAsync` and `RegisterApp` | [W1], [W2], [W3] |
| `PhoneLine` | Line from the registered transport (`TransportDeviceId`), `GetAllActivePhoneCalls`, `Dial` | listed as `phoneCallHistory` and `phoneCallHistorySystem` on the class page | [W4] |
| `PhoneCall` | `AcceptIncoming`, `RejectIncoming`, `End`, `Hold`, `Mute`, `SendDtmfKey`, property `Status`, event `StatusChanged`, `AudioDevice` (PC or phone). Windows 10 2104 (build 20348) and later | `phoneCall` | [W5] |
| `PhoneCallManager` | `IsCallActive`, `IsCallIncoming`, `CallStateChanged` | `phoneCallHistory`, `phoneCallHistorySystem` listed | [W6] |
| `VoipCallCoordinator` | For apps that make their own VoIP calls; cannot see a phone's cellular calls | | [W7] |

The documentation says registration is required to see the line: "Registration is necessary in order to see the PhoneLine for this PhoneLineTransportDevice. Registration is per user" ([W3]). So the app acts as the hands-free unit for that phone: it receives call state, answers, rejects, and (with `PhoneCall.AudioDevice`) can move the audio to the PC.

Capability class. `phoneCall` is in the general-use list. `phoneLineTransportManagement` ("allows apps to manage system devices responsible for phone line connectivity") is in the restricted capability list ([W8]). The page says restricted capabilities need Store approval, but "you can sideload apps that declare restricted capabilities without needing to receive any approval". Capabilities exist only for packaged apps (package identity). A Tauri NSIS or MSI installer has no identity, so the app would need an MSIX package or a sparse package with an external location.

### Evidence from real attempts (none confirmed by Microsoft)

| Report | Date | Result |
|---|---|---|
| Sefirah, a third-party Windows app that links an Android phone, MSIX 3.2.0 on Windows 11 21H2 (22000.2538). GitHub issue 328 | opened 2026-11-27, maintainer reply 2026-11-28 | `RegisterApp` works and calls with two-way audio work, provided the Windows privacy setting "Phone calls" is Allow. With it set to Deny, `RequestAccessAsync` still returned `Allowed`, but `IsRegistered()` stayed false and `RegisterApp` once returned `E_ACCESSDENIED` ([G1]) |
| Microsoft Q&A, identity-bearing .NET Framework desktop app with external-location package, Windows build 26300, manifest has `phoneLineTransportManagement` and `phoneCall` | 2026-10-08 | `RequestAccessAsync` returned `DeniedBySystem` while `DeviceAccessInformation` said Allowed. A Microsoft moderator replied that no public source documents the caller contract and no ETW provider explains the denial ([Q1]) |
| Microsoft Q&A, C++/WinRT and Qt app, sparse package, Windows 11 build 26300 | 2026-10-18 | `RequestAccessAsync` returned `Allowed`, `RegisterApp` made no error but `IsRegistered()` stayed false, `RegisterAppForUser` gave `E_ACCESSDENIED`, `ConnectAsync` returned false. Without package identity `RequestAccessAsync` returned `DeniedBySystem`. A moderator could not confirm that the API is limited to Microsoft apps ([Q2]) |
| Earlier Microsoft Q&A threads (several, 2023 to 2025) | | `DeniedBySystem` on Windows 11 while the same code worked on Windows 10 22H2 ([Q3], search summary only, threads not read in full) |
| A registered device belongs to one app: the Sefirah maintainer notes `DeniedBySystem` when another app has already registered the device | 2026-11-28 | If Phone Link is installed and paired for calls, it may hold the registration ([G1], secondhand) |

Phone Link itself needs Windows 11 or Windows 10 May 2019, Android 10 or later, and a Bluetooth connection for calls ([W9]); it is the Microsoft app that uses this stack. No public API controls Phone Link.

Conclusion. A third-party app can, in the documented API, act as the hands-free unit and control calls from the paired phone. What blocks it is not a published restriction but a mix of: a restricted capability, package identity, one registration per phone, a Phone calls privacy switch, and unexplained failures on newer Windows 11 builds. CALLS.md says the API "needs a restricted capability and refuses third-party apps". That statement is stronger than the evidence: the capability is restricted but sideloadable, the documentation does not say third-party apps are refused, and one third-party app is reported working on Windows 11 21H2. This needs the architect's decision (conflict with CALLS.md, which ranks as a feature document under the sources-of-truth order). My recommendation: keep v2.0 "Windows remote control only" (D-29, Q-08) because it works on every Windows build with no packaging change; record the PhoneLineTransportDevice route as a possible later feature behind a real-hardware test on Windows 10 22H2, Windows 11 23H2 and a current Windows 11 build, with an MSIX or sparse package.

Fallback behavior that needs nothing from Windows: the phone reports `callState` over the WDT session; the computer shows an incoming-call notification with the number or contact name; Answer and Hang up buttons send `callCommand` to the phone, which acts through its own APIs (Android section, WP-0.S4a). Audio stays on the phone or its headset.

### Not checked on Windows

- No Windows machine was available: nothing above was run.
- Whether an unpackaged Tauri build can use `PhoneLine` and `PhoneCall` for lines it did not register (the `phoneCall` capability needs a package).
- Whether Windows 10 22H2 and Windows 11 23H2 and later behave the same.
- The deny reasons behind `DeniedBySystem` on build 26300.

## Android

Added by WP-0.S4a.

## Sources

PipeWire and BlueZ
- [P1] PipeWire NEWS: https://gitlab.freedesktop.org/pipewire/pipewire/-/raw/master/NEWS (1.3.82, 1.4.0, 1.5.81); tags list https://gitlab.freedesktop.org/api/v4/projects/pipewire%2Fpipewire/repository/tags (1.6.12, 2026-11-26). Checked 2026-12-14.
- [P2] `spa/plugins/bluez5/telephony.c` at tags 1.4.0, 1.4.2, 1.6.12 and master: https://gitlab.freedesktop.org/pipewire/pipewire/-/raw/<tag>/spa/plugins/bluez5/telephony.c. Checked 2026-12-14.
- [P3] WirePlumber template: https://gitlab.freedesktop.org/pipewire/wireplumber/-/raw/master/src/config/wireplumber.conf.d.examples/bluetooth.conf ; `bluez5-dbus.c` and `backend-native.c` in the same directory as [P2]. Checked 2026-12-14.
- [P4] https://gitlab.freedesktop.org/pipewire/pipewire/-/raw/master/spa/plugins/bluez5/README-Telephony.md and the 1.4.0 copy. Checked 2026-12-14.
- [P5] Installed `/usr/lib/x86_64-linux-gnu/spa-0.2/bluez5/libspa-bluez5.so` (libspa-0.2-bluetooth 1.4.2-1) and live `busctl --user` introspection of `org.pipewire.Telephony` on this host, 2026-12-14.
- [P6] `spa/plugins/bluez5/backend-bluez-telephony.c` (master only) and its commit history, 2026-12-14.
- [B1] BlueZ ChangeLog: https://raw.githubusercontent.com/bluez/bluez/master/ChangeLog. Tag dates from https://api.github.com/repos/bluez/bluez/git/ref/tags/<version>: 5.85 2025-11-21, 5.86 2026-02-08, 5.87 2026-07-03, 5.88 2026-11-05. Checked 2026-12-14.
- [B2] BlueZ main.conf `Experimental` option: https://raw.githubusercontent.com/bluez/bluez/master/src/main.conf
- [B3] https://raw.githubusercontent.com/bluez/bluez/master/doc/org.bluez.Telephony.rst and `org.bluez.Call.rst`
- [B4] https://raw.githubusercontent.com/bluez/bluez/master/profiles/audio/hfp-hf.c (`.experimental = true`) and `telephony.c`
- Versions: https://sources.debian.org/api/src/<package>/, https://archlinux.org/packages/search/json/, https://bodhi.fedoraproject.org/updates/ (releases F45, status stable). Checked 2026-12-14.
- Mock probe: scratch crate with zbus 6.6.0, run on a private bus with `dbus-run-session`, 2026-12-15. Not in the repository.

Windows
- [W1] https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.calls.phonelinetransportdevice (updated 2024-10-15). Checked 2026-12-15.
- [W2] https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.calls.phonelinetransportdevice.requestaccessasync
- [W3] https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.calls.phonelinetransportdevice.registerapp
- [W4] https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.calls.phoneline
- [W5] https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.calls.phonecall
- [W6] https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.calls.phonecallmanager
- [W7] https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.calls (namespace page, 2024-03-11)
- [W8] https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/app-capability-declarations (updated 2026-12-03)
- [W9] https://support.microsoft.com/en-us/windows/apps/phonelink/setting-up-calls-in-the-phone-link
- [G1] https://github.com/shrimqy/Sefirah/issues/328
- [Q1] https://learn.microsoft.com/en-us/answers/questions/6030086/phonelinetransportdevice-requestaccessasync-return
- [Q2] https://learn.microsoft.com/en-us/answers/questions/6041632/phonelinetransportdevice-registerapp-has-no-effect
- [Q3] https://learn.microsoft.com/en-us/answers/questions/1663702/deniedbysystem-returned-when-i-was-used-phonelinet and related threads found by web search 2026-12-15 (summary only)
