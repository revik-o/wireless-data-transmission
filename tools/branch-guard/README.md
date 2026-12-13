# Branch guard

A Claude Code hook that enforces decision D-24: agents work only on `v2.0.0-AI-agents`, inside their lanes, and only the orchestrator changes history. It stops mistakes early. The GitHub rulesets in `tools/github/rulesets/` are the real lock.

Owner-only: agents cannot edit this folder, `tools/agent-lanes.json` or `.claude/`.

## What it checks

On every Bash, PowerShell, Edit, Write, MultiEdit and NotebookEdit call (PreToolUse hook), inside this repository only:

| Area | Rule |
|---|---|
| Branch | File edits, commits, pushes and pulls only while the checkout is on `v2.0.0-AI-agents` |
| Branches and worktrees | No `git switch` or `checkout` to another branch, no branch creation, renaming or deletion, no worktrees, no fetching into local branches |
| History | No merge, rebase, cherry-pick, revert, stash, tag, amend, `reset` that moves HEAD, or `clean` |
| Commits | Only with an explicit path list (`git commit -m "..." -- <paths>`), never `-a` |
| Push | Only to `origin v2.0.0-AI-agents`; no force, no deletion, no `--all`, `--mirror` or `--tags` |
| GitHub CLI | No merging, approving, closing or reopening pull requests; the only pull request is `--base main --head v2.0.0-AI-agents`; `gh api` read-only; no releases, secrets, variables, rulesets or repository settings |
| Who | Only agent types in `committingAgentTypes` (the orchestrator) and your own sessions commit, push, pull or change anything on GitHub |
| Lanes | Agents listed in `writablePathPrefixesByAgentType` may write only under their prefixes, with tools and with path-taking git commands |
| Protected paths | No agent writes to `.claude/`, `.git/`, `tools/branch-guard/` or `tools/agent-lanes.json`, with tools or shell commands |
| Parsing | Compound commands, `cd`, `git -C`, wrappers such as `env` and `sudo`, `bash -c`, `eval` and command substitution are followed |

Every block prints a reason that starts with `WDT branch policy:` and tells the agent what to do instead.

## Files

| File | Content |
|---|---|
| `branch_guard.py` | The hook: `pre-tool-use`, `session-start`, and `check` for dry runs |
| `configuration.json` | Integration branch, remote, promotion target, protected paths |
| `../agent-lanes.json` | Lanes per agent type and the agent types that may commit, shared with the style gate |

## Dry runs

```
python3 tools/branch-guard/branch_guard.py check "git push origin main"
python3 tools/branch-guard/branch_guard.py check --agent-type=wdt-android-engineer "git add -N desktop/Cargo.toml"
```

Exit code 0 means allowed, 2 means blocked.

## Your own sessions

The guard runs in every Claude Code session in this repository, also yours. For your own work on another branch, start Claude Code with `WDT_BRANCH_GUARD=off claude`. Never start the orchestrator that way. Your terminal outside Claude Code is not affected.
