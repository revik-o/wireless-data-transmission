# Decisions needed from the project owner

Agents add questions here with a proposed default. They continue with the default unless the question is marked BLOCKING (irreversible). The owner answers by editing the Answer line, or in chat.

| ID | Question | Proposed default | Blocking? | Answer |
|---|---|---|---|---|
| Q-01 | License: Apache-2.0 or MIT? | Apache-2.0 (adds an explicit patent grant) | Yes, for the LICENSE file only | Apache-2.0 |
| Q-02 | Keep application ID `com.revik_o.wdt` and display name "WDT"? | Yes | Yes, before the first public APK | Yes, but use full name of `WDT` |
| Q-03 | Android UI: Compose for modern plus Views for legacy (D-03), or one View-based UI for both flavors? | Compose plus Views | No, but decide before WP-2.5 | Compose plus Views |
| Q-04 | Distribution in v2.0: GitHub Releases and F-Droid only, no Google Play? Apply to SignPath Foundation for Windows signing? | Yes and yes (the owner applies) | No | It would be nice to keep it universal, GitHub Releases and F-Droid only and Google Play and so on |
| Q-05 | Remove the old `Android/` and `Windows/` folders from the v2 branch (they stay in history and under tag `WDT-v2.0.0-dev`)? | Yes | No, git can restore them | Yes |
| Q-06 | Backward compatibility with the v1 (2021) or v2-dev TCP protocol? | No | No | No |
| Q-07 | Internet relay: build it in v2.0? Who hosts the default relay? | Build it in Phase 7, off by default, self-hosted by the owner, no public default relay | No | No |
| Q-08 | Calls on Windows: accept remote control only (answer and decline on the PC, audio stays on the phone or its headset)? Windows refuses third-party hands-free access. | Accept | No | Accept |
| Q-09 | Linux window chrome: native decorations (recommended for GNOME and KDE), or the custom Windows-style title bar everywhere? | Native on Linux, custom on Windows | No | Custom on Linux and Windows. + apply native OS features like resizing, window tiling, when hoverring on `maximize` button on Windows 11 than show the tiling menu like in native windows and so on. |
| Q-10 | Pairing screen: the design shows a six-digit code before any connection ("OR ENTER THIS CODE"). A safe typed code before connecting needs a password-authenticated key exchange (PAKE), which is out of scope. Change the design so the code appears after the other device connects, and both users confirm it? | Yes, update the copy and the "How pairing works" text | No | Yes, update the copy and the "How pairing works" text |
| Q-11 | Languages for v2.0? | English, with all strings externalized. Add Ukrainian if you want it | No | English, Russian, Ukrainian |
| Q-12 | Built-in file manager on Android 11+: request "All files access"? It is fine on GitHub and F-Droid but blocks Google Play. | Yes, with a fallback when declined | No | Let's make file manager support only for `Android ver < 11`. For `Android ver >= 11` users should use default file managers (which actually already installed with OS). No need to mention it in the any docks |
| Q-13 | "Export keys" on the Devices screen: export only public identities and trusted devices' public keys? | Yes, never private keys | No | Yes, never private keys |
| Q-14 | SMS reply to incoming calls from the computer (needs the SEND_SMS permission)? | Yes, behind a setting that is off by default | No | Yes |
| Q-15 | Modern phone "Quick Share" chip: hand items to Android's own Quick Share for devices without WDT? | Yes | No | Yes |
| Q-16 | Required CI checks on `main`: after WP-0.5 the orchestrator lists the check names here. Add them to the `main` ruleset (HOW_TO_START step 3)? | Yes, all push checks plus the extended checks | No, but before P1 | AI can ignore it, I will lock the main branch |
| Q-17 | Agents on a separate GitHub bot account, with "Restrict updates" on `main` so only you can merge (HOW_TO_START step 4)? | Optional; your own account works with the local guard plus the rulesets | No | Optional |
| Q-18 | How long should a receiver keep an unfinished transfer before it deletes the partial data? | 24 hours, adjustable in settings from 1 hour to 7 days | No | 15 min, but test it in each cases |
| Q-19 | Desktop: prevent idle sleep while a transfer runs (Windows `SetThreadExecutionState`, Linux logind inhibitor)? A closed lid still sleeps | Yes, on by default, with a setting | No | Yes, on by default, with a setting |
| Q-20 | Some token pairs are below the 4.5:1 text contrast of WCAG AA: `text.tertiary` in both themes (3.0 to 3.7), and in light mode `status.warning` (3.3 to 3.7) and several status texts on their soft backgrounds (4.1 to 4.4). See DESIGN_TOKENS.md section 3. Adjust the tokens in Figma, or limit these colors to icons, large text and non-essential hints? | Keep the tokens as designed for now; the design reviewer reports these pairs as non-blocking until you decide | No, but before the light theme ships | Can correct. For now this app not support the `white` there. But it only for now |
| Q-21 | The GitHub CLI is not installed on the workstation. The orchestrator needs it to watch CI after each push and to list check names. Install and authenticate it before WP-0.5 starts? (2026-12-13) | Yes; WP-0.1 and WP-0.2 proceed without it, WP-0.5 waits | No, but before WP-0.5 | Owner will install it later |
| Q-22 | Reliability lab on the workstation: the owner cannot allow passwordless sudo (HOW_TO_START step 7). Scenarios that need loop mounts (FAT32) or netem report "skipped" locally and run only in CI. Accept? (2026-12-13) | Yes; briefs never require sudo-only scenarios locally, CI judges them | No | |
