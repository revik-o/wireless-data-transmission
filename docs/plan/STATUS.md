# Status

Maintained by `wdt-orchestrator` after every commit. A fresh session must be able to resume from this file alone. All work is on `v2.0.0-AI-agents` (D-24).

- Last updated: 2026-12-22
- Current phase: 0, Foundations and spikes
- Next ready: WP-0.4h first (owner report: gray first frame on KDE Wayland, placeholder logo), then lane E: WP-0.5c, WP-0.6 after WP-0.5b; researcher batch FU-43, FU-46, FU-50
- Waiting for the owner: leftovers from WP-0.S5a in the owner's session (see Resume point); Q-32 before any Play upload
- Next checkpoint: H1, after Phase 2 (test-only); first promotion P1 after H2
- Promotion freeze: none
- In progress by lane: A none, B none, E WP-0.5e, docs none
- Lost session? Follow `RESUME.md`, starting from "Resume point" below.

## Token budget rules (OR-4, owner request 2026-12-15)

Outside code agents (Q-40). Copilot: `copilot -p "<prompt>" -C <repo> --allow-tool 'write(<absolute path>)' (one per briefed file) --allow-tool 'shell(npm run)' --allow-tool 'shell(npm test)' --deny-tool 'shell(git)' --deny-tool 'shell(npm install)' --deny-tool 'shell(npm i)' --deny-tool 'shell(npx)'`; non-interactive mode refuses everything else. Codex is run by the orchestrator with `codex exec -m gpt-6-luna --sandbox workspace-write -C <repo> -o <scratchpad file> "<prompt>"`; for Rust work add `--add-dir ~/.cargo` and tell Codex to call `/home/oleg-dev-2/.cargo/bin/cargo ... --offline` (Q-41 B, probe 2026-12-15: `cargo test` works). Gradle does not run in the Codex sandbox even with `--add-dir ~/.gradle`, because it needs a local network socket for file locks and the sandbox blocks all network; Android work goes to Copilot or a Claude engineer, not Codex. Routing: Rust mechanical work to Codex, frontend and Android small work to Copilot, protocol, crypto, pairing and reliability work to Claude engineers. Before the run, note `git rev-parse HEAD` and `git branch -a`; afterwards both must be unchanged, and `git status` must show changes only in the brief's paths. The brief repeats the hard rules (no git writes, no comments, full names, named lambda parameters), because Codex does not read CLAUDE.md.

The owner prefers slower progress over hitting usage limits. On 2026-12-21 (OR-5) a five-hour limit ran out after about one hour; the owner wants four to five hours of steady work instead, even if progress is slower. Every orchestrator session follows these:

1. One agent at a time. No engineer and reviewer in parallel, no docs agent next to an engineer.
2. Reviewer model by risk: `model: sonnet` for spikes, lane E tooling, scripts and documentation reviews; the default (opus) only for production code tagged protocol, security or reliability, and for phase exits.
3. A reviewer returns every finding at once, blocking and non-blocking, and the engineer fixes all of them in one pass unless a fix is large. Confirmation rounds check only the listed findings. For mechanical fixes (names, builders, wording) the orchestrator confirms with `git diff` and grep instead of another review round.
4. Design review only for production UI (Phase 2, 3 and later), never for spikes.
5. Size caps: a spike brief is at most M (800 changed lines). The engineer stops and reports before passing it, with what is left; the orchestrator splits. Production WPs follow the 1,500 line rule.
6. Reports stay under 40 lines: no pasted logs, only command, result and the failing excerpt.
7. Briefs cite document sections, not whole documents. Documentation follow-ups for the architect or researcher are batched, at most one request per phase step.
8. The orchestrator reads verdict lines and finding lists, never source files or full logs, and writes short messages to agents.
9. (OR-8, owner 2026-12-21: the owner runs sessions with auto-compaction, so the orchestrator continues in the same session and keeps the Resume point current instead of stopping after two WPs.) Long orchestrator sessions are expensive because every turn resends the whole conversation. After two committed WPs, or when the session has run long, the orchestrator updates the Resume point and stops with the fifteen-line summary, so the owner can start a fresh session (`claude --agent wdt-orchestrator`, then "continue").
10. Mechanical Rust work goes to Codex (Q-41 answer B: it may build and test with `--add-dir ~/.cargo`), small frontend and Android work to Copilot, as in the routing note above. Protocol, crypto, pairing and reliability stay with Claude engineers.
11. An interrupted agent is resumed with SendMessage when it is still reachable; a fresh agent is told which findings are already fixed.

## Resume point

Rewritten by the orchestrator after every delegation, report, verdict and commit. One line per open item: item, agent type, stage, uncommitted paths, next action.

- WP-0.4h 2822759, CI green; waiting only for the owner to confirm on KDE Wayland that the gray first frame is gone.
- WP-0.5c 946eeb1, CI green including the first Desktop extended run.
- WP-0.5d and WP-0.5d-fix done; emulator CI green (run 50883889010). Watch item: a warm run's emulator log should show "Successfully loaded snapshot". Owner cleanup: `~/.android/avd/WDT_CI_19.avd` and `.ini`, `~/.cache/wdt-ci-check`, scratchpad `d5`.
- WP-0.6d committed 2026-12-22 (design and performance docs, DS1 at `windowShown` on Linux); FU-57 closed. WP-0.FU60 committed (FU-60 closed; the emulator workflow runs on push only when its own file changes, so CI confirms it with the next emulator run; watch item: LegacyBundledFontsTest hang, if it recurs keep traces). WP-0.5e (FU-58, FU-59) delegated, lane E. Next: researcher batch (FU-43, FU-46, FU-50, FU-55); then the Phase 0 exit (architect drift check, whole-phase code review, reliability exit criteria, dependency refresh WP). Owner cleanup: `~/.android/avd/WDT_CI_19.avd` and `.ini`, `~/.cache/wdt-ci-check`, `~/.cache/wp06c-avd/`, `~/.cache/fu60-avd`, `~/.cache/fu60-tmp`, `/tmp/claude-1001/s/814461128545/scratchpad/avd/` (WP06C and FU60 AVDs).
- WP-0.5b committed 2026-12-21 as 7527d50, CI green on all five workflows (3 engineer rounds: findings, D-70 config, review fixes; code and security review approve). Next: watch CI, then architect batch 4 (OR-9 two phones and SMS, FU-53).
- Architect batch 2 done 2026-12-21: 6d1ab2f (D-68 copied files sync, D-69 Windows shell, Q-47 notes, PROTOCOL `clipboardContentKind` and 7.11); plan text applied (WP-1.1, 1.2, 1.10, 3.2, 4.1 to 4.4, 5.1, H3), owner questions Q-50 to Q-52.
- WP-0.S5b done 2026-12-21, 78bbe7d, style gate CI green. Session stopped by OR-5 rule 9 after the architect batch and WP-0.S5b.
- Architect batch done 2026-12-21: 833db49 (D-66, D-67); CLAUDE.md, README, MASTER_PLAN point 9 applied in the status commit. Owner questions Q-47 to Q-49.
- Owner's session still holds WP-0.S5a leftovers for the owner to decide: 12 `xdg-desktop-portal-kde` (pids 80828 80991 81097 81215 81405 81514 81623 81733 82446 82616 82785 82959), `gvfsd-trash` (65441), `/tmp/s5-*` folders, DrKonqi records of 2026-12-21 10:26 to 11:15.
- Next, in order (one agent at a time, OR-5): (1) lane E, one at a time after WP-0.5b: WP-0.5c (add FU-49 Windows spike job, optional), WP-0.6, then the OR-6 logo WP; FU-47 (manual checklist, test) can ride with WP-0.5c; researcher batch FU-43, FU-46, FU-50 when a docs slot fits;
- Untracked, not ours: `.idea/` (owner's IDE files; never commit; WP-0.5 adds it to `.gitignore`)

## Work packages

Status values: `todo`, `in-progress`, `in-review`, `blocked`, `done`.

| WP | Title | Owner | Depends on | Status | Commit SHA | Notes |
|---|---|---|---|---|---|---|
| 0.1 | Repository restructure | devops | | done | e44a4ab | no CI yet (WP-0.5); 1 review round, nits applied |
| 0.2 | Version baseline | researcher | | done | 1beebb8 | 2 review rounds; toolchain AGP 9.4.1 fallback, 9.5.3 candidate |
| 0.3 | Android build skeleton | android | 0.2 | done | 55d5a00 | 4 review rounds; no CI yet (WP-0.5); follow-up FU-12 |
| 0.3b | API 19 API-usage guard for JVM modules (D-56) | android | 0.3 | done | c07bb75 | 2 review rounds; found and fixed the API 24 `computeIfAbsent` in EventStream; no CI yet |
| 0.4a | Desktop skeleton: Rust workspace and IPC contract | rust | 0.2 | done | 3f92488 | 2 review rounds; no CI yet |
| 0.4b | Desktop skeleton: Angular frontend | angular | 0.4a | done | f17d721 | 3 review rounds; no CI yet |
| 0.4d | IPC contract guard per D-49 (was FU-7) | rust | 0.4b | done | 3ed35c0 | 2 review rounds; no CI yet |
| 0.4c | Desktop skeleton: Tauri app, D-57 startup order, IPC round trip | rust | 0.4a, 0.4b, 0.4d | done | 69d4957 | 3 code rounds, 3 security rounds (last narrow); D-59 point 7 corrected on the way; no CI yet |
| 0.3c | detekt type resolution in the Android gate (was FU-22) | android | 0.3, 0.3b | done | see log | 1 review round; follow-ups FU-30 |
| 0.3d | Android gate cleanup after WP-0.3c (was FU-30), Codex trial | codex | 0.3c | done | see log | 3 Codex runs (two compile errors reported as working), 1 Claude review round, approved |
| 0.4g | Frontend startup test cleanup after WP-0.4f (was FU-32), Copilot trial | copilot | 0.4f | done | see log | 2 Copilot runs, 2 Claude review rounds; Copilot tested its own work and its reports matched the reruns |
| 0.4f | Desktop skeleton: in-window splash and frontend handover (D-57) | angular | 0.4c | done | see log | 2 code, 2 design rounds, narrow security check; DS1-DS4 medians 118/215/246/434 ms (warm, X11, debug); no CI yet |
| 0.4h | Desktop splash: owner's logo from the first frame, no gray window (owner report) | rust | 0.4c, 0.4f, 0.4e | done | 2822759 | CI green (Desktop Windows, Desktop Linux, Style gate); 2 code rounds, 1 design round (sonnet), approve; Linux window hidden until `PageLoadEvent::Started` or 1,000 ms (D-57 point 5 fallback), `windowShown` mark; owner's logo in splash, title bar, icons; gray frame not reproduced without a GPU, owner to confirm; FU-57 |
| 0.4e | Desktop startup measurement (D-58) | test | 0.4c, 0.4f | done | see log | 2 review rounds; baseline DS1-DS4 medians 114/211/242/433 ms (release, Xephyr, software rendering); DS5 0 light frames |
| 0.5 | CI pipelines | devops | 0.3, 0.4 | split | | into 0.5a (push checks), 0.5b (supply chain), 0.5c (desktop extended: bundles, package check, CSP smoke), 0.5d (Android emulators, interop and reliability placeholders) |
| 0.5a | CI push checks: Android, desktop Linux and Windows, style gate | devops | 0.3d, 0.4g | done | 7c66e5b | CI: Android, Desktop Linux, Style gate green; Desktop Windows red (6 IPC tests use the Linux origin), fix is 0.5a-fix |
| 0.5a-fix | Windows CI: IPC tests use the Windows application origin | rust | 0.5a | done | eb8c567 | CI green on all three desktop workflows; Windows symlink tests ran (not skipped); real app start on Windows reached mainInterfaceInteractive with no CSP violation |
| 0.5b | CI supply chain: cargo deny, npm audit and licenses, Gradle license report | devops | 0.5a | done | 7527d50 | CI green (Android, Desktop Linux, Desktop Windows, Supply chain, Style gate); 3 engineer rounds; code and security review (sonnet) approve; round 3 fixes confirmed by diff (OR-5 rule 3); D-70; FU-53, FU-54 |
| 0.5c | CI extended checks, desktop: bundles (deb, rpm, NSIS, MSI), package check, CSP smoke | devops | 0.5a, 0.5b, 0.4h | done | 946eeb1 | CI green on all five workflows, Desktop extended run 50877210510 green on its three jobs (Windows installers, Linux packages, Windows shell spike); 2 engineer rounds; code review (round 1 changes, round 2 confirmed by grep and tests), security review approve (sonnet); 811 lines accepted; FU-49 and FU-56 done; FU-58 |
| 0.5d | CI extended checks, Android: emulators API 19 and 37, interop and reliability placeholders | devops | 0.5a, 0.5c | done | 5d29240 | first emulator run red on API 19 (KVM race), fixed by 0.5d-fix; 1 code review (sonnet) approve, round 2 fixes confirmed by grep; FU-47 done; FU-59 |
| 0.5d-fix | Emulator CI: KVM permission race on the API 19 job | devops | 0.5d | done | f3dc3a2 | emulator run 50883889010 green on API 19 and API 37; confirmed by diff (OR-5 rule 3); was: run 50882980995 red on API 19 (`test -w /dev/kvm` after udevadm trigger); API 37 green |
| 0.6 | Design token pipeline | devops | 0.3, 0.4 | split | | into 0.6a (colors, dimensions, typography, fonts, staleness check) and 0.6b (icons) |
| 0.6a | Design tokens: colors, dimensions, typography, fonts | devops | 0.5b, 0.4h, 0.5d-fix | done | see log | 2 engineer rounds (round 2 interrupted by the usage limit, resumed); code review (round 1 changes, round 2 confirmed by grep), design review approve (sonnet); about 1,730 hand-written lines accepted; new module `:design-fonts`; FU-60, FU-61 |
| 0.6a-fix | Frontend unit tests leak a loaded locale between spec files | devops | 0.6a | done | see log | `isolate: true` for unit tests; cause predates WP-0.6a (Angular caches translated templates per worker); confirmed by diff |
| 0.6c | Android launcher icons from the owner's logo (OR-6) | android | 0.4h, 0.6b | done | see log | code review approve; design review 2 rounds (sizing to the owner's proportions), approve (sonnet) |
| 0.5e | CI hardening: package policy checks (FU-58), shared Android SDK setup action (FU-59) | devops | 0.5c, 0.5d, 0.FU60 | in-progress | | lane E; tagged security; its emulator workflow change also confirms WP-0.FU60 in CI |
| 0.FU60 | Flaky API 19 instrumented tests (activity destroy about 46 s) | android | 0.6c | done | see log | cause: ActivityScenario `EmptyActivity` in the test APK's secondary dex on legacy multidex; one keep rule; code review approve (sonnet); FU-60 closed |
| 0.6d | Design and performance docs catch-up; DS1 ends at windowShown on Linux | devops | 0.6c, docs 3d464a1 | done | see log | code review 2 rounds (speculative trace platform removed), confirmed by tests and grep (sonnet); FU-57 closed |
| 0.6b | Design tokens: icons for Android and Angular | devops | 0.6a | done | see log | 2 engineer rounds; code review (round 1 changes: SVG validator bypass; round 2 confirmed by tests and grep), design review approve (sonnet); includes FU-61; `:design-fonts` renamed to `:design-resources` |
| 0.8 | Style gate fails closed without its parser; checked vs excluded counts (was FU-39) | devops | 0.5a | done | d740a9f | 4 review rounds (2 approvals, then post-approval hardening and a CI-case test fix); parser in git-ignored `tools/style-gate/.python-packages`; CI green incl. the new unit test step |
| 0.7 | Transfer reliability lab foundation | test | 0.5, 0.S3 | todo | | |
| 0.S1 | Spike: Noise on JVM and KitKat | android, rust | 0.3, 0.4 | done | b9fa1b3 | report docs/research/spike-S1-noise.md |
| 0.S1a | Spike S1: Rust snow peer and Rust throughput | rust | 0.4a | done | d187fa7 | 2 code rounds, security approve |
| 0.S1b | Spike S1: Kotlin Noise XX on JVM and API 19 | android | 0.3b, 0.S1a peer | done | b9fa1b3 | 2 code rounds, security approve; API 19 ChaCha about 2.8 MiB/s (R1) |
| 0.S2 | Spike: discovery and local network | android, rust | 0.3, 0.4 | done | | into 0.S2a (rust beacons, lane B) and 0.S2b (android, lane A); one shared beacon contract |
| 0.S2a | Spike S2: Rust beacons on Linux and Windows | rust | 0.4a | done | see log | 2 review rounds; IP_MULTICAST_ALL off, namespaces test without root; research note docs/research/spike-S2-discovery.md |
| 0.S2b | Spike S2: Android discovery sockets and API 37 local network permission | android | 0.3 | done | see log | 2 review rounds; security review skipped for spike code (no shipped surface, real beacon security is Phase 1). API 37 without ACCESS_LOCAL_NETWORK: UDP EPERM, TCP silent timeout, inbound silently dropped |
| 0.S3 | Spike: transfer throughput | rust, android | 0.S1 | done | | into 0.S3a (rust peer, lane B) and 0.S3b (kotlin JVM and emulators, lane A); one shared wire contract |
| 0.S3a | Spike S3: Rust throughput peer and Rust-to-Rust numbers | rust | 0.S1a | done | see log | 2 review rounds; recommends 8 MiB chunks, 2 streams (up to 4), flush per acknowledgement batch sized in bytes after Android results; D-07, D-26 unchanged |
| 0.S3b | Spike S3: Kotlin JVM and API 19/37 emulators against the Rust peer | android | 0.S3a | done | see log | 2 review rounds; API 19 limit is Bouncy Castle ChaCha20-Poly1305 at about 5.5 MiB/s per core (H1 on a real KitKat phone); recommends 8 MiB chunks, 2 streams, flush per 16 MiB batch per stream |
| 0.S4c | Spike S4: Rust telephony client against a mocked PipeWire bus | rust | 0.4, 0.S4b | done | see log | 2 review rounds; `GetModems` is `a{oa{sv}}` on PipeWire 1.4.2; Linux rows M against the mock, real phone H3 |
| 0.S4 | Spike: calls feasibility | android, rust, researcher | 0.3, 0.4 | done | | into 0.S4a (android), 0.S4b (research: PipeWire telephony, Windows hands-free), 0.S4c (rust mocked bus, after 0.4f) |
| 0.S4a | Spike S4: Android calls on API 19, 26, 37 | android | 0.3 | done | see log | 2 code rounds; matrix in spikes/S4/android/README.md goes to CALLS.md (architect, FU-27) |
| 0.S4b | Spike S4: Linux PipeWire telephony and Windows hands-free research | researcher | | done | see log | docs/research/spike-S4-calls.md; Windows stays remote control only; CALLS.md wording for the architect with the S4a matrix |
| 0.S5 | Spike: OS integration feasibility | rust, devops | 0.4 | split | | into 0.S5a (Linux file manager actions, clipboard monitoring) and 0.S5b (Windows shell entries, Send To, sparse package) |
| 0.S5a | Spike S5: Linux file manager actions and clipboard monitoring | rust | 0.4 | done | see log | 3 review rounds; the engineer touched the owner's session three times during development (see log); research note docs/research/spike-S5-os-integration.md |
| 0.S5b | Spike S5: Windows 11 shell entries, Send To, path forwarding, sparse package | rust | 0.4, 0.S5a | done | 78bbe7d | CI style gate green; 1 review round (sonnet), approve; 7 non-blocking findings carried to WP-5.1 (research note section 7); 848 lines without Cargo.lock, cap overrun accepted; Windows part in docs/research/spike-S5-os-integration.md |
| 0.S5c | Harden the spike private-session scripts (was FU-44) | rust | 0.S5a, 0.S6 | done | db8b0a4 | 1 review round (sonnet), approve; CI style gate green; non-blocking notes in reviews/WP-0.S5c.md for the WP-4.2 and WP-5.2 harnesses |
| 0.S6 | Spike: desktop window chrome | rust | 0.4 | done | 6a517a4 | 5 code rounds (naming the spike-excluded gate could not see), 2 design rounds; D-31 and D-46 hold on Linux, Windows rows H1; D-59 amendment pending (FU-40); research note docs/research/spike-S6-window-chrome.md; CI green |
| 1.1 | Protocol v1 final | architect | Phase 0 | todo | | |
| 1.2 | Conformance vectors | test | 1.1 | todo | | |
| 1.3 | Rust protocol, crypto, session | rust | 1.2 | todo | | |
| 1.4 | Kotlin protocol, crypto, session | android | 1.2 | todo | | |
| 1.5 | Discovery cores | rust, android | 1.3, 1.4 | todo | | |
| 1.6 | Rust transfer engine and storage | rust | 1.3 | todo | | |
| 1.7 | Kotlin transfer engine | android | 1.4 | todo | | |
| 1.8 | Clipboard, presence, call messages | rust, android | 1.6, 1.7 | todo | | |
| 1.9 | wdt-cli reference peer | rust | 1.6, 1.8 | todo | | |
| 1.10 | Interop suite and jvm-peer | test | 1.7, 1.9 | todo | | |
| 1.11 | Reliability simulation suites | test | 1.6, 1.7, 0.7 | todo | | |
| 1.12 | Fault-injection scenarios | test | 1.10, 0.7 | todo | | |
| G1 | Security gate, reliability gate, protocol freeze | security, architect, test | 1.11, 1.12 | todo | | |
| 2.1 | Android design system | android | 0.6 | todo | | |
| 2.2 | Platform networking and receiver | android | 1.5, 1.8 | todo | | |
| 2.3 | Platform storage and sharing | android | 1.7 | todo | | |
| 2.4 | Presentation state holders | android | 2.2, 2.3 | todo | | |
| 2.5 | Modern UI phones | android | 2.1, 2.4 | todo | | |
| 2.6 | Modern UI tablets | android | 2.5 | todo | | |
| 2.7 | Legacy UI phones | android | 2.1, 2.4 | todo | | |
| 2.8 | Built-in file manager | android | 2.5, 2.6, 2.7 | todo | | |
| 2.9 | QR codes | android | 2.5, 2.7 | todo | | |
| 2.10 | Android end-to-end tests | test | 2.5, 2.7 | todo | | |
| 2.11 | Android reliability suites | test | 2.10, 1.12 | todo | | |
| H1 | Checkpoint: phones (test-only) | owner | 2.11 | todo | | |
| 3.1 | Angular design system | angular | 0.6 | todo | | |
| 3.2 | Tauri backend | rust | 1.9 | todo | | |
| 3.3 | Shell layout and Nearby | angular | 3.1, 3.2 | todo | | |
| 3.4 | Incoming request | angular | 3.3 | todo | | |
| 3.5 | Transfers and details | angular | 3.3 | todo | | |
| 3.6 | Devices and pairing | angular | 3.3 | todo | | |
| 3.7 | Settings | angular | 3.3 | todo | | |
| 3.8 | Desktop end-to-end tests | test | 3.4, 3.5 | todo | | |
| 3.9 | Desktop reliability suites | test | 3.8, 1.12 | todo | | |
| H2 | Checkpoint: desktop | owner | 3.9, H1 | todo | | starts promotion freeze |
| P1 | Promotion to main | owner | H2 | todo | | owner merges |
| 4.1 | Android clipboard | android | Phase 2 | todo | | |
| 4.2 | Desktop clipboard monitoring | rust | Phase 3, 0.S5 | todo | | |
| 4.3 | Desktop clipboard screen | angular | 4.2 | todo | | |
| 4.4 | Clipboard interop tests | test | 4.1, 4.3 | todo | | |
| 5.1 | Windows shell | rust | 0.S5, Phase 3 | todo | | |
| 5.2 | Linux desktop integration | rust | 0.S5, Phase 3 | todo | | |
| 5.3 | Send to device picker | angular | 5.1, 5.2 | todo | | needs design |
| 5.4 | Android entry points | android | Phase 2 | todo | | |
| 5.5 | Windows package identity | devops, rust | code signing (D-29) | todo | | optional |
| 6.1 | Android call observer and actions | android | 0.S4, 1.8 | todo | | |
| 6.2 | Desktop call UI | angular | 6.1 | todo | | needs design |
| 6.3 | Linux hands-free audio | rust | 0.S4 | todo | | |
| 6.4 | Windows remote control | rust | 6.1 | todo | | |
| H3 | Checkpoint: calls, clipboard, integration | owner | 4.4, 5.2, 6.3, 6.4 | todo | | starts promotion freeze |
| P2 | Promotion to main | owner | H3 | todo | | owner merges |
| 7.1 | Android Quick Share chip | android | Phase 2 | todo | | |
| 7.2 | Desktop Quick Share compatibility | rust | Phase 3 | todo | | experimental |
| 7.3 | Internet relay | architect, rust, android | Q-07 | removed | | D-30 |
| 7.4 | Export keys | rust, android | Phase 3 | todo | | |
| 8.1 | Performance | rust, android | Phase 7 | todo | | |
| 8.2 | Soak and real-device reliability campaign | test | Phase 7 | todo | | |
| 8.3 | Accessibility and localization | android, angular | Phase 7 | todo | | |
| 8.4 | Packaging and signing | devops | Phase 7 | todo | | |
| 8.5 | Documentation | architect | Phase 7 | todo | | |
| 8.6 | Final security review | security | 8.1 to 8.5 | todo | | |
| H4 | Checkpoint: release candidate | owner | 8.6 | todo | | starts promotion freeze |
| P3 | Promotion to main and release | owner | H4 | todo | | owner merges and tags |

## Log

Newest first. One line per event: date, WP, what happened.

- 2026-12-22: WP-0.FU60 committed: API 19 ActivityScenario close no longer waits 45 s (test-APK main-dex keep rule); full legacy suite 3 runs green.
- 2026-12-22: WP-0.6d committed: architect's FU-57 design-doc patch applied; performance lab DS1 ends at `windowShown` on Linux, `windowCreated` on Windows.
- 2026-12-22: WP-0.6c CI green. docs: architect batch 5 (FU-57) committed 3d464a1. WP-0.6d delegated.
- 2026-12-22: WP-0.6c committed: the owner's logo as the Android launcher icon in both flavors (adaptive with monochrome on API 26+, legacy PNG mipmaps on API 19 to 25).
- 2026-12-22: WP-0.6b CI green (six workflows). WP-0.6c delegated (OR-6 Android launcher icons, lane A).
- 2026-12-22: WP-0.6b committed: 75 icons from `design/icons` generated into Android vector drawables (`:design-resources`, AppCompat on API 19), `WdtIcons` and the Angular `icon-paths.ts`; strict SVG validation; the title bar uses the set; FU-61 token sizes.
- 2026-12-22: WP-0.6a-fix CI green (run on 9ae4586). WP-0.6b delegated.
- 2026-12-22: WP-0.6a-fix committed: unit-test file isolation fixes the order-dependent locale leak (Desktop Linux red on 6adc0c1).
- 2026-12-22: WP-0.6a committed: `tools/design-tokens` (Style Dictionary 5.8.1, no-comment formats, 46 tests), generated dark tokens for Compose, legacy XML and SCSS, Inter and JetBrains Mono in `:design-fonts` and the desktop, `design-tokens.yml` staleness check, supply-chain scope extended. FU-60, FU-61.
- 2026-12-21: WP-0.5d-fix committed f3dc3a2 (udevadm settle before the KVM check); emulator CI green on both flavors.
- 2026-12-21: WP-0.5d committed: android-emulator.yml (API 19 legacy, API 37 modern, KVM, cached AVD snapshot saved only from main and the agent branch), interop and reliability placeholders, manual checklist on Debian (FU-47). FU-59.
- 2026-12-21: WP-0.5c committed: `desktop-extended.yml` (deb, rpm, NSIS, MSI unsigned artifacts, package dependency check, derived CSP check plus runtime violation check, Windows shell spike job), zbus skip removed. FU-58.
- 2026-12-21: WP-0.4h committed: Linux window hidden until the page starts arriving (D-57 point 5 fallback), `windowShown` startup mark, owner's logo in splash, title bar and app icons. DS1 to DS4 medians 98/179/207/403 ms. FU-57.
- 2026-12-21: Architect batch 4 committed 9533070: D-73 (several phones per computer, incoming SMS via RECEIVE_SMS, "Phone alerts", stacked call toasts, memory-only history), D-74 (Design system entry in non-release builds, desktop and Android, no IPC), SUPPLY_CHAIN.md (FU-53). Plan text, new WP-6.5, Q-56 to Q-58, FU-55, FU-56. Owner report: gray first frame and placeholder logo on KDE Wayland, became WP-0.4h.
- 2026-12-21: WP-0.5b committed: supply-chain workflow (cargo deny --locked, npm licenses split by tree, lock source pinning, bundle-input check, production audit, Gradle shipped vs build-and-test license check with a missing-classpath guard), `npm ci --ignore-scripts` and `cargo test --locked` in the desktop workflows. Owner answered Q-53 (yes) and Q-54 (keep Arch notes; the owner checks Arch in a VM and before release). OR-9 recorded.
- 2026-12-21: Architect batch 3 committed b27636a: D-70 (license gaps: 0BSD and LLVM-exception shipped, BlueOak build-and-test, five named Gradle tool exceptions, caniuse-lite the only production-tree exception with a bundle-input check, advisory and install-script rules, SUPPLY_CHAIN.md register), D-71 (copied files announced, sent only when the other device requests them; proposed limit 1 GiB and 10,000 entries), D-72 (no Arch package). Plan text applied. Q-53, Q-54.
- 2026-12-21: Owner answered Q-50 (copied files sync only when the other device requests them), Q-51 (yes), Q-52 (ignore Arch).
- 2026-12-21: WP-0.S5c committed db8b0a4 (FU-44: S6 bus match with `,guid=` and starter variable, S5 runtime folder guards, Rust prefix-safe matching, stub-only guard test). CI style gate green. FU-52.
- 2026-12-21: Architect batch 2 committed 6d1ab2f: D-68 (copied files sync as clipboard transfers on the transfer engine, 64 MiB and 1,000 entries, trusted devices only, private cache), D-69 (Windows verbs `Player` 100 items, `"%V\."`, `file:` URIs local hosts only, owners WP-3.2 and WP-5.1). Plan text, HOW_TO_START, Q-50 to Q-52. FU-50, FU-51.
- 2026-12-21: Owner answered Q-47 (Debian, KDE, Wayland; any distro must work), Q-48 (yes, sync copied files too; overrides D-67 default), Q-49 (no).
- 2026-12-21: WP-0.S5b committed: Windows 11 shell spike (registry verbs, NSIS fragment, Send To, D-67 parser, plugin hand-over loss to U+FFFD, sparse package documented). Follow-ups FU-48, FU-49.
- 2026-12-21: Architect batch committed 833db49: D-66 (Windows 11 only, Linux first; supersedes the Windows line of D-02), D-67 (spike S5a: file manager entries, `wdt-desktop send --`, Thunar keeps Send To, merge window 300 ms/2 s, U+FFFD paths listed as not sendable, clipboard data-control order). CLAUDE.md platform line, README, MASTER_PLAN point 9 updated. Q-47 to Q-49 added.
- 2026-12-21: Owner answered Q-42 (keep the opted-out Android CLI), Q-43 and Q-44 (ignore until the app is complete; the owner tests the Xperia M2 then), Q-45 (default), Q-46 (drop Windows 10, OR-7). TASKS.md read and deleted: OR-5 token budget, OR-6 owner's logo, OR-7 Windows 11 only and Linux first.
- 2026-12-21: WP-0.S5a approved in review round 3 and committed as 3f6efc3. Incidents during development: Xephyr opened a window on the owner's display (about a minute); file manager `--version` runs wrote into the owner's home and started `gvfsd-trash` on the owner's bus; two test runs started portal services under the owner's runtime folder (12 still running, crash records in DrKonqi). A reviewer test run later leaked `xdg-document-portal` with a FUSE mount from a private session; the orchestrator stopped it (SIGKILL needed). Cleanup rules now in LESSONS_LEARNED. Owner asked about the leftovers.
- 2026-12-21: WP-0.8 committed as d740a9f; CI Style gate green with the new unit test step. The post-tool-use hook now checks parsed files for real on this host (parser in `tools/style-gate/.python-packages`). CLAUDE.md style gate row and LESSONS_LEARNED tooling line updated.
- 2026-12-21: WP-0.S4c approved in review round 2 and committed as 3f7bf25; spike S4 complete. zbus resolves to 6.8.0 in the spike while VERSION_BASELINE lists 6.6.0 (FU-43).
- 2026-12-21: FU-40 committed (D-65 desktop window chrome after spike S6, D-59 amended for `wdt-window-chrome` Windows unsafe). Owner questions Q-45, Q-46. WP-0.S4c review round 1 REQUEST_CHANGES (name-owner races), fix round 1 reported.
- 2026-12-21: WP-0.S6 committed as 6a517a4 after 5 code rounds and 2 design rounds; CI Style gate green. First fix session was lost; a fresh engineer resumed from the review file. Pre-existing style gate defect found (FU-39).
- 2026-12-15: architect batch FU-36/FU-37 committed: D-64 transfer tuning from spike S3, PROTOCOL.md sections 6 to 8 and 11 updated without wire format changes, spike S3 research note. The branch guard kept the architect out of docs/research, so the orchestrator placed the note.

- 2026-12-15: WP-0.S3b committed after 2 review rounds (the orchestrator restored the original key in four captured result files after a sed rename). Spike S3 is complete; architect batch FU-37 takes the recommendations.

- 2026-12-15: WP-0.S2a committed after 2 review rounds; spike S2 is complete, and its research note is docs/research/spike-S2-discovery.md. if-addrs 0.16.0 added to VERSION_BASELINE.md. Two lessons recorded: the style gate excludes spikes/**, and "nothing arrived" tests must prove the receiver was alive.

- 2026-12-15: CI is green on eb8c567 (Desktop Linux, Desktop Windows, Style gate; Android green on 7c66e5b). The first Windows run took about 40 minutes with cold caches. Windows symlink tests ran and passed. The real app started on windows-latest and reported every startup mark through mainInterfaceInteractive, with no CSP violation.

- 2026-12-15: WP-0.S2b committed after 2 review rounds. Android 17 without the local network permission: UDP sends fail with EPERM, TCP times out silently, inbound is dropped silently; the app must check the permission up front. The spike-S2-discovery.md research note is written after WP-0.S2a.

- 2026-12-15: WP-0.S3a committed after 2 review rounds. Durable localhost throughput is about 830 MiB/s on 2 streams; the digest pass is excluded from timing; the batch size is to be set in bytes after S3b.

- 2026-12-15: WP-0.5a-fix committed: one per-platform origin constant, used by the navigation policy and the IPC test helper. WP-0.S3a review round 1 asked for changes (in-flight window, digest inside the timed interval, chunk rows at a different batch size).

- 2026-12-15: first CI runs on 7c66e5b: Android, Desktop Linux and Style gate green; Desktop Windows red in `cargo test` (IPC tests hard-code the Linux origin). WP-0.5a-fix briefed; lane B stops after WP-0.S3a for it.

- 2026-12-15: WP-0.S2 and WP-0.S3 split per lane; WP-0.S2b (lane A) and WP-0.S3a (lane B) briefed and started.

- 2026-12-15: WP-0.5a committed after 2 review rounds: four push workflows (Android, desktop Linux, desktop Windows, style gate), `.gitattributes`, `.idea/` ignored. The silent Windows symlink skip and the missing Playwright browser install were caught in review. Owner question Q-42 (Android CLI with metrics off).

- 2026-12-15: architect batch FU-35 committed: D-63 keeps the hand-written PKGBUILD over the deb (container test recipe recorded), D-58 and PERFORMANCE.md confirm the DS budgets from the first baseline, ANDROID_PLATFORM_MATRIX.md has the measured S4 call results.

- 2026-12-15: Arch packaging research committed (ARCH_PACKAGING.md): Tauri has a pacman target without AppIndicator optdepends, but D-63's PKGBUILD over the deb stays (architect note FU-35); DEVELOPER_PREREQUISITES.md loses the AppImage tool line.

- 2026-12-15: owner goal: continue implementing the designed apps. WP-0.5 split into 0.5a, 0.5b, 0.5c; WP-0.5a briefed and started in lane E.

- 2026-12-15: WP-0.4e committed after 2 review rounds: `tools/performance-lab` `desktop-startup` (71 tests), first baseline in `docs/testing/performance/`, fault injections proven. The FFmpeg constant-frame-rate duplication (fixed with `-fps_mode passthrough`) and the cleanup order cost one round. CLAUDE.md gains the command.

- 2026-12-15: Q-41 answered B. Probe runs (no file changes): Codex with `--add-dir ~/.cargo` runs `cargo test --offline` by full path; Gradle fails in the Codex sandbox ("Could not determine a usable wildcard IP", no network), so Android work is not routed to Codex.

- 2026-12-15: WP-0.4g committed, the first Copilot trial: 2 short runs (75 s and 25 s, 1.2 AI credits), its own test runs matched the orchestrator's reruns, 1 real review finding fixed. Copilot fits small, well-specified frontend work better than write-only Codex. WP-0.4e briefed and started in lane E.

- 2026-12-15: owner installed the GitHub Copilot CLI as a second outside code agent. First trial WP-0.4g (FU-32): `copilot -p` with writes allowed only to the two briefed files, shell limited to `npm run` and `npm test`, all `git` denied.

- 2026-12-15: WP-0.3d committed, the first Codex trial (Q-40). Codex kept to the git and scope rules in all three runs, but it cannot compile in its sandbox and twice reported code that did not compile as done. The orchestrator compiled and tested after each run; one Claude review round, approved. Auto mode blocked giving Codex write access to `~/.gradle`; the owner decides whether to allow it (Q-41).

- 2026-12-15: owner logged in the GitHub CLI (Q-21 done) and set up Codex (`gpt-6-luna`) as an outside code agent (Q-40). First trial: WP-0.3d (FU-30), with Claude review as usual. Codex runs outside the branch guard, so the orchestrator verifies git state after each run.

- 2026-12-15: WP-0.4f committed after 2 code and 2 design rounds and a narrow security check: in-window splash, no light frame in 10 recorded starts, DS1 to DS4 within the warm budgets, `freezePrototype` on with 0 CSP violations. The readiness listen race and the untested bootstrap-failure report cost one round (lesson added).

- 2026-12-15: WP-0.3c committed after 1 review round: `check` and the CLAUDE.md static command now run type-resolved detekt (`detektMain detektTest`); 8 newly visible findings fixed.

- 2026-12-15: WP-0.4c committed (69d4957) after 3 code and 3 security rounds (the last ones were confirmation rounds). The wrong `/proc/uptime` rule in D-59 point 7 cost one round (lesson added). WP-0.4f brief amended (D-62 `freezePrototype`, Tauri CLI install) and started.

- 2026-12-15: architect batch committed: D-59 point 7 note (`/proc/uptime` is an upper bound only, because it counts suspend time), D-62 notes for points 2, 4 and 5, new D-63 (Linux ships deb, rpm and an Arch `PKGBUILD`, no AppImage; Q-38), D-29 and D-44 updated, D-60 confirmed (Q-39), CALLS.md gets the S4a matrix and the S4b wording (FU-26, FU-27 done). MASTER_PLAN WP-0.5, WP-3.2 and WP-8.4 lines updated.

- 2026-12-15: WP-0.S4a committed after 2 code review rounds (confirmation round approved; the reviewer checked the stored background results against the stricter script).

- 2026-12-15: new session; previous agents unreachable. Owner answered Q-38 (no AppImage; deb, rpm and an Arch Linux install script) and Q-39 (keep `com.revik.wdt`), and asked in TASKS.md for more token-efficient work (deleted as asked; recorded as OR-4 and the token budget rules). Fresh engineers finish WP-0.S4a and WP-0.4c round 1 fixes.

- 2026-12-15: D-59 to D-62 committed (platform clock crate as the only `unsafe` crate, desktop identifier `com.revik.wdt`, settings owner and geometry rules, WebView IPC security rules); Q-39 asks the owner to confirm the identifier. WP-0.4c fixes round 1 sent with both reviews and the architect's impact list.
- 2026-12-15: WP-0.S4b committed: `org.pipewire.Telephony` since PipeWire 1.4.0 works by default (Debian 13 ships 1.4.2), a zbus mock on a private bus exercises it without a phone; BlueZ `Telephony1` stays a later second backend; Windows `PhoneLineTransportDevice` needs a restricted capability and package identity, so v2.0 keeps Windows remote control only.
- 2026-12-15: FU-21 committed: D-57, D-35, D-44, D-58 and PERFORMANCE.md follow the startup and profiling research; D-44 gains a build-and-test allow list and a Linux tray rule (the `tray-icon` crate with `ksni`, no AppIndicator library in any package); Q-38 reworded.
- 2026-12-14: FU-19 committed: tray library code LGPL but the Tauri AppImage copies GPL-3 companion libraries and the CLI hard-depends on the tray library; the default tray backend panics without the library; snow resolver wrapper prototype works; detekt type-resolution rules are skipped by the plain `detekt` task (FU-22).
- 2026-12-14: WP-0.S1a (d187fa7) and WP-0.S1b (b9fa1b3) committed with docs/research/spike-S1-noise.md: own Kotlin Noise XX on BouncyCastle recommended; API 19 emulator ChaCha20-Poly1305 about 2.8 MiB/s combined (R1, H1 measures the Xperia M2). WP-0.S3 (throughput) is now unblocked.
- 2026-12-14: D-57 research and FU-18 committed (DESKTOP_STARTUP.md, PROFILING_AND_CLOCKS.md): background color covers both layers on Linux; drag region works without scripts; Angular needs `ngCspNonce`; `reportFullyDrawn` crashes on API 19; Macrobenchmark minSdk 24 and no emulators; JMH, flamegraph's inferno and Debian ffmpeg are copyleft tools.
- 2026-12-14: FU-15 and FU-16 committed (D-44, D-06, D-08, PROTOCOL.md 4.2 to 4.7, hostile-key vectors). Owner answered Q-36 (default splash) and Q-37 (netem locally only, not in GitHub CI). New owner question Q-38 (LGPL libraries in the AppImage).
- 2026-12-14: usage limit (resets 17:40 Helsinki) stopped all six agents mid-task: WP-0.S1a code review round 2 (reading the diff), WP-0.S1b code review and security review round 1 (mid-reading), the S1b engineer (finished, idle), the researcher on the D-57 Tauri questions (testing a scratch Tauri app with an Angular nonce page), the architect on FU-15 and FU-16 (low-order points verified; starting the D-44 revision). Uncommitted: `spikes/S1/desktop/`, `spikes/S1/android/`, and possibly partial edits in `docs/architecture/`, `docs/protocol/`, `docs/research/`. Resume each by SendMessage after the reset; a fresh session starts them again from the briefs and review files.
- 2026-12-14: FU-14, D-57 and D-58 committed (6af96e9); MASTER_PLAN gains performance principle 8, WP-0.4e, WP-1.13, WP-2.12, WP-3.10, Phase 8 profiling block WP-8.1a to 8.1g with Gate P, risks R20 to R22 and the D-35, D-45, D-57, D-58 amendments. Owner questions Q-36 (splash artwork), Q-37 (netem).
- 2026-12-14: WP-0.S1 split into 0.S1a (Rust peer, lane B) and 0.S1b (Kotlin, lane A) with one wire contract; both started. Dependency "0.4" read as 0.4a for spikes that need no Tauri app.
- 2026-12-14: WP-0.3b committed (c07bb75) after review round 2; CLAUDE.md static checks now include animalsnifferMain.
- 2026-12-14: Owner answered Q-22 to Q-35 in DECISIONS_NEEDED.md and left two requests in TASKS.md (deleted as asked, content recorded under "Owner requests"). Host now has WebKitGTK 2.54.3 (Q-29 done): WP-0.4c unblocked after D-57.
- 2026-12-14: WP-0.3b Animal Sniffer found a real API 19 defect in committed code: `EventStream` uses `ConcurrentHashMap.computeIfAbsent` (API 24). Fixed inside WP-0.3b (scope extended).
- 2026-12-14: WP-0.3 committed (55d5a00) after review round 3 confirmation; no CI workflow exists yet (WP-0.5). WP-0.3b started.
- 2026-12-14: WP-0.3 review round 2 REQUEST_CHANGES (build-logic ktlint checks nothing; HomeStateHolder snapshot). D-56 committed: Animal Sniffer replaces the D-51 lint guard.
- 2026-12-14: FU-10 baseline committed; multidex removal version unverified (FU-11).
- 2026-12-14: D-51 to D-55 committed (4221471). CLAUDE.md rule 2 and Android commands updated; CODING_STYLE.md constants, instrumented test names, D-50 observer examples and the Cargo.lock note applied (FU-8 done). Owner question Q-35 (package base).
- 2026-12-14: second usage limit stopped the WP-0.3 review and the architect's WP-0.3 conflict decisions; both resumed after the reset.
- 2026-12-14: D-49 revised to the WP-0.4d guard rules (accepted the consequence: no floating-point fields in IPC types).
- 2026-12-14: WP-0.4d committed as 3ed35c0 after 2 review rounds (tuple-position Option escaped the first text scanner; rewritten on syn).
- 2026-12-14: WP-0.4b committed as f17d721 after 3 review rounds (stream completion, order-dependent test, unchecked English source, then a test that did not catch the defect).
- 2026-12-14: FU-6 committed (493ece0): D-45 to D-50. Running WP-0.3 and WP-0.4b told about D-48, D-49, D-50. Owner questions Q-32 to Q-34 added.
- 2026-12-14: WP-0.4a committed as 3f92488 after 2 review rounds. FU-5 committed (36bd3da). WP-0.4b briefed and delegated. Owner asked (TASKS.md) for session-independent context: added RESUME.md and the Resume point section; review files are now committed per round.
- 2026-12-14: usage limit hit at night; WP-0.3, the WP-0.4a review and FU-6 resumed after the reset.
- 2026-12-13: research R-1 to R-6 committed (0170188). WP-0.4a review round 1 REQUEST_CHANGES: EventStream dropped lagged events silently. FU-5 (baseline pins) and FU-6 (research into decisions) started. WP-0.5 brief must add a root .gitattributes with eol=lf (generated bindings are compared byte for byte on Windows runners).
- 2026-12-13: WP-0.3 (lane A) and WP-0.4a (lane B) briefed and delegated.
- 2026-12-13: D-38 to D-44 committed (47042fd); CLAUDE.md rule 7 widened per D-38 (Q-28); WP-0.4 split into 0.4a, 0.4b, 0.4c. Host gaps: no JDK 17, no API 19 image, no cmdline-tools, no WebKitGTK.
- 2026-12-13: WP-0.2 committed as 1beebb8 after 2 review rounds.
- 2026-12-13: architect added D-27 to D-37 from the owner's answers (b75f382); D-35 proposed, waits for the owner (Q-23). MASTER_PLAN amendments and WP-0.S6 added. Follow-ups: test docs (FU-1), design docs (FU-2), researcher tasks R-1 to R-6 (FU-3).
- 2026-12-13: WP-0.2 review round 1 REQUEST_CHANGES (toolchain set outside the KGP range, missing rows, unreproducible generator test).
- 2026-12-13: WP-0.1 committed as e44a4ab; tag WDT-v2.0.0-dev unconfirmed (guard blocks tag commands), asked the owner.
- 2026-12-13: WP-0.1 (lane E) and WP-0.2 (docs) briefed and delegated.
- 2026-12-13: Figma tokens, foundations and 75 icons imported into `design/` (DESIGN_TOKENS.md); WP-0.6 starts from real tokens.
- 2026-12-13: Planning kit installed on `v2.0.0-AI-agents`.

## Follow-ups

- FU-39 became WP-0.8. Was (lane E, wdt-devops-engineer): `tools/style-gate/style_gate.py:157` imports `tree_sitter` before the guarded imports, so a missing parser crashes with exit 1 instead of `MissingStyleGateDependencies` exit 3; the post-tool-use hook treats exit 1 as non-blocking, so local edits pass unchecked. Also `style_gate.py:477` counts excluded files as checked. Fix both with tests. CI installs the requirements and is not affected.
- FU-40 done 2026-12-21; its open items (H1 vs H2 label, Windows 10 coverage) resolved by D-66 point 4. (D-65 new; D-59 point 6 note; D-31, D-46, D-57 status notes; OS_INTEGRATION desktop window table). Open: checkpoint label H1 vs H2 and Windows 10 coverage (Q-46); the table legend says H1 until Q-46 is answered. Was (wdt-architect): from spike S6: amend D-59 to allow the Windows `unsafe` surface (26 `#[expect(unsafe_code)]` items: thin Win32 wrappers, the `SUBCLASSPROC` callback, the reference-data helpers), naming the production crate `wdt-window-chrome`, not the spike path; confirm D-31 and D-46 (4 px drag threshold, no Linux shadow, button layout source order portal, `kwinrc`, GNOME key, default); fill the "Desktop window" table of `docs/features/OS_INTEGRATION.md` from `docs/research/spike-S6-window-chrome.md`.
- FU-44 became WP-0.S5c. Was (lane B, small): harden the private-session scripts of both spikes: `spikes/S6/desktop/scripts/private_session.sh` has the exact-address cleanup match that misses `,guid=` (fixed in S5 only); in `spikes/S5/desktop/linux/scripts/private_session.sh` add direct guards against an empty runtime folder value in `list_runtime_directory_processes` and `unmount_runtime_directory_mounts`; `session_process_identifiers` in `spikes/S5/desktop/linux/tests/support/mod.rs` should match the runtime path followed by `/`. WP-5.2 and WP-4.2 test harnesses must start from the S5 version.
- FU-45 done 2026-12-21 (D-67, commit 833db49). Was (wdt-architect): from spike S5a (`docs/research/spike-S5-os-integration.md`): Thunar Send To (launches twice for a mixed selection) versus the `uca.xml` custom action that OS_INTEGRATION.md forbids; OS_INTEGRATION.md entries per file manager (Dolphin `Type=Application`, Nautilus URIs from `NAUTILUS_SCRIPT_SELECTED_URIS`, Nemo `Quote=double`), launch merge window and the U+FFFD path rule for WP-5.2, single-instance hand-over lossy for non-UTF-8 paths (D-62); CLIPBOARD.md: both `ext_data_control_manager_v1` and `zwlr_data_control_manager_v1`, GNOME has no data-control (focused-window send only), cleared selection reporting.
- FU-43 (wdt-researcher, next baseline pass): VERSION_BASELINE.md rows behind the registry: zbus 6.8.0 (2026-12-19, baseline 6.6.0), tokio 1.55.0 (1.54.2), bon 3.11.0 (3.10.3); found by WP-0.S4c. Add rows for x11rb 0.14.0, wayland-protocols-wlr 0.3.12 and the wayland-client 0.31.15 row (WP-0.S5a). Include in the Phase 0 exit dependency refresh.
- FU-42 (WP-3.2 brief): D-65 points 6, 7, 9; D-59 lint, guard list, the no-unsafe-outside-src/windows test and ARCHITECTURE "Unsafe code" rows with the first `unsafe` block; remove unused skeleton types such as `ResizeBorderHitTest`. H2 checkpoint brief: D-65 point 10 manual list and the spike S6 nine-step Windows script.
- FU-41 (WP-3.1 brief, and DESIGN_INVENTORY.md gap G9): D-65 points 1 to 4 replace the WP-0.4f title bar `data-tauri-drag-region="deep"`, its `detail` 2 handler and tests; design review notes from WP-0.S6 (`docs/plan/reviews/WP-0.S6.md`, design reviewer round 1): `-webkit-user-select`, tokens and `design/icons`, drag area excluding controls, wider resize band, pressed and inactive states, caption button Tab order, localized labels and tooltips, divider; design gaps: left-aligned layout, caption button state tokens, restore icon, inactive title bar, focus ring token, minimum width. Production notes: oneshot instead of blocking main-thread hop, handle newtype.

- FU-34 (lane E, small, batch; Copilot candidate): performance-lab `_release_recorder` narrows `except Exception`; read the spawn clock inside `_spawn` right before `Popen`; `frame_recorder.start()` stops FFmpeg on `KeyboardInterrupt`; regenerate the 20-run baseline label (WebKitGTK development package) at the next baseline run.
- FU-36 and FU-37 done 2026-12-15: D-62 point 4 note updated; D-64 (amends D-07, D-26) sets 8 MiB chunks, 2 streams growing to 4 by a measured rule, 16 MiB acknowledgement batches per stream, hashing in a stream worker, and the PROTOCOL.md 7.2 hash list instead of a whole-file hash. Research note docs/research/spike-S3-throughput.md. Owner questions Q-43, Q-44.
- FU-38 (next lane E WP that touches docs/testing, likely WP-0.7): apply the architect's proposals for `docs/testing/TRANSFER_RELIABILITY.md` (section 8 re-sent data: at most 32 MiB per open stream, 128 MiB in all; section 10 status lines for E1, E2, E3, E6 with links to spike-S3-throughput.md) and `docs/testing/MANUAL_TEST_CHECKLIST.md` H1 (a row after 1.10 for Xperia M2 speed items).
- FU-36 (wdt-architect, next docs batch): the D-62 point 4 status note must name `application_origin.rs` (`PROTOCOL_ORIGIN_URL`) instead of `navigation_policy.rs`.
- FU-35 done 2026-12-15 (D-63 status notes keep the deb-based PKGBUILD; D-58 note and PERFORMANCE.md confirm the DS budgets; ANDROID_PLATFORM_MATRIX.md takes the S4 results). The `silenceRinger` removal from PROTOCOL.md and D-14 stays in WP-1.1 (FU-28). WP-0.4e report files may need the `<date>-<scope>.md` naming of PERFORMANCE.md section 9 (FU-34).
- Owner note (not a question): the owner's lane file has no entry for `wdt-test-engineer`, so lane E writes by the test engineer are not enforced by the guard; D-58 expects a `tools/performance-lab/` lane entry.

- FU-33 (lane A, tiny, batch): rename `EventStreamTest.kt:165` to "a subscribed stream registers only when collection starts" (WP-0.3d review).

- FU-32 became WP-0.4g (without the optional 1 KiB cut). Was (lane B, small, batch with the next frontend WP): `startup-handover.spec.ts:180` drops the `waitForTimeout(500)` negative check; `:160-168` chunk matcher depends on dev-build chunk contents; `startup-reporter.spec.ts:49` test name says "interactive" instead of "bootstrapped"; optional 1 KiB cut of the failure text in `describe-startup-failure.ts`.
- WP-0.5 brief additions from WP-0.4f: smoke check that the served release CSP has a `'nonce-'` in `style-src` and no `'unsafe-inline'`; run `npm audit` (0 vulnerabilities on 2026-12-15).

- FU-31 (WP-3.2 Rust command plus the WP-3.x frontend): D-57 point 7, a language change saves the setting. WP-0.4f removed the `localStorage` stand-in, so the choice lasts for the session only until a save-language command exists.
- FU-2 additions from the WP-0.4f design review: no Figma frames for the splash, slow-start line and startup failure view; no focus-ring token or focus-state reference; no title bar height token (42 px measured); logo SVG (G11, a zigzag stroke, not a bolt) and bundled Inter and JetBrains Mono missing; no restore (maximized) control icon. WP-0.6 replaces the hand-written WP-0.4c colors (surface, surface-raised, border, danger, placeholder button); WP-3.1 adds the version badge.

- FU-30 became WP-0.3d (without the Android TestKit fixture, which stays optional). Was (lane A, small, batch with the next Android WP): `wdt.static-analysis` uses `tasks.named { name -> ... }` instead of `tasks.matching`, drops or justifies `source.setFrom`; EventStreamTest:171 proves a cold stream receives a later publish instead of the always-true null check; consider an Android TestKit fixture for detekt variants.

- FU-29 (lane B, next Rust WP that touches `src-tauri`): `regular_file_opening.rs:21` maps ELOOP to a refusal so a link logs `StartupTraceRefused` (WP-0.4c security round 3).
- WP-0.5 brief additions from WP-0.4c: the Windows runner compiles and tests `link_refusing_open_options_windows.rs`; a test that a file symlink at the trace and settings paths is refused and its target unchanged (needs developer mode or the symlink privilege); note non-surrogate reparse points (cloud placeholders); the `cargo tauri build` app launched once with `WDT_STARTUP_TRACE`, passing on the first contentful paint mark (D-62 point 4 note). This host lacks `llvm-rc`, so Windows targets of `wdt-desktop` cannot be checked locally.
- H2 manual checks from WP-0.4c: a mixed-DPI monitor case for window geometry (RD-L, RD-W).

- FU-28 (from the architect batch, 2026-12-15): MANUAL_TEST_CHECKLIST.md step 2.1 drops "or AppImage" (with FU-1, lane E); DEVELOPER_PREREQUISITES.md line 110 AppImage tools go (researcher, batch); ANDROID_PLATFORM_MATRIX.md lines 86-91 take the S4 results (architect, next batch); PROTOCOL.md `callCommand` drops `silenceRinger` and its vectors (no phone can do it; S4a), in WP-1.1. A researcher checks the Tauri pacman target before the WP-0.5 Arch job (D-63). The `PKGBUILD` lives in `desktop/packaging/`, written by lane E (devops).

- OR-5 (owner request 2026-12-21, TASKS.md, deleted as asked): the five-hour usage limit ran out after about one hour; aim for four to five hours of steady work, slower progress is acceptable. Applied as the token budget rules above.
- OR-6 done 2026-12-22 (desktop in WP-0.4h, Android in WP-0.6c; `design/brand/` remains with the owner, FU-57). Was: OR-6 (owner request 2026-12-21, TASKS.md): use the owner's existing logo, not a new one: `git show origin/v.2.0.0:Android/app/src/main/res/mipmap-hdpi/ic_launcher.webp`; vector sources on the same branch: `Android/app/src/main/res/drawable/app_logo_100.xml`, `drawable/ic_launcher_foreground.xml`, `drawable/ic_launcher_foreground_16_9.xml`, `mipmap-anydpi-v26/ic_launcher.xml`. Adapt it for the modern apps: Android adaptive and legacy launcher icons for both flavors, desktop window, tray and installer icons, splash (D-57, Q-36), and `design/`. Becomes a lane E WP after WP-0.6 (design tokens); FIGMA_HANDOFF.md and DESIGN_INVENTORY.md mention the current logo and must follow.
- FU-46 (wdt-researcher, next batch): D-66 follow-ups: `docs/research/DEVELOPER_PREREQUISITES.md` lines 55 (heading), 61, 95 and `DESKTOP_STARTUP.md` line 33 still say Windows 10; research which Windows 11 feature updates are serviced at release, the hosted Windows CI runner build, and a compositor CI can run that offers `ext_data_control_manager_v1`.
- FU-47 (lane E, test, small): `docs/testing/MANUAL_TEST_CHECKLIST.md` line 34 still lists AppImage, which D-63 dropped; check for Windows 10 rows too (D-66).
- FU-48 done 2026-12-21 as D-69 (6d1ab2f). Was (wdt-architect, next batch): from WP-0.S5b: OS_INTEGRATION.md line 25 says Send To passes all paths in one call (unverified, H2); add the 100-item `MultiSelectModel Player` limit and the `%V` drive-root hazard; decide whether Windows maps `file://host/share` to UNC or refuses other hosts like Linux; the plugin's silent loss on hand-over timeout (owner WP-3.2 or WP-5.1).
- FU-49 done in WP-0.5c (job windows-shell-spike). Was (lane E, devops, small): a `windows-latest` CI job for `spikes/S5/desktop/windows` (crate tests with the surrogate test, `makensis` on the fragment, `reg import` and `reg query`) to turn D cells into CI-W; optional, before WP-5.1.
- FU-50 (wdt-researcher, batch with FU-46): D-68 research: Android, whether WDT can read `content:` URIs another app put on the clipboard and for how long, whether pasting apps can read WDT's `FileProvider` URIs, which apps write or paste file URIs; desktop, whether browser pages can write file-list formats, which format each file manager reads on paste, whether an unfocused program can write the clipboard on GNOME; Linux release binary built on ubuntu-24.04 versus Debian 12 and Ubuntu 22.04 listed in D-02 (answer before WP-8.4).
- FU-51 (design gap, DESIGN_INVENTORY): the "Sync copied files" setting row, file items in the clipboard history (received, not synced, "Files no longer available"), a possible "Files" filter (D-68); for the owner's Figma or the design reviewer's defaults before WP-4.3.
- FU-47 extended: `docs/testing/MANUAL_TEST_CHECKLIST.md` line 7 becomes "Workstation (Debian, KDE Plasma on Wayland)", line 34 "Debian (deb package)" (no AppImage, D-63), add the H3 copied-files step (D-68).
- FU-52 (lane B, trivial, ride with the next S6 touch): `spikes/S6/desktop/README.md:41` says processes are matched by "that exact address"; since WP-0.S5c it is the address followed by end of value or `,`, in both bus variables.
- FU-46 extended (researcher): `docs/research/ARCH_PACKAGING.md` gets a top line "Superseded by D-72, kept for the record"; the Arch column of DEVELOPER_PREREQUISITES.md stays as unverified build-from-source notes (Q-54 default).
- FU-47 done in WP-0.5d. Was extended (test): MANUAL_TEST_CHECKLIST line 7 "Workstation (Debian 13, KDE Plasma, Wayland)", line 34 "Debian (deb)".
- FU-51 extended: design the D-71 file entry states.
- FU-53 (wdt-architect, next batch): SUPPLY_CHAIN.md after WP-0.5b reviews: JMH and the five named Gradle entries apply "outside the shipped classpaths" (jk1 cannot filter by configuration); zbus 5 skip wording (the lock has only zbus 5, cargo-deny warns unnecessary-skip: drop the skip or reword); a threat model line (the gates cover license regressions, advisories and sources, not malicious publishers; lock diffs need human review); registry pinning rule (npm `resolved` on registry.npmjs.org, enforced since WP-0.5b round 3); `.cargo/config.toml` and `.npmrc` changes need owner review; D-70 point 5 is a review convention; a Gradle POM with several licenses passes when one is allowed.
- FU-54 (lane E, devops, later or phase 3 refresh): Gradle supply chain hardening: `exclusiveContent` or content filters on google() and mavenCentral(), Gradle dependency verification (`verification-metadata.xml`), wrapper validation action in CI; Playwright Chromium download has no checksum.
- Note: the supply-chain workflow's nightly `schedule` runs only from the default branch, so it starts after promotion P1.
- OR-9 (owner request 2026-12-21, next architect batch, right after the WP-0.5b commit): with two of the owner's phones connected, the laptop shows incoming calls and incoming SMS from both. A per-phone setting on the computer marks which phones may send them (owner: "accept calls device list", better name wanted; orchestrator proposal: "Phone alerts", "Show calls and messages from this phone"). Today CALLS.md covers calls per device but not two phones at once (simultaneous calls, which phone a call belongs to, Linux HFP with two phones: research), and incoming SMS display is not in scope (only SMS reply, Q-14): needs a new decision (`RECEIVE_SMS` and `READ_SMS` or a notification listener, Play restricted SMS group, API 19 to 37 matrix, privacy), plan text (Phase 6 calls WPs), and owner questions.
- OR-10 (owner request 2026-12-21): a "Design system" button next to minimize in the desktop title bar, non-release builds only, opening the component catalog with all UI elements. Written into MASTER_PLAN WP-3.1; the architect adds the rule to D-65 or a new decision in batch 4 (button side and order with the window buttons, compiled out of release, catalog route absent from release). Android equivalent: Q-55.
- Owner report 2026-12-21: desktop cold start on Debian KDE Wayland shows a gray window, then the splash a few milliseconds later, with a placeholder logo instead of his launcher icon. Became WP-0.4h (D-57 point 5 fallback order for Wayland, owner's logo in splash, title bar and icons). OR-6's Android and `design/` part stays a lane E WP and takes the SVG from WP-0.4h.
- OR-9 done 2026-12-21 as D-73 (9533070), OR-10 as D-74; plan text applied; Q-56 to Q-58.
- FU-55 (wdt-researcher, batch with FU-43, FU-46, FU-50): D-73 and D-74 research: PipeWire 1.4+ and BlueZ with two phones' HFP connected at once (two SCO links, sink and source choice, `AudioGatewayTransport1.RejectSCO`); Android 13+ restricted settings for `RECEIVE_SMS`, `SEND_SMS`, `READ_CALL_LOG` on sideloaded and F-Droid installs; Android 16+ withholding one-time-code SMS from non-default SMS apps; multipart SMS in one broadcast on API 19 to 37 and the dual-SIM extra; whether Tauri 2 sets `TAURI_ENV_DEBUG` for `beforeBuildCommand` on `cargo tauri build --debug`.
- FU-56 done in WP-0.5c (SUPPLY_CHAIN.md row change goes to FU-57). Was (lane E, next WP there): drop the `zbus@5` skip from `desktop/deny.toml` and its SUPPLY_CHAIN.md row (D-70 status note); the WP that brings zbus 6 into the lock re-adds it.
- FU-51 extended: design gaps for D-73 (message toast, stacked call toasts, history per phone, Phone alerts rows, the phone's four switches) and D-74 (Design system button and Settings item).
- FU-57 (wdt-architect, batch 5): D-57 status note: Linux, X11 and Wayland, use the point 5 fallback order since WP-0.4h (precautionary: the private software-rendered recordings showed no non-canvas frame; the owner's real-GPU gray frame is the reason); D-57 point 11 and PERFORMANCE.md: `windowShown` mark exists, DS1 should end at it; DESIGN_INVENTORY.md: desktop splash (no reference frame) and the bare-glyph title bar logo (owner request), "v2.0" badge in WP-3.1; a test of the inline splash colors against `design/tokens.json` (with WP-0.6). Residual: 2 to 4 canvas-only frames (30 to 60 ms) between window shown and splash paint; removing them needs a page paint signal (an inline script), which D-57 point 6 forbids.
- FU-58 (lane E, devops, small, after WP-0.5d): harden `tools/package-check`: judge `default-src`, `script-src`, `connect-src`, `img-src` (no `*`, `unsafe-inline`, `unsafe-eval`, bare schemes; `data:` only in img-src) and `object-src 'none'`; a capability gate (no `remote`, no `*` window, no `dangerousRemoteDomainIpcAccess`); a `readelf -d` NEEDED check for appindicator and dbusmenu; artifacts named `*-unsigned`; cargo-tauri cache key or checksummed install.
- FU-57 extended (architect): DESIGN_INVENTORY.md and FIGMA_HANDOFF.md: launcher icon policy (adaptive glyph scale 1.0 inside the 33 dp safe zone, monochrome reuses the foreground, legacy square plate 40 of 48 dp, round full circle), Android color exceptions `launcher_icon_background` #191919 and `launcher_icon_glyph` #FFFFFF; `design/brand/` should get the logo mark and icon layers (owner, G11); CLAUDE.md note that Gradle connected tests need adb on port 5037, else install and `am instrument`; from the WP-0.5c security review: `WDT_STARTUP_TRACE` is a diagnostic honored in release builds and the trace writer stays bounded; once the app opens listeners, CI start steps bind loopback only or run in a network namespace; SUPPLY_CHAIN.md: zbus skip removed (only zbus 5.19.0 in the lock), the three RUSTSEC ignores stay; NSIS languages for D-48 in WP-8.4; WP-8.4 path remapping.
- FU-59 (lane E, with the next cmdline-tools pin change): a composite action under `.github/actions/` for the Android SDK setup shared by android.yml and android-emulator.yml; also decide whether the emulator PR trigger keeps its path filter when required checks are set before P1.
- FU-60 (lane A, wdt-android-engineer, small): `LegacyLauncherSmokeTest` is flaky on a headless API 19 emulator: each `ActivityScenario.close` takes about 46 s to destroy the activity against the test's 45 s limit, so one of its 3 tests fails at random; the build before WP-0.6a shows the same 46 s destroy. A flaky test is a bug: find why destroy takes 46 s on API 19 (not raise the limit blindly), keep the emulator log.
- FU-61 (done in WP-0.6b except the `styles.scss` alias rename, which waits for component work): placeholder h1 and h2 line heights from typography tokens; placeholder, title bar and failure view font sizes from tokens; `--color-text-strong` alias to `--color-accent-text`; `styles.scss` alias names (`--space-small`, `--color-surface`) switched to generated names when components change.
- FU-57 extended (architect): ARCHITECTURE.md row for `:design-resources` (bundled fonts and generated icon drawables, shared by both flavors; replaces `:design-fonts`); DESIGN_TOKENS.md section 4: the icon generator, the tint-at-use-site rule, Android name expansions (`sync` is `synchronize`); DESIGN_TOKENS.md still says "Style Dictionary 4" (now 5.8.1) and should describe the generator; DESIGN_INVENTORY: legacy `app:lineHeight` per layout, no letter spacing on API 19 and 20, design gaps (splash, placeholder, failure view, language picker, Android placeholder home); a third-party notices location for the OFL texts in `tools/design-tokens/font-licenses/` (WP-8.4 ships it).
- OR-7 done 2026-12-21 as D-66 (833db49). OR-7 (owner answer to Q-46 and TASKS.md, 2026-12-21): drop Windows 10 support. Windows 11 is the only supported Windows; Windows 10 may still run the app but is neither tested nor targeted. The main goal is Linux (the owner uses Debian; hobby project). Needs a superseding decision from the architect (platform matrix, CLAUDE.md platform line, OS_INTEGRATION.md, D-65 legend, any Windows 10 rows) and a priority note in MASTER_PLAN.md: Linux first.
- OR-4 (owner request 2026-12-15, TASKS.md): make the agent team more token efficient; slower development is acceptable. Applied as the token budget rules near the top of this file.
- FU-26 (wdt-architect, batched): D-44 and the packaging plan per Q-38 (Linux ships deb, rpm and an Arch Linux install script; no AppImage, so the LGPL bundling question disappears); D-60 confirmed by Q-39. WP-8.4 scope changes accordingly.

- WP-0.5 brief must also: run `cargo test -p wdt-desktop` on the Windows runner and launch the real app once (D-62 point 4 origin check, WP-0.4c security review); add a root `.gitattributes` with `eol=lf` (at least for `desktop/frontend/src/app/bridge/generated/ipc-contract.ts`), add `.idea/` to `.gitignore`.
- FU-1 (lane E, wdt-test-engineer): TRANSFER_RELIABILITY.md remove "or the relay" from F-N11, F-P4 to the Windows power request and a Linux inhibitor; I3, F-N2, F-P3, F-P4, F-P5 and section 7 copy only after D-35. MANUAL_TEST_CHECKLIST.md: 2.7 language and keep awake, remove 4.5 relay, add mismatched-code pairing step and window chrome checks for H2. TEST_STRATEGY.md: dark-theme screenshots only, Russian and Ukrainian smoke set.
- FU-2 (docs/design): DESIGN_INVENTORY.md G1 deferred, G6 drop All-files, G14 drop relay, G9 answered by D-31, G15 to PAIRING.md, new gaps (Language and keep awake rows, full-name title bar, navigation without Files on API 30+); DESIGN_TOKENS.md section 3 dark contrast correction and Style Dictionary 5; new translation glossary.
- FU-3 (wdt-researcher, after WP-0.2): R-1 Google Play policies (SEND_SMS, READ_CALL_LOG, connectedDevice foreground service, battery optimization, two minSdk bundles, Play on API 19 to 23, Play App Signing with the owner's key); R-2 F-Droid reproducible builds and oldest client Android; R-3 requestLegacyExternalStorage on API 29 with targetSdk 37, legacy photo picker on API 19; R-4 Tauri frameless window (snap layouts hit test, resize, shadow, Linux move and resize, XDG button layout); R-5 Linux idle-sleep inhibitor, PowerSetRequest on Modern Standby; R-6 localization tooling (Angular runtime ICU, Fluent, NSIS and WiX ru/uk, generateLocaleConfig, Cyrillic in Inter and JetBrains Mono).
- FU-5 (wdt-researcher, after FU-3): VERSION_BASELINE.md Pins table per D-38 (legacy AndroidX, AGP 9.4.1, Gradle 9.8.1, JDK 17, TypeScript 6.0.x, detekt alpha.8, specta trio); BouncyCastle to jdk15to18 (D-42); rows for navigation3-ui and adaptive Navigation 3; ktlint Gradle plugin license and ktlint 2.0 support; Style Dictionary 5 header option; specta rc.29 override for the 64-bit newtype; binding-generator.md impact moves derives to wdt-ipc-contract; DESIGN_TOKENS.md Style Dictionary 5 goes to FU-2.
- FU-7 became WP-0.4d. Was: (wdt-rust-engineer, lane B): D-49 extends the `wdt-ipc-contract` guard test to fail on a `T | null` property not marked optional, and forbids per-field `rename` attributes there.
- FU-8 done 2026-12-14. Was (orchestrator): CODING_STYLE.md section 2 sentence on the `Cargo.lock` header, and section 5 observer examples matching D-50 (texts in the FU-6 report: Kotlin `transform` over `EventStreamOutcome`, Rust `filter_map(|event_outcome| ready(event_outcome.ok()))`). No agent lane covers `docs/style/`; apply after WP-0.3 so the Kotlin example matches the real API.
- FU-10 done 2026-12-14. Was (wdt-researcher): VERSION_BASELINE.md per D-39, D-51, D-52, D-55 and the WP-0.3 review: AGP 9.5.3 adopted (pin ends), JDK split into daemon 21 and toolchain 17, compileSdk 37.1, tracing 1.2.0 platform pin, multidex deprecation with a primary source for the removal version, legacy test pins (runner 1.6.2, core 1.6.1, ext junit 1.2.1), modern test libraries, junit 4.13.2, coroutines-test 1.11.0, activity-compose, lifecycle-runtime-compose, Robolectric 4.18.1, foojay resolver 1.0.0, androidx.core 1.19.1 in modern; note that CI must not install the metrics-collecting Android CLI that sdkmanager downloads.
- FU-11 done 2026-12-14. Was: D-55 and the platform matrix must not assert that AGP 11 removes legacy multidex; no primary source found (AGP 9.5.3 still ships the multidex tasks without a deprecation notice). Keep the exit plan version-neutral.
- WP-0.5 brief additions from FU-10: junit 4.13.2 is EPL-1.0 (test-only, never shipped) for the license allow list; CI installs SDK packages with `--no-metrics` (or `~/.androidrc`) and a pinned cmdline-tools version.
- FU-12 (WP-2.x brief): state holders expose one StateFlow once they own a scope; collapse HomeStateHolder `initialViewState` plus `viewState` (CODING_STYLE §5). Replace the test-only `WdtApplicationGraph.currentSessionStatus` accessor if WP-1.x adds no production caller.
- FU-13 done 2026-12-14. Was: record in D-56 that the module-boundaries check rejects any dependency, including test configurations, from a module without the unshipped convention on one with it (stricter than "no Android module"); WP-1.11 must place simulation-based tests accordingly.
- OR-1 done 2026-12-14 (D-58, PERFORMANCE.md, MASTER_PLAN Phase 8 and WP-0.4e, 1.13, 2.12, 3.10). Was (owner request 2026-12-14, architect then orchestrator): add a profiling and optimisation phase at the end of MASTER_PLAN.md, so the desktop and Android apps run as fast as possible. The architect proposes performance budgets and the measuring tools; the owner calls this really important.
- OR-2 decided 2026-12-14 (D-57); WP-0.4c implements it. Was (owner request 2026-12-14, architect then WP-0.4c): fast desktop cold start with a splash screen drawn inside the main window itself, no separate small splash window; everything else loads behind it until the app is fully ready. Becomes D-57 before the WP-0.4c brief.
- OR-3 (owner answer to Q-29, 2026-12-14): document the Linux build prerequisites in the README for Debian, Arch Linux and Fedora. The researcher verifies the package names; WP-0.4c writes `desktop/README.md`.
- FU-14 done 2026-12-14 (6af96e9). Was (wdt-architect): fold the owner's answers into decisions: Q-23 option B into D-35; Q-35 makes `com.revik.wdt` final in D-53; Q-32 Google Play is deferred (no Play work in v2.0 for now; D-29, D-45); Q-24, Q-25, Q-26, Q-33, Q-34 confirm the defaults; Q-27 the owner reviews ru and uk strings later; Q-22 accepted.
- FU-15 done 2026-12-14 (D-44 revised; Q-38). Was (wdt-architect, after FU-14): license policy for system libraries loaded at run time. The Linux tray uses `libayatana-appindicator` (GPL-3.0-only on Arch) through the distribution, not copied into the repository. Decide whether D-44 covers system libraries, and whether an owner question is needed (DEVELOPER_PREREQUISITES.md).
- OR-3 research done 2026-12-14 (DEVELOPER_PREREQUISITES.md): Debian 13 built; Arch, Fedora 45 and Windows from package indexes and docs only. WP-0.4c writes the READMEs from it and states which platforms were not built.
- FU-16 done 2026-12-14 (D-06 rules 1 to 10, D-08 listener, PROTOCOL.md 4.2 to 4.7, hostile-key vectors). Was (wdt-architect, before WP-1.1): S1 security findings into PROTOCOL.md and DECISIONS.md: low-order X25519 rule under D-06 with a conformance vector (snow accepts, BouncyCastle rejects); whole-handshake deadline and per-record silence (also CROSS_LANGUAGE_NETWORKING.md line 64); message 1 exact size, handshake message size limits, fingerprint check before message 3; any Noise failure ends the connection; rate limit and cap on unauthenticated handshakes; minimal DeviceHello in message 2 and the listener in Hidden mode; simultaneous connections. Details in reviews/WP-0.S1a.md.
- FU-17 (lane E, wdt-test-engineer, with FU-1): TRANSFER_RELIABILITY.md per D-35 option B: the I3 bound in section 1, F-N2, F-P3, F-P4, F-P5 wording in section 3, the "after 24 hours" text in section 7.
- FU-18 done 2026-12-14 (PROFILING_AND_CLOCKS.md). Was (wdt-researcher, after the D-57 questions): D-35 clocks (Linux CLOCK_MONOTONIC in suspend, Windows QueryUnbiasedInterruptTime, Android SystemClock.uptimeMillis; Rust and Kotlin APIs); benchmark and profiling tools (Rust benchmark crate, flame graphs, JMH plugin for Gradle 9.8 and Kotlin 2.5, Macrobenchmark and Perfetto minimum API, Baseline Profiles with reproducible builds, Angular DevTools in WebView2); API 19 tools (dumpsys gfxinfo, Traceview, systrace with androidx.tracing 1.2.0); ffmpeg capture license and runner availability.
- FU-19 done 2026-12-14 (FU-19-tray-crypto-lint.md). Was (wdt-researcher, after FU-18): tray library licenses (libayatana-appindicator and libappindicator upstream); Tauri bundler deb and rpm recommended-dependency fields and which libraries the AppImage bundler copies; whether the tray crate panics without AppIndicator; snow 0.10.x custom resolver API and `Dh::dh` signature; RFC 5869 HKDF crate, `subtle`, `zeroize` versions and licenses; detekt 2.0.0-alpha.8 `ForbiddenMethodCall` configuration.
- FU-20 (lane E, with FU-1 and FU-17): TRANSFER_RELIABILITY.md section 6: `sessionClosed` trace gains `handshakeFailureKind`; `duplicateSession` recovery class transient; netem scenarios local only (Q-37).
- FU-22 became WP-0.3c. Was (lane A, wdt-android-engineer; before WP-1.4 adds ForbiddenMethodCall): detekt rules that need type resolution are silently skipped by the plain `detekt` task. Wire `detektMain`, `detektTest` and the per-variant tasks into `check`, prove a type-resolution rule fires on a deliberate violation, and update the CLAUDE.md static checks command.
- FU-25 done 2026-12-15 (single-instance already uses `zbus` 5, so `ksni` adds no extra major; `fluent-bundle` 0.16 still brings `unic-langid` back when WP-3.9 adds it). Was FU-25 (wdt-researcher): VERSION_BASELINE rows for `rustix` 1.1.6, `windows-sys` 0.101.0 and `toml` (D-59), and `tracing` 0.1.45, `tracing-subscriber` 0.3.24, `tauri-plugin-single-instance` 2.5.5, `tauri-plugin-dialog` 2.9.0 (pulls `tauri-plugin-fs`), `sys-locale` 0.3.2, `fluent-langneg` 0.14.2 (uses `icu_locid`) from WP-0.4c; `libdbus-1-dev` in DEVELOPER_PREREQUISITES.
- FU-23 and FU-24 done 2026-12-15. Note: `ksni` 0.3.9 pulls `zbus` 5 while the baseline is `zbus` 6.6.0; two majors are accepted until `ksni` moves (the `cargo deny` duplicate check in WP-0.5 allows this pair, revisit at the phase 3 dependency refresh). Was FU-24 (wdt-researcher, with FU-23): VERSION_BASELINE rows for `tray-icon` and `ksni` 0.3.9; remove the AppIndicator development package from DEVELOPER_PREREQUISITES.md (D-44 tray rule).
- FU-23 (wdt-researcher): correct the old Arch-based GPL tray flag in DEVELOPER_PREREQUISITES.md and DESKTOP_STARTUP.md per FU-19 (library code LGPL; companion libraries in the AppImage carry GPL-3 files).
- Q-31 (SessionStart hook) not added: the Claude settings folder is owner-only and protected; the owner may add it.
- FU-9 done in 2b9671c. Was: VERSION_BASELINE.md add `gdk` 0.19.0 as direct dependency, `@angular/localize` 22.3.3, the Fluent crates and `sys-locale`; correct `tao` to Apache-2.0 only; note `ashpd` not adopted; find the AGP 9 name of the setting that limits packaged locales.
- WP-0.5 brief additions from WP-0.4b review: npm license allow list must cover `caniuse-lite` (CC-BY-4.0, build-time data; ask the architect to amend D-44); decide an npm install-script allow list (esbuild, `@parcel/watcher`, lmdb, msgpackr-extract); `npm run e2e` downloads Chromium (cache it).
- WP-0.4c brief additions (applied in the brief 2026-12-14): the effective language comes from Rust (D-48), replacing the `wdt.language` localStorage stand-in; confirm or rename the provisional IPC names `send_files`, `watch_transfer_progress`, `transfer-state-changed`.
- FU-2 addition: DESIGN_INVENTORY.md gap for the narrow window layout and Linux edge resize handles.
- FU-4 done (D-38 to D-44). Was: (architect, after WP-0.2): decide detekt 2.0.0-alpha vs 1.23.8, build JDK, Navigation 3 vs navigation-compose, bcprov-jdk18on vs jdk15to18, binding generator specta (pre-release) and `rename_all_fields = "camelCase"` on wire enums.
