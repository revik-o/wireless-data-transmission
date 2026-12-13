# How to start the WDT agent build

This kit turns your repository into a project that Claude Code agents can build: rules, plan, specs, agent team, an automatic style gate, a branch guard, and the plan for a transfer reliability lab. Read this once, do the setup, then start the orchestrator.

## What is in the kit

| Path | Purpose |
|---|---|
| `CLAUDE.md` | Rules every agent loads: your code style, key decisions, repository map, workflow |
| `.claude/agents/` | 11 agents: an Opus orchestrator and reviewers, Sonnet engineers |
| `.claude/settings.json` | Model default, permissions, and the hooks for the branch guard and the style gate |
| `.claude/skills/` | `/wdt-status`, `/wdt-next`, `/wdt-checkpoint`, `/wdt-promote` |
| `docs/plan/` | Master plan, status board, open questions for you, workflow, work package template |
| `docs/architecture/` | Decisions, architecture, Android API-level matrix, Kotlin and Rust networking design |
| `docs/protocol/PROTOCOL.md` | Draft wire protocol shared by Kotlin and Rust, with reliability rules |
| `docs/style/CODING_STYLE.md` | Your style rules with Kotlin, Rust and TypeScript examples |
| `docs/design/` | Inventory of your screenshots, missing designs, Figma handoff |
| `docs/features/` | Calls, clipboard and OS integration specifications |
| `docs/testing/` | Test strategy, transfer reliability lab, your manual checklists for H1 to H4 |
| `docs/research/` | Facts and sources behind the decisions, version baseline |
| `tools/style-gate/` | Tested checker for comments, implicit `it` and abbreviations |
| `tools/branch-guard/`, `tools/agent-lanes.json` | Tested hook that keeps agents on `v2.0.0-AI-agents` and inside their folders |
| `tools/transfer-lab/` | Design of the fault-injection lab; agents build it in WP-0.7 |
| `tools/github/rulesets/` | GitHub rulesets for `main` and `v2.0.0-AI-agents`, applied by you |
| `app-refs/` | Your 20 Figma screenshots, renamed to plain ASCII names |

## The branch policy in one paragraph

Agents work only on `v2.0.0-AI-agents` (your repository's default branch is `main`; there is no `master`). There are no other branches, no worktrees, no tags and no merges. Engineers edit files in their own folder lane and never commit. The orchestrator commits each reviewed work package as one commit and pushes it, and CI runs on every push. `main` changes only when you pass a checkpoint (H2, H3, H4), run `/wdt-promote`, and merge the pull request it opens. While you test a checkpoint, agents push only fixes for your findings, so `main` receives exactly what you tested. Decision D-24 has the details.

## One-time setup

Run Claude Code on the Arch Linux workstation if you can. Android emulators need KVM, and the hooks use bash. Windows builds run in GitHub Actions.

1. Install: Claude Code (latest), git, GitHub CLI (`gh auth login`), a JDK as required by the current Android Gradle Plugin (17 or newer), Android command-line tools with the emulator and system images for API 19 (x86) and API 37 (x86_64), Rust through rustup, Node.js Active LTS, Tauri's Linux packages (WebKitGTK 4.1, libayatana-appindicator, librsvg), Python 3, `jq`, `iproute2`, `nftables` or `iptables`, and the Toxiproxy release binary (MIT) for the reliability lab.
2. In your repository:
   ```
   git switch v2.0.0-AI-agents
   ```
   Copy everything from this kit into the repository root, including the hidden `.claude/` and `.gitignore`. From the folder that contains the unzipped kit: `cp -r wdt-agent-kit/. /path/to/wireless-data-transmission/`. Then, in the repository:
   ```
   python3 -m pip install -r tools/style-gate/requirements.txt
   python3 tools/style-gate/style_gate.py check tools/style-gate/style_gate.py tools/branch-guard/branch_guard.py
   python3 tools/branch-guard/branch_guard.py check "git push origin main"
   git add -A && git commit -m "Add agent kit" && git push origin v2.0.0-AI-agents
   ```
   The third command must print `BLOCK: ...`. You make this first commit yourself, in your terminal.
3. Protect the branches on GitHub. Rulesets are the real lock; the local guard only stops mistakes early:
   ```
   gh api --method POST repos/revik-o/wireless-data-transmission/rulesets --input tools/github/rulesets/main.json
   gh api --method POST repos/revik-o/wireless-data-transmission/rulesets --input tools/github/rulesets/integration-branch.json
   ```
   `main` then accepts changes only through pull requests merged with a merge commit, and neither branch can be force-pushed or deleted. After WP-0.5, the orchestrator lists the CI check names in DECISIONS_NEEDED.md (Q-16). Add them as a `required_status_checks` rule to the `main` ruleset in the repository settings, under Rules, then Rulesets.
4. Optional, stronger: let the agents use a separate GitHub account. Create a bot account, invite it with write access, give it a fine-grained token for this repository only (contents, pull requests, read access to actions), and log in with it in the terminal where you run Claude Code. Set `GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`, `GIT_COMMITTER_NAME` and `GIT_COMMITTER_EMAIL` for it in `.claude/settings.local.json` under `env`. Then add a "Restrict updates" rule to the `main` ruleset with yourself as the only bypass actor, so only you can merge into `main`, even if every local guard failed.
5. Optional but useful: connect Figma (see `docs/design/FIGMA_HANDOFF.md`) and paste your file link there.
6. Answer what you can in `docs/plan/DECISIONS_NEEDED.md`. Q-01 (license) and Q-03 (Android UI approach) matter first. Unanswered questions run with the proposed default.
7. For the reliability lab on your workstation: network scenarios run without root in user namespaces. Scenarios that need loop mounts (FAT32 images) or kernel modules (netem) use `sudo -n` and report "skipped" without it. To run them, allow passwordless sudo for the single helper the lab README names, or run the lab in a privileged container. CI runs everything. (I can not do this).

## Start

```
claude --agent wdt-orchestrator
```

The orchestrator reads the plan and status, summarizes, and starts with WP-0.1 and WP-0.2. Each reviewed work package becomes one commit `WP-<id>: <title>` on `v2.0.0-AI-agents`, with its review record in `docs/plan/reviews/`.

Permissions: file edits by agents are accepted automatically. Shell commands outside the allowlist in `.claude/settings.json` ask you first. For long unattended runs, use Claude Code's auto permission mode if your plan offers it, or run the session inside a VM or dev container.

## While it runs

| You want to | Do this |
|---|---|
| See where things stand | `/wdt-status`, or read `docs/plan/STATUS.md` |
| Go one work package at a time | `/wdt-next` |
| Promote a passed checkpoint to `main` | Write `Result: PASSED` in the checkpoint file, run `/wdt-promote`, then merge the pull request on GitHub with "Create a merge commit" |
| Stop and continue later | Exit. Next time run `claude --agent wdt-orchestrator` again. State is in the files |
| Answer a question | Edit `docs/plan/DECISIONS_NEEDED.md`, or tell the orchestrator in chat |
| Change a model | Edit `model:` in the agent file. Example: `fable` for the architect if your plan includes it |
| Change agent files, settings, the guard or the lanes | Edit them yourself. Agents cannot change `.claude/`, `tools/branch-guard/` or `tools/agent-lanes.json` |
| Use Claude for your own work on another branch | Start that session with `WDT_BRANCH_GUARD=off claude`. Never start the orchestrator that way |

## Who runs on which model

| Role | Model |
|---|---|
| Orchestrator, architect, code, security and design reviewers | Opus |
| Android, Rust, Angular, DevOps and test engineers, researcher | Sonnet |

## What stays with you

- Checkpoints H1 to H4: about 45 to 120 minutes each on your real devices, partly guided by `tools/transfer-lab/device_campaign.py`. The orchestrator prepares builds and a checklist, then waits for your results.
- Merging the promotion pull requests P1 to P3 into `main`, and tagging releases.
- The GitHub rulesets, and the optional bot account.
- Figma exports for the gaps listed in `docs/design/DESIGN_INVENTORY.md`, especially the light theme, the calls UI and the error and waiting states.
- Signing keys, the SignPath application for Windows signing, and any store accounts.
- Decisions marked blocking.

Expect a large number of agent sessions for a project of this size. With one branch, at most two engineering lanes run in parallel (Android and desktop). Check your usage regularly.
