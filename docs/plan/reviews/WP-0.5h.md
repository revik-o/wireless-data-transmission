# WP-0.5h reviews

## Engineer report summary (wdt-devops-engineer, 2026-12-29)

- One `wait_for_emulator_exit` (process and any `qemu-system*`), written to `RUNNER_TEMP` by the boot step; 900 s after recording, 120 s in "Stop the emulator". At the limit: end of the log, warning, green step, no save. `push` paths gained `core/crypto` and `core/protocol`.
- Lock files are not excluded: a clean exit leaves an empty `multiinstance.lock`, and the next warm boot loaded the snapshot.
- A failed save shows as a warning "Virtual device of API N not saved" and a line in the job summary (`lookup-only` restore after the save).
- Tried locally with a real API 19 emulator: stop 2 s, archive complete, warm boot loaded the snapshot; frozen emulator: 121 s, exit 0, no save; two stand-ins waited for.
- Run 52456175699 (before this change): API 19 saved, API 37 failed again (`file changed as we read it`).
- To see after the push, run 1, each leg: `Cache not found for input keys`, `Cache saved with key`, `Cache found and can be restored from key`, no `tar:` line. Run 2: `Cache restored from key`, `Successfully loaded snapshot 'default_boot'` in the emulator log.
- Checks of the engineer: actionlint 1.7.12 clean, 41 script tests, style gate. Changed path: `.github/workflows/android-emulator.yml` (47 added, 12 removed).

## Code review (wdt-code-reviewer, sonnet, 2026-12-29): APPROVE

No blocking findings. Stop script tried with `bash -e` and stand-ins (no pid file, process gone, ignores TERM, lingering `qemu-system`, dead after a failed boot): exit 0 each time, saved only when stopped. A red job stays red, no save after a time-out, a failed test or a cancel.
Accepted as they are: the list of lock files (evidence for the first push), the summary line beside the warning, the title "not saved" on a run that had nothing to save. API 37 is proven only by the push.

Push cea910d, run 52457553903: green on both legs, no `tar:` line, `Cache hit for: virtual-device-19-e78a...` and `virtual-device-37-e78a...` in the lookup after the save. Both devices are saved, API 37 for the first time. A warm start is still to be seen in the next run with the same workflow file.
