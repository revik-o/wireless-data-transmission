# Planning research (2026-12-13)

Facts checked while writing the plan, with sources. They drove the decisions in `docs/architecture/DECISIONS.md`. Agents re-verify anything older than three months before relying on it.

## Android

| Finding | Effect on the plan | Source |
|---|---|---|
| New AndroidX releases default to minSdk 24, updated yearly; older artifacts keep their lower minSdk | Two flavors: legacy with pinned AndroidX, modern with latest (D-03) | https://developer.android.com/jetpack/androidx/versions |
| Android 17 enforces local network protection for apps targeting API 37: LAN access blocked until `ACCESS_LOCAL_NETWORK` (NEARBY_DEVICES group) is granted; apps targeting 36 or lower keep implicit access | Permission flow in WP-2.2, spike WP-0.S2 | https://developer.android.com/privacy-and-security/local-network-permission |
| Android 15+: `dataSync` foreground services limited to 6 hours per 24 hours | Use the `connectedDevice` type (D-23) | https://developer.android.com/develop/background-work/services/fgs/timeout |
| `TelecomManager.acceptRingingCall()` added in API 26 and `endCall()` in API 28; both deprecated in API 29; they need `ANSWER_PHONE_CALLS` | Calls capability matrix (CALLS.md) | https://developer.android.com/sdk/api_diff/29/changes/android.telecom.TelecomManager |
| Android 17 behavior changes include app memory limits, certificate transparency by default, and contacts provider column restrictions for apps targeting 37 | Platform matrix items to verify | https://developer.android.com/about/versions/17/behavior-changes-all and https://developer.android.com/about/versions/17/behavior-changes-17 |
| AGP 9.x is current (9.5.0, October 2026) with built-in Kotlin; compileSdk 37 needs AGP 9.1.1 or later | Build skeleton WP-0.3 | https://developer.android.com/build/releases/gradle-plugin and https://docs.flutter.dev/release/breaking-changes/android-build-tool-minimum-versions |
| Multidex is still documented for minSdk 20 and lower | Legacy flavor uses `androidx.multidex` | https://developer.android.com/build/multidex |
| Google announced a Quick Share SDK for Android and iOS for the first half of 2027 | Possible future replacement for the Quick Share chip hand-off (D-18) | https://9to5google.com/2026/11/02/quick-share-sdk-apps/ |

## Toolchains and libraries

| Finding | Effect | Source |
|---|---|---|
| NDK r26 and later support only API 21+; Rust's Android support follows the current LTS NDK | No Rust or NDK on Android (D-05) | https://doc.rust-lang.org/rustc/platform-support/android.html |
| Current Conscrypt releases support Android API 21+ ("Lollipop or later") | No TLS stack bundled for KitKat; Noise instead (D-06) | https://github.com/google/conscrypt |
| Metro, a compile-time DI framework built as a Kotlin compiler plugin, reached its first stable release (1.0) in May 2026 | DI choice (D-10) | https://zacsweers.github.io/metro/ |
| Kotlin 2.5.0 released on 2026-12-02 | Version baseline | https://kotlinlang.org/docs/releases.html |
| Tauri 2.12 announced | Version baseline | https://v2.tauri.app/blog/ |
| Angular 22 released in June 2026; Angular moved to yearly majors, v23 expected June 2027 | Version baseline | https://angular.love/angular-new-release-cycle-release-schedule-change-explained |
| The existing v2 prototype built with minSdk 19 using appcompat 1.6.1, material 1.12.0, core-ktx 1.13.1, activity 1.9.3, constraintlayout 2.1.4 | Starting candidates for `legacyLibs` pins, to be verified | `Android/gradle/libs.versions.toml` on `main` |

## Calls on the computer

| Finding | Effect | Source |
|---|---|---|
| Windows `PhoneLineTransportDevice` (Bluetooth hands-free) needs the restricted capability `phoneLineTransportManagement` and an MSIX package; developers report `DeniedBySystem` on Windows 11 22H2 | Windows gets remote control only (D-14) | https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.calls.phonelinetransportdevice and https://github.com/BestOwl/MyPhone/issues |
| PipeWire supports the `hfp_hf` role and exposes a Bluetooth telephony D-Bus service (`org.pipewire.Telephony`) with answer and hang-up on call objects | Linux call audio (WP-6.3) | https://pipewire.pages.freedesktop.org/wireplumber/daemon/configuration/bluetooth.html |
| BlueZ has an experimental `org.bluez.Telephony1` and `org.bluez.Call1` API with Answer and Hangup | Alternative Linux path | https://man.archlinux.org/man/org.bluez.Call.5.en |

## Desktop integration and distribution

| Finding | Effect | Source |
|---|---|---|
| GNOME's compositor does not support the data-control protocol; only the focused app receives clipboard events on GNOME Wayland | GNOME fallback in CLIPBOARD.md | https://gitlab.gnome.org/GNOME/mutter/-/issues/1602 |
| `ext-data-control-v1` is the standardized successor of `wlr-data-control` | Wayland monitoring on KDE and wlroots | https://wayland.app/protocols/ext-data-control-v1 |
| Windows Share target and Windows 11 context menu entries need package identity (MSIX or a sparse package); Microsoft documents a Tauri path with the winapp CLI | Phase 5 optional WP-5.5 | https://learn.microsoft.com/en-us/windows/apps/dev-tools/winapp-cli/guides/tauri |
| SignPath Foundation gives open source projects free code signing certificates | Windows signing plan (D-17) | https://signpath.org/ |

## Quick Share compatibility

| Finding | Effect | Source |
|---|---|---|
| rquickshare (Rust, Tauri) is GPL-3.0 | Must not be copied (D-18) | https://aur.archlinux.org/packages/r-quick-share-git |
| NearDrop documents the protocol and is released under the Unlicense | Clean-room source (D-18) | https://github.com/grishka/NearDrop |

## Claude Code

| Finding | Effect | Source |
|---|---|---|
| Subagent `model` accepts `sonnet`, `opus`, `haiku`, `fable`, a full model ID, or `inherit`; frontmatter also supports `effort`, `isolation: worktree`, `permissionMode`, `disallowedTools`, `hooks`, `skills`, `initialPrompt` | Agent definitions in `.claude/agents/` | https://code.claude.com/docs/en/sub-agents |
| Subagent worktrees branch from the default branch unless `worktree.baseRef` is `head` | Not used: D-24 allows no worktrees; `EnterWorktree` is denied | https://code.claude.com/docs/en/worktrees |
| Hook input carries `agent_type` for tool calls inside a subagent and for sessions started with `--agent`; PreToolUse exit code 2 blocks the call | The branch guard applies lanes and the committing-agent rule per agent | https://code.claude.com/docs/en/hooks |
| GitHub-hosted runner jobs stop after 6 hours of execution time | Nightly soak limited to 5 hours; 12-hour soak on the owner's workstation | https://docs.github.com/en/actions/reference/usage-limits-billing-and-administration |
| `Network.bindSocket(Socket)` exists from API 21, `bindSocket(DatagramSocket)` from API 22, `bindSocket(FileDescriptor)` from API 23 | Android socket binding rules in ANDROID_PLATFORM_MATRIX.md | https://developer.android.com/reference/android/net/Network |
| Toxiproxy (Shopify, MIT) offers latency, down, bandwidth, slow_close, timeout, reset_peer, slicer and limit_data toxics | Fault injection in the lab | https://github.com/Shopify/toxiproxy |
| `turmoil` (tokio-rs, MIT) runs simulated hosts and network deterministically in one thread, with an unstable simulated file system | Candidate for the Rust simulation layer, evaluated in WP-0.7 | https://docs.rs/turmoil |
| Repository rulesets: `pull_request` with `allowed_merge_methods`, `non_fast_forward`, `deletion`, `required_status_checks`, bypass actors | `tools/github/rulesets/` | https://docs.github.com/en/rest/repos/rules |
| `PostToolUse` hooks with exit code 2 show stderr to Claude; `SubagentStop` exit code 2 keeps the subagent working | Style gate hooks | https://code.claude.com/docs/en/hooks |
| Agent teams are experimental and use significantly more tokens; subagents fit focused tasks that report back | Plan uses subagents, teams disabled | https://code.claude.com/docs/en/agent-teams |
| Figma remote MCP server: `claude mcp add --transport http figma https://mcp.figma.com/mcp`; call limits depend on plan and seat | FIGMA_HANDOFF.md | https://developers.figma.com/docs/figma-mcp-server/remote-server-installation and https://developers.figma.com/docs/figma-mcp-server/rate-limits-access/ |
