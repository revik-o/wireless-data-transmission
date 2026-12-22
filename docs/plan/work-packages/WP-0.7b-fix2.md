# WP-0.7b-fix2: netem scenarios run locally only (owner answer Q-37)

- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope: `tools/transfer-lab/`, `.github/workflows/reliability.yml`, `docs/testing/TRANSFER_RELIABILITY.md`
- Depends on: WP-0.7b-fix, aa75520
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Problem

The owner answered Q-37 (docs/plan/DECISIONS_NEEDED.md): "No need use GitHub. Just check locally." MASTER_PLAN.md line 515 records it: netem (loss and reordering) scenarios run only locally on the owner's workstation, never in GitHub CI, and the lab reports them as "local only" in CI runs.

The WP-0.7b brief wrongly asked for a netem scenario in the CI suite. That was an orchestrator error.

## Scope

1. Move `network-moderate-loss-and-reordering` out of the `ci` suite into a `netem` suite. The owner runs `python3 tools/transfer-lab/transfer_lab.py run --suite netem` locally before each promotion; sudo or rootless both work.
2. CI runs must list every netem scenario as `localOnly`, with the reason "netem scenarios run on the owner's workstation (Q-37)". This is a distinct result class: not `passed`, not `skipped`, and not failing.
   - Detect CI through `GITHUB_ACTIONS=true`, or have the workflow pass an explicit `--environment ci` flag. The explicit flag is preferred.
   - Running a netem scenario with that flag gives `localOnly` without touching tc.
3. `.github/workflows/reliability.yml`: remove the `linux-modules-extra` install and the `modprobe sch_netem` lines. Keep dosfstools and iproute2 if still needed.
4. Keep the probe-split and unseeded logic from WP-0.7b-fix for local runs.
5. TRANSFER_RELIABILITY.md section 5, L2: state the rule and the command.
6. README: the `netem` suite and the `localOnly` class.
7. Tests: the CI flag yields `localOnly` for netem scenarios, and local runs are unchanged.

## Acceptance criteria

- Unit tests pass, and selftest passes.
- One local `run --suite ci` and one local `run --suite netem`: report the results.
- actionlint and the style gate are clean.
- Report under 10 lines.
