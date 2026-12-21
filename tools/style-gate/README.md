# Style gate

Checks the owner's mechanical style rules on source files:

- `no-comments` (blocking): any comment in Kotlin, Rust, TypeScript, JavaScript, HTML, CSS, SCSS, XML or Python. Detection uses tree-sitter grammars, so `//` inside strings, URLs, regular expressions and raw strings is not reported.
- `no-implicit-it` (blocking): Kotlin lambdas that use the implicit `it`.
- `full-names` (advisory): declared names with abbreviations or single letters. The word lists live in `configuration.json`. Allowed acronyms are under `allowedWords`.

## Setup

```
python3 -m pip install -r tools/style-gate/requirements.txt
```

On a workstation without pip, install the pinned wheels into a repository-local folder instead. The gate puts `tools/style-gate/.python-packages` at the end of the module search path when that folder exists, so it can never shadow a standard library module, and the Claude Code hooks, which run the system `python3`, find the parser without any environment variable. The folder is ignored by git.

1. For every line of `tools/style-gate/requirements.txt`, download the wheel of that exact version from PyPI that matches the host (for Linux x86_64 and Python 3.13 that is the `manylinux` `x86_64` wheel, `cp310-abi3` or `cp313`, or `py3-none-any`).
2. Extract each wheel into the folder: `python3 -m zipfile -e <wheel file> tools/style-gate/.python-packages`.
3. Check it: `python3 -B tools/style-gate/style_gate.py check --all` must print a line that starts with "WDT style gate:" and exit 0, not the "dependencies are missing" message.

`requirements.txt` has exact version pins but no `--hash` pins: pip's hash mode needs a hash for every wheel of every platform and Python version a developer machine or CI may pick (41 files for `tree-sitter 0.27.0` alone), and one missing hash fails the install.

Without the folder and without an installed parser the gate fails closed, see the exit codes below.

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

## Exit codes

| Mode | Parser installed | Parser missing |
|---|---|---|
| `check` | 0 clean, 1 problems found | 3, with the install message on standard error |
| `post-tool-use` | 0 clean, 2 problems found (shown to the agent) | 2, with the install message on standard error, so Claude Code tells the agent right after the edit and the edit never passes unchecked in silence |
| `subagent-stop` | 0 clean, 2 blocking problems found | 0, with the install message and a warning on standard error that the check stopped early |

A missing parser is detected before any file is parsed, in every mode, and never ends in a traceback. Python files are checked with the standard library tokenizer and need no parser. Excluded files never reach the parser.

`subagent-stop` stays at 0 on purpose. The hook runs when an engineer agent finishes, and exit code 2 would send the agent back to work on a problem it cannot fix, because the missing parser belongs to the workstation, not to its change. The warning makes the gap visible, and CI runs the gate with the pinned parser on every push, so nothing unchecked reaches `main`.

## Output of `check`

```
WDT style gate: 12 files checked, 3 skipped by exclusions, no problems found.
```

Only files of a checked type count. Files of other types (Markdown, JSON, images) are in neither number. When every source file in scope is excluded, the line ends with "Every source file in scope is excluded, so nothing was checked." and the run still exits 0, so read the first number.

## Checking spike code for real

`spikes/**` is excluded, so the normal run checks no spike code. To check a spike, copy the gate to a new folder in the scratchpad (the target must not exist yet, or `cp -r` nests the copy one level deeper), remove that one pattern from the copy, and run the copy inside the repository:

```
mkdir -p "$SCRATCHPAD"
cp -r tools/style-gate "$SCRATCHPAD/spike-gate"
python3 -I -c "import json,sys; configuration_path=sys.argv[1]; configuration=json.load(open(configuration_path)); configuration['excludedPathPatterns'].remove('spikes/**'); json.dump(configuration, open(configuration_path,'w'), indent=2)" "$SCRATCHPAD/spike-gate/configuration.json"
python3 "$SCRATCHPAD/spike-gate/style_gate.py" check --all --scope=spikes/S1
```

The copy reads its own `configuration.json` and finds the repository from the working directory. Never change `configuration.json` in `tools/style-gate` for this.

## Tests

```
python3 -B -m unittest discover -s tools/style-gate/tests
```

The tests simulate a missing parser by blocking the `tree_sitter` import, so they run with or without the parser installed. The one test that needs the real parser is skipped, with a message, when it is absent. `-t .` cannot be used because the folder name `style-gate` is not an importable package name.

The integration branch comes from the `WDT_INTEGRATION_BRANCH` environment variable, default `v2.0.0-AI-agents`.

Generated, vendored and build folders are excluded by `excludedPathPatterns`. Add a pattern only when a generator cannot be configured to emit no comments, and record why in `docs/research/VERSION_BASELINE.md`.
