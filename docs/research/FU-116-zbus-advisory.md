# FU-116: RUSTSEC-2026-0724 (zbus) in the desktop app

Checked 2026-12-28, about 09:45 UTC. Sources are listed at the end.

## Summary

- zbus **5.19.1** (MIT, released 2026-12-28 01:00 UTC) fixes the flaw [Z1][Z2]. No new plugin, no Tauri change and no code change are needed: `cargo update -p zbus --precise 5.19.1`.
- `cargo deny` **still reports the advisory on 5.19.1**, because the advisory lists only `>= 6.9.0` as patched [A1]. Pull request rustsec/advisory-db#3841, opened by the zbus maintainer on 2026-12-28 01:09 UTC, adds `^5.19.1`. It was open at the time of the check [A2].
- A second, unrelated failure has appeared: **`field-offset` 0.3.6, in the lock through `gtk` 0.19.0, is yanked** [F1], and `deny.toml` has `yanked = "deny"`. 0.3.8 (2026-12-27) fixes it.

## Releases

| Crate | In lock | Latest stable | Released | License | MSRV | Note |
|---|---|---|---|---|---|---|
| zbus 5.x | 5.19.0 | 5.19.1 | 2026-12-28 | MIT | 1.87 | Contains the fix [Z1] |
| zbus 6.x | none | 6.9.0 | 2026-12-26 | MIT | 1.89 | Contains the fix [A1] |
| tauri-plugin-single-instance | 2.5.5 | 2.5.5 | 2026-10-28 | Apache-2.0 OR MIT | 1.90 | Requires `zbus ^5.9`, `tauri ^2.12` [P1]. No stable release uses zbus 6 |
| field-offset | 0.3.6 (yanked) | 0.3.8 | 2026-12-27 | MIT OR Apache-2.0 | not stated | 0.3.4 to 0.3.7 are yanked [F1] |

API 19 and API 24+ do not apply: desktop only. All licenses are permissive.

## The plugin and zbus 6

- tauri-apps/plugins-workspace#3759 "fix(single-instance): update zbus to v6" (opened 2026-11-02) is open and unmerged, last updated 2026-12-08 [P2].
- The pending release pull request #3832 plans single-instance 2.6.0 (Tauri 2.13, MSRV 1.94, FreeBSD, a Windows message-only window). Its list does not include the zbus 6 change [P3].
- No date is announced for either. The unverified part: when they merge.
- The plugin 3.0.0-alpha.3 is a pre-release for Tauri 3 and also uses `zbus ^5.9` [P1].
- Our `tauri` 2.13.1 satisfies `^2.12`. No breaking change is involved in the recommended fix.

## Other users of zbus

Only `tauri-plugin-single-instance` uses `zbus` in `desktop/Cargo.lock` today.

| Planned user | Latest | zbus requirement [C1] |
|---|---|---|
| ksni through tray-icon (D-44) | ksni 0.4.0 (2026-12-24); tray-icon 0.29.0 (2026-12-23) requires `ksni ^0.3.9` | ksni 0.3.9: `^5`; ksni 0.4.0: `^6` |
| Portal and logind (D-46, D-47, direct use; `ashpd` not added) | zbus 6.9.0 | `^6`, our choice |
| tauri-plugin-notification, if adopted | 2.8.1 | `^5`, plus `notify-rust ^4.18` |
| tauri-plugin-opener, if adopted | 2.7.3 | `^5.9` |
| tauri-plugin-dialog / rfd 0.18.0 (in the tree) | | none |

Every `^5` consumer unifies on 5.19.1, so the tray brings no vulnerable copy. A lock with `zbus` 6 must take 6.9.0 or later.

## Risk for WDT

**Which bus.** The session bus only [P4]. WDT's planned system bus use (logind, D-47) is not in the code yet and would use zbus 6.

**What goes wrong.** zbus before the fix stops reading its connection when it receives one message with an unknown header field code, or (before 5.19.1) with an unknown header flag [Z1][A1].

**Who can send it.** Any peer allowed to send to the app. The default session bus policy allows every process of the same user to send to any name [D1]. CVSS 3.1 is `AV:L/PR:L`, availability only [A1]. Sandboxed applications behind `xdg-dbus-proxy`: not checked.

**Which buses pass it on.**

| Bus | Unknown header field | Unknown flag |
|---|---|---|
| dbus-daemon 1.12.x and older | passed on (no removal call in `bus/dispatch.c` of 1.12.20, 1.12.28) [D2] | passed on per [A1][Z1] |
| dbus-daemon 1.14.10, 1.16.2, 1.16.6 | removed [D2] | passed on [Z1] |
| dbus-broker v37 | accepted and ignored [D3], relayed as is [Z3] | passed on [Z1] |

So every current distribution can deliver a triggering message. Distribution versions [V1] to [V3]:

| Distribution | dbus-daemon | dbus-broker |
|---|---|---|
| Debian 12 / 13 | 1.14.10 / 1.16.2 (1.16.6 proposed) | 33 / 37 |
| Ubuntu 22.04 / 24.04 / 26.04 | 1.12.20 / 1.14.10 / 1.16.2 | 29 / 35 / 37 |
| Fedora 43 / 44 | 1.16.2 / 1.16.6 | 37 / 37 |

Fedora has used dbus-broker by default since Fedora 30 [V4]. The defaults of Debian and Ubuntu were not verified from a source here.

**What the user loses.** The hand-over only. The app keeps its bus name but no longer answers, so a second start cannot pass its arguments on: no window comes to the front, and after OS integration (WP-3.2) no "send with WDT" paths arrive. The second process then either fails at startup or waits, because the plugin treats a failed call as a setup error [P4]; which of the two was not tested. Transfers run over TCP and are not affected. Restarting the app restores the hand-over. A process that can send this message can already kill the app, so the practical severity is low.

## Options

| Option | Cost | Verdict |
|---|---|---|
| A. Update the lock to zbus 5.19.1 and field-offset 0.3.8; wait for advisory-db#3841 | Lock file only. Workflow stays red until the advisory changes | **Recommended** |
| B. Option A plus a dated ignore of RUSTSEC-2026-0724 | Needs a wdt-architect decision; turns green at once; the code is already fixed, so the entry only covers database lag | Only if #3841 is still open when a green run is needed |
| C. Own single-instance on zbus 6.9 or a Unix socket | New module, tests, Linux and Windows paths; an own transport was rejected before in DECISIONS.md ("replaces a maintained plugin") | Not justified |
| D. Depend on the #3759 branch by git | `deny.toml` has `allow-git = []`; unreleased code | Rejected |
| E. Another crate (`single-instance` 0.3.3, 2021) | Unmaintained for five years, no argument hand-over | Rejected |

Timing precedent: advisory-db#3837 (the original zbus advisory) was merged about nine hours after it was opened [A3]. This is no promise for #3841.

## What the work package changes

1. `desktop/Cargo.lock`: `cargo update -p zbus --precise 5.19.1` (moves `zbus_macros` too) and `cargo update -p field-offset`.
2. Review the lock diff. Cargo 1.100.1 also re-picked some `windows-sys` versions for other crates (0.61.2 to 0.52.0 or 0.101.0) and one `getrandom` (0.4.4 to 0.3.4) during these updates.
3. No change to `Cargo.toml`, source or `deny.toml`. The three zvariant ignores stay while zbus 5 is in the lock.
4. Run the desktop checks, then `cargo deny --locked check` after #3841 is merged.
5. `docs/architecture/SUPPLY_CHAIN.md`: the lock version of `zbus` named there (5.19.0).

Verified in a scratch copy of `desktop/` with both updates: `cargo check --locked -p wdt-desktop` on Linux succeeds; `cargo deny --locked check` reports only RUSTSEC-2026-0724 (bans, licenses, sources ok). Tests, clippy and the Windows target were not run.

## Sources

All read 2026-12-28.

- [A1] https://github.com/rustsec/advisory-db/blob/main/crates/zbus/RUSTSEC-2026-0724.md
- [A2] https://github.com/rustsec/advisory-db/pull/3841
- [A3] https://github.com/rustsec/advisory-db/pull/3837
- [Z1] https://github.com/z-galaxy/zbus/releases/tag/zbus-5.19.1
- [Z2] https://github.com/z-galaxy/zbus/pull/2267 ; source diff of https://static.crates.io/crates/zbus/zbus-5.19.1.crate against 5.19.0
- [Z3] https://github.com/z-galaxy/zbus/issues/2123
- [P1] https://index.crates.io/ta/ur/tauri-plugin-single-instance
- [P2] https://github.com/tauri-apps/plugins-workspace/pull/3759
- [P3] https://github.com/tauri-apps/plugins-workspace/pull/3832
- [P4] tauri-plugin-single-instance 2.5.5, `src/platform_impl/linux.rs`: https://static.crates.io/crates/tauri-plugin-single-instance/tauri-plugin-single-instance-2.5.5.crate
- [C1] https://index.crates.io/ entries of `ksni`, `tray-icon`, `notify-rust`, `tauri-plugin-notification`, `tauri-plugin-opener`, `rfd`
- [F1] https://index.crates.io/fi/el/field-offset ; https://crates.io/api/v1/crates/field-offset/0.3.6 (no yank message; the likely cause, not stated by the author, is https://github.com/Diggsey/rust-field-offset/issues/31)
- [D1] `/usr/share/dbus-1/session.conf` on a Debian 13 host
- [D2] https://gitlab.freedesktop.org/dbus/dbus/-/raw/dbus-1.16.6/bus/dispatch.c (and the same path for the tags named)
- [D3] https://github.com/bus1/dbus-broker/blob/v37/src/dbus/message.c
- [V1] https://sources.debian.org/api/src/dbus/ ; https://sources.debian.org/api/src/dbus-broker/
- [V2] https://api.launchpad.net/1.0/ubuntu/+archive/primary (getPublishedSources for `dbus`, `dbus-broker`)
- [V3] https://bodhi.fedoraproject.org/updates/ and https://mdapi.fedoraproject.org/ for `dbus`, `dbus-broker`
- [V4] https://fedoraproject.org/wiki/Changes/DbusBrokerAsTheDefaultDbusImplementation (tagged ChangeAcceptedF30)
