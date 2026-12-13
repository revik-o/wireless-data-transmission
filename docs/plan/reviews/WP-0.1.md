# Reviews: WP-0.1 Repository restructure

## wdt-code-reviewer (round 1)

Verdict: APPROVE

Blocking: none.

Non-blocking findings, all applied by the engineer before the commit and checked by the orchestrator:

1. `NOTICE:1` used an ASCII hyphen in the project name; README uses the em dash. Fixed: `WDT — Wireless Data Transmission`.
2. `desktop/README.md:5` crate list read as complete but omitted `wdt-eventstream`, `wdt-simulation`, `wdt-quickshare`, `wdt-relay`. Fixed: list starts with "for example".
3. `README.md` repository layout omitted `app-refs/`. Fixed.
4. `README.md` described placeholder folders `android/` and `desktop/` in the present tense. Fixed: "will hold".

Checks run by the reviewer:

- `git ls-files Android Windows | wc -l`: 0; both folders absent on disk.
- Top-level tree contains every entry of acceptance criterion 2.
- `LICENSE` SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`, 11358 bytes, identical (`cmp`) to https://www.apache.org/licenses/LICENSE-2.0.txt.
- `python3 tools/style-gate/style_gate.py check --all`: 158 files, no problems, exit 0.
- `git status --porcelain`: only scope paths.
- All README links resolve to tracked files.

Note: remaining mentions of `Android/` and `Windows/` in DECISIONS.md, MASTER_PLAN.md, DECISIONS_NEEDED.md and PLANNING_RESEARCH.md describe history and stay as they are.

Security and design reviews: not required (no tags).
