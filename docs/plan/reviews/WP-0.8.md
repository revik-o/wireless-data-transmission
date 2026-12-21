# WP-0.8 reviews

## Engineer report, round 0 (summary, 2026-12-21)

- `import_tree_sitter()` guards every parser import and raises `MissingStyleGateDependencies`; `classify_file()` returns checked, excluded or ignored; `check` prints "N files checked, M skipped by exclusions" and says so when everything in scope was excluded; `subagent-stop` stays 0 with a warning.
- Without the parser: `check` exit 3, `post-tool-use` exit 2 on standard error, `subagent-stop` exit 0; no traceback. Python and excluded files need no parser and still pass.
- Tests: `tools/style-gate/tests/test_style_gate.py`, 11 tests (2 parser tests skipped with a message when the parser is missing). `check --all`: 396 checked, 293 excluded, no problems.
- CI: one step "Unit tests of the style gate" in `.github/workflows/style-gate.yml`. actionlint not available on this host.
- Deviation: the brief's `-t .` discover form fails (hyphen in `style-gate`); uses `python3 -B -m unittest discover -s tools/style-gate/tests`.

## wdt-code-reviewer, round 1

Verdict: APPROVE (with a host impact note the orchestrator acts on)

- All acceptance criteria met: parser imports only through `import_tree_sitter()` (`parse_source` line 167); exit codes 3, 2 on standard error, 0 with warning; counts from `classify_file`; CI step after "Install the grammars"; configuration untouched; no comments, full names. New tests fail against the old `style_gate.py` (not vacuous).
- Host impact: the registered post-tool-use hook (owner-only Claude settings, line 119) runs the system `python3`, which has no `tree_sitter` on this host, so every edit of a Kotlin, Rust, TypeScript, HTML, CSS, SCSS or XML file now reports exit 2 with the install message. A PostToolUse exit 2 does not undo the edit; it tells the agent. The parser must be available to the hook on a durable path. Orchestrator: solved inside lane E with a repository-local, git-ignored package folder that the gate adds to its import path (fix round 1).
- Non-blocking: README:32 "the edit is blocked" is wrong for PostToolUse; `style_gate.py:532` warning should say the check stopped early; README:52 snippet names `p`, `c` and `cp -r` nesting; `test_a_python_comment_is_found_without_the_parser` belongs in `MissingParserTest`; `classify_file` runs twice per file (fine).

## Engineer report, fix round 1 (summary, 2026-12-21)

- `prepend_local_packages_directory_to_search_path()` puts `tools/style-gate/.python-packages` first on `sys.path` once, when it exists; called by `import_tree_sitter()`; absent folder still fails closed. Root `.gitignore` ignores the folder. Installed on this host from the pinned wheels (copied from the scratchpad extraction); README Setup: `python3 -m zipfile -e <wheel> tools/style-gate/.python-packages`.
- Proof with system `python3`, no PYTHONPATH: post-tool-use on a Rust file with a comment reports `[no-comments]`, exit 2; clean file exit 0; folder moved away gives exit 3. `check --all`: 396 checked, 293 excluded.
- Tests: 15 (new `LocalPackagesDirectoryTest`, 4 tests in a temporary folder), OK in all three setups.
- Review notes fixed: README exit-code wording, subagent-stop warning "stopped early", spike snippet names and `cp -r`, test moved into `MissingParserTest`.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

- `style_gate.py:131-136` correct (folder only if present, once, fail closed otherwise). Loading from a git-ignored folder is acceptable (same trust as a `.venv`; CI never uses it), but `insert(0, ...)` lets the folder shadow standard library modules: use `sys.path.append`.
- Non-blocking: `tests/test_style_gate.py:29` `ParserPresentTest` depends on test order (`parser_is_installed()` never adds the folder; alone it skips); patch `sys.path` in `StyleGateCase.setUp` and call the prepend function in `parser_is_installed()`. `:148` proves the guard, not the absent folder. README subagent-stop row still says "nothing was checked". Wheel downloads have no hash check (`requirements.txt` has no `--hash`). `.gitignore` change is outside the brief's path scope; accepted by the orchestrator.
- Checks: 15 tests OK without PYTHONPATH and no skips; `check --all` 396 checked; a real comment found through `.python-packages`.

## Engineer report, fix round 2 (summary, 2026-12-21)

- `append_local_packages_directory_to_search_path` uses `sys.path.append` (cannot shadow the standard library); README and test (`sys.path[-1]`) updated.
- `StyleGateCase.setUp` patches `sys.path` with `addCleanup`; `parser_is_installed()` calls the append function; `-k ParserPresentTest` alone: 2 tests, no skips.
- Absent-folder test asserts the patched folder constant does not exist. README subagent-stop row "stopped early".
- Hash pins skipped: `--require-hashes` needs every platform's file hash (41 files for tree-sitter 0.27.0), and the file serves developer machines on three systems; exact version pins stay.
- 15 tests OK with the folder, 15 OK (2 skipped) without; `check --all` 396 checked.

## wdt-code-reviewer, round 3 (confirmation)

Verdict: REQUEST_CHANGES

- Blocking: `tests/test_style_gate.py` `LocalPackagesDirectoryTest.test_the_parser_is_imported_from_the_folder` fails whenever `tree_sitter` is installed (the CI case): with the folder appended last, the real module wins (`AttributeError: ... no attribute 'MARKER'`). Reproduced with the parser on PYTHONPATH: 15 run, 1 error. Fix: drop `sys.path` entries holding a `tree_sitter` package inside the test before `import_tree_sitter()`; rerun in all three setups.
- Non-blocking: write the reason for skipping hash pins in the README.
- Confirmed: `sys.path.append`, `setUp` isolation, `parser_is_installed()`, absent-folder test, README row.

## Engineer report, fix round 3 (summary, 2026-12-21)

- `test_the_parser_is_imported_from_the_folder` keeps only `sys.path` entries without a `tree_sitter` package and pops `tree_sitter` from `sys.modules` under `mock.patch.dict`. README Setup line on why there are no hash pins.
- 15 tests OK in four setups: folder present; folder absent (2 skipped); parser on PYTHONPATH without folder (the CI case, no skips); both. `check --all` 396 checked.

## wdt-code-reviewer, round 4 (confirmation)

Verdict: APPROVE

- The folder test drops `sys.path` entries holding `tree_sitter` only in the copy installed by `setUp`; passes with the parser on PYTHONPATH (CI case) and without; README:21 explains no hash pins.

## Outcome

Approved by wdt-code-reviewer round 4 (rounds 1 and 2 approved; rounds 3 and 4 covered post-approval hardening). Scope extended by the orchestrator to the root `.gitignore` for the git-ignored parser folder.
