# R-5: Keeping the desktop awake during a transfer

Owner: `wdt-researcher`. Task FU-3. Checked 2026-12-13. Feeds D-36 and the desktop transfer service.

Nothing here was run on a laptop. Windows facts come from Microsoft Learn; Linux facts from the systemd manual pages, the portal documentation and the GNOME and KDE source.

## Summary

| Question | Finding | Confidence |
|---|---|---|
| Windows: `PowerCreateRequest` plus `PowerSetRequest(PowerRequestSystemRequired)` | Correct API for D-36 (Windows 7 and later, desktop apps). Two limits from Microsoft that D-36 does not state: (a) on Modern Standby systems on battery, system-required requests are terminated 5 minutes after the system sleep timeout expires; (b) power requests are terminated when the user puts the system to sleep (power button, lid close, Start menu Sleep) | High (primary source). Behavior on the owner's ThinkPad is unverified |
| Linux: block idle suspend but not lid close or explicit suspend | A logind `idle` inhibitor (mode `block`) does exactly that: it stops automatic idle handling, and lid close and explicit suspend are not blocked (`LidSwitchIgnoreInhibited=yes` is the default, so `sleep` and `idle` locks are even ignored for the lid). But the desktop environments decide auto-suspend themselves, so take the lock through the portal (`Inhibit` with flags Suspend and Idle, value 12) and keep a direct logind `idle` lock as the fallback when no portal answers | High for logind; medium for the desktop environments (GNOME and KDE source read; nothing run) |
| What not to use | A logind `sleep` lock in `block` mode blocks explicit suspend requests from unprivileged users, including the user's own suspend request; it is wrong for D-36. `handle-lid-switch` takes over lid handling and would stop the laptop from suspending on lid close only if nobody else handles it; it is wrong as well | High |

## 1. Windows

### API

- `PowerCreateRequest(REASON_CONTEXT*)` returns a handle; `CloseHandle` frees it. Windows 7 and later, desktop apps only [W1].
- `PowerSetRequest(handle, PowerRequestSystemRequired)`: "The system continues to run instead of entering sleep after a period of user inactivity." `PowerClearRequest` decrements the count. Microsoft's guidance: put a localized reason string in `REASON_CONTEXT`, call `PowerSetRequest` immediately before the scenario, clear it as soon as the scenario ends, and clean up before the process exits [W2].
- `PowerRequestDisplayRequired` keeps the screen on and also needs `PowerRequestSystemRequired` taken. WDT does not need the display, so it takes only `PowerRequestSystemRequired`, which lets the screen turn off.
- `PowerRequestExecutionRequired` ("the calling process continues to run instead of being suspended or terminated by process lifetime management") is a separate type for Modern Standby; it implies system-required only on S3 systems [W2].

### Modern Standby (the ThinkPad question)

Exact text from the Remarks of `PowerSetRequest` [W2]:

- "On Modern Standby systems on DC power, system and execution required power requests are terminated 5 minutes after the system sleep timeout has expired."
- "Except for PowerRequestAwayModeRequired on Traditional Sleep (S3) systems, power requests are terminated upon user-initiated system sleep entry (power button, lid close or selecting Sleep from the Start menu)."

Consequences:

1. Idle sleep on a battery-powered Modern Standby laptop is not blocked forever. After the sleep timeout plus 5 minutes the system may enter standby even during a transfer. On AC power the request keeps working as documented. A transfer that needs more than that on battery must tell the user to plug in, or keep the screen on with `PowerRequestDisplayRequired` (the display timeout is shorter than the sleep timeout, so this only helps while the display stays on; behavior not verified).
2. Lid close and the Start menu Sleep command always win, which is the wanted behavior in D-36 ("not lid close or explicit suspend").
3. D-36 should add a UI or log line: "the system may sleep after N minutes on battery". Whether to expose it is a product decision.
4. The test on the owner's ThinkPad: run a long transfer on battery with the sleep timeout set to 1 minute and note when the system sleeps (expected: about 6 minutes). Whether the ThinkPad uses Modern Standby or S3 can be read from `powercfg /a` (which reports "Standby (S0 Low Power Idle)" or "Standby (S3)"). Not run here.
5. The alternative `SetThreadExecutionState(ES_SYSTEM_REQUIRED | ES_CONTINUOUS)` was not checked in this task; `PowerSetRequest` is the documented per-request API with a reason string and is what D-36 chose.

## 2. Linux

### Inhibitor types (logind)

From the systemd inhibitor lock documentation and `systemd-inhibit` [L1, L2]:

| Lock | Effect | Use for WDT |
|---|---|---|
| `idle` (block only) | Keeps the system from entering idle mode, which "can lead to automatic system suspend or shutdown depending on configuration" | Yes. Blocks automatic suspend and the idle action |
| `sleep` (block or delay) | Blocks or delays suspend and hibernate requests from unprivileged users; "explicit requests", automatic suspends are governed by `idle` | No in block mode. It would block the user's own Suspend command. A `delay` lock is the mode for saving state before sleep (see the transfer-reliability design; not part of D-36) |
| `handle-lid-switch` (block only) | Stops logind from handling the lid; external code must handle it | No |

`logind.conf` [L3]:

- `IdleAction` (default `ignore`) runs only when all sessions are idle and "no idle inhibitor lock is active".
- `LidSwitchIgnoreInhibited` (default `yes`): the lid switch does not respect inhibitor locks by default; with `yes` the `shutdown`, `reboot`, `sleep` and `idle` locks are ignored for the lid; only the low-level `handle-lid-switch` lock is always honored. `HandleLidSwitch` default is `suspend`. So an `idle` lock cannot stop the lid action under the default configuration. If an administrator sets `LidSwitchIgnoreInhibited=no`, the `idle` and `sleep` locks would apply to the lid; this is a rare, explicit configuration and D-36 may document it as a known limit. This is the manual-page meaning; behavior was not tested.

### Desktop environments decide auto-suspend themselves

- GNOME: `gnome-settings-daemon` (power plugin) checks session inhibitors: the idle actions Blank, Shutdown and Interactive look for `GSM_INHIBITOR_FLAG_IDLE`; Suspend and Hibernate look for `GSM_INHIBITOR_FLAG_SUSPEND` "in addition to idle" [G1]. So a portal `Inhibit` with both Suspend and Idle (value 4 + 8 = 12) is required for GNOME; Idle alone is not enough for automatic suspend. The same file keeps a lid-switch inhibitor of its own, released when there is no external monitor, and the file shows no use of the app's inhibitors for the lid, which fits "lid close still suspends" (the full logic of that plugin was not read).
- KDE Plasma: the portal backend maps portal flag Suspend (4) to PowerDevil `InterruptSession` (1), "a.k.a. logind sleep", and Idle (8) to `ChangeScreenSettings` (4), "a.k.a. logind idle", through `org.kde.Solid.PowerManagement.PolicyAgent.AddInhibition`; closing the request calls `ReleaseInhibition` [K1]. As with GNOME, pass both flags.

### Portal Inhibit

- `org.freedesktop.portal.Inhibit.Inhibit(window, flags, options)`; flags: 1 Logout, 2 User Switch, 4 Suspend, 8 Idle; options `reason` and `handle_token`. Returns a Request handle; call `Request.Close()` to release. The page says nothing about lid close [P1].
- `ashpd` 0.14.3 (MIT) has `InhibitFlags` with `Logout`, `UserSwitch`, `Suspend` and `Idle` in `src/desktop/inhibit.rs` (read 2026-12-13) [A1]. The same `zbus` connection can also read the XDG settings (R-4).
- Not verified: the portal is not present on a bare window manager or inside some minimal sessions, and in those a direct logind `Inhibit("idle", ...)` call on the system bus is the fallback; the returned file descriptor must stay open and is closed to release. Whether Xfce, Cinnamon and MATE honor the portal flags was not checked.

### Recommended design for D-36 (Linux)

1. Take the portal inhibition with flags `Suspend | Idle` and a user-visible reason (D-36 already needs a reason text) when the first transfer becomes active; release it when the last transfer ends, fails or is cancelled.
2. Also take a logind `idle` lock (block mode, `who` and `why` set) when the portal call fails.
3. Never take `sleep`, `handle-lid-switch`, or the key-handling locks.
4. Tests: a headless unit test with the request tracker as a pure state machine (count of active transfers → inhibitor held or released), and a manual check on GNOME and KDE: with an auto-suspend timeout of 1 minute the transfer keeps the machine awake; closing the lid and the Suspend menu entry still suspend.

## Conflicts with decisions

None. D-36 should add the Modern Standby 5-minute battery limit (Windows) and the Suspend plus Idle flag pair (portal) as implementation notes.

## New dependencies for the baseline

| Item | Version | License | Note |
|---|---|---|---|
| `ashpd` (optional portal client; `InhibitProxy`) | 0.14.3 (2026-11-21) | MIT | Also listed in R-4 |
| `windows-sys` or `windows` crate for `PowerCreateRequest` | already in the baseline for other Win32 work, version as in `VERSION_BASELINE.md` | MIT OR Apache-2.0 | `PowerCreateRequest`, `PowerSetRequest`, `PowerClearRequest` live in `Win32_System_Power`; the feature name was not checked |
| `zbus` (direct logind fallback) | as in the baseline | MIT | Not a new entry |

## Sources

- [W1] PowerCreateRequest: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-powercreaterequest (fetched 2026-12-13, page dated 2025-07-01)
- [W2] PowerSetRequest: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-powersetrequest (fetched 2026-12-13, page dated 2025-07-01)
- [W3] Modern Standby overview: https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/modern-standby (fetched 2026-12-13, page dated 2021-03-03; says lid close and the power button enter Modern Standby)
- [L1] systemd inhibitor locks: https://systemd.io/INHIBITOR_LOCKS/ (fetched 2026-12-13)
- [L2] systemd-inhibit: https://www.freedesktop.org/software/systemd/man/latest/systemd-inhibit.html (fetched 2026-12-13)
- [L3] logind.conf: https://www.freedesktop.org/software/systemd/man/latest/logind.conf.html (fetched 2026-12-13)
- [P1] Portal Inhibit interface: https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Inhibit.html (fetched 2026-12-13)
- [G1] GNOME settings daemon power plugin: https://gitlab.gnome.org/GNOME/gnome-settings-daemon/-/raw/main/plugins/power/gsd-power-manager.c (read 2026-12-13); GNOME session inhibitor flags: https://gitlab.gnome.org/GNOME/gnome-session/-/raw/main/gnome-session/gsm-inhibitor-flag.h
- [K1] KDE portal backend: https://invent.kde.org/plasma/xdg-desktop-portal-kde/-/raw/master/src/inhibit.cpp; PowerDevil policy agent: https://invent.kde.org/plasma/powerdevil/-/raw/master/daemon/powerdevilpolicyagent.h (read 2026-12-13)
- [A1] ashpd 0.14.3: https://static.crates.io/crates/ashpd/ashpd-0.14.3.crate (read 2026-12-13)
