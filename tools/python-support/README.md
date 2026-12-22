# Python support

Modules shared by the Python tools: `.github/scripts`, `tools/performance-lab` and `tools/transfer-lab`. Python 3 standard library only, so every tool still runs with its documented command and no install step. The style gate applies: no comments, full names, one responsibility per module (no `utils` or `common` modules).

## Layout

```
tools/python-support/
  condition_waiting.py   wait_until: polls a condition until it holds or a timeout passes
  process_stopping.py    stop_process: asks a process to exit, kills it after a timeout, ends the whole tree on Windows
  host_platform.py       the platform names the tools know (linux, windows) and the one the interpreter runs on
  tests/                 unit tests
```

## How a tool uses it

The tool inserts this directory at the front of `sys.path` before it imports a module from here. Entry scripts do it at the top (`transfer_lab.py`, `performance_lab.py`, `.github/scripts/verify_startup_trace.py`). The unit tests of `tools/performance-lab` do it in `tests/__init__.py`.

Reading a startup trace file is not here: it belongs to `StartupTrace.read` in `tools/performance-lab/startup_trace.py`, which the workflow script already imports.

## Tests

```
cd tools/python-support && python3 -B -m unittest discover -s tests -t .
```
