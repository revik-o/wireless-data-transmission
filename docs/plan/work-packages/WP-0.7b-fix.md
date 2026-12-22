# WP-0.7b-fix: netem scenario skipped in CI, because iproute2 on ubuntu-24.04 has no `seed`

- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope: `tools/transfer-lab/`, `.github/workflows/reliability.yml`
- Depends on: WP-0.7b, d1492ab
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Problem

Reliability CI run 50968964867 (commit d1492ab) reported `network-moderate-loss-and-reordering` as `skipped`. The output was: "requires netem: the kernel or tc cannot create a netem qdisc (/usr/sbin/tc qdisc replace dev lo root netem delay 1ms seed 1 exited with 1: What is "seed"?)".

The runner's iproute2 does not know the netem `seed` option. The kernel module is present. The skip is honest, but CI loses its only F-N6 scenario.

## Scope

1. The capability probe tests netem without `seed`. A separate probe detects whether `seed` is supported.
2. When `seed` is unsupported, the scenario still runs without it. The report records `netemSeeded: false` and the reason, because the run is then not bit-reproducible.
   - The result must not become `skipped` for this reason alone.
   - The invariants must not depend on the exact packet pattern.
3. Unit tests cover both probe outcomes and the command line built for each.
4. Do not rerun the full CI suite locally beyond one verification run. CI on the push is the proof for the runner.

## Acceptance criteria

- `cd tools/transfer-lab && python3 -B -m unittest discover -s tests -t .` passes.
- `python3 tools/transfer-lab/transfer_lab.py selftest` passes.
- One local `run --suite ci`: report the result of each scenario.
- The style gate and actionlint are clean.
- Report under 10 lines.
