# Style gate

Checks the owner's mechanical style rules on source files:

- `no-comments` (blocking): any comment in Kotlin, Rust, TypeScript, JavaScript, HTML, CSS, SCSS, XML or Python. Detection uses tree-sitter grammars, so `//` inside strings, URLs, regular expressions and raw strings is not reported.
- `no-implicit-it` (blocking): Kotlin lambdas that use the implicit `it`.
- `full-names` (advisory): declared names with abbreviations or single letters. The word lists live in `configuration.json`. Allowed acronyms are under `allowedWords`.

## Setup

```
python3 -m pip install -r tools/style-gate/requirements.txt
```

## Usage

| Command | Use |
|---|---|
| `python3 tools/style-gate/style_gate.py check --changed` | Uncommitted changes and untracked files (on the integration branch, "changed" means changed against HEAD). Exit code 1 on problems |
| `... check --changed --scope=android/` | The same, limited to one lane or path prefix; repeat `--scope=` for several |
| `python3 tools/style-gate/style_gate.py check --all` | Every tracked file |
| `python3 tools/style-gate/style_gate.py check <paths>` | Given files |
| `... check --changed --no-naming` | Comments and implicit `it` only |
| `... post-tool-use` | Claude Code hook after Edit and Write. Exit code 2 shows the problems to the agent |
| `... subagent-stop` | Claude Code hook when an engineer agent finishes. It checks only the agent's lane from `tools/agent-lanes.json`, so one engineer is never blocked by another lane's unfinished work. Exit code 2 keeps it working once, if comments or implicit `it` remain |

The integration branch comes from the `WDT_INTEGRATION_BRANCH` environment variable, default `v2.0.0-AI-agents`.

Generated, vendored and build folders are excluded by `excludedPathPatterns`. Add a pattern only when a generator cannot be configured to emit no comments, and record why in `docs/research/VERSION_BASELINE.md`.
