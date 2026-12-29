# WP-0.5h reviews

## Engineer report summary (wdt-devops-engineer, 2026-12-29)

- One `wait_for_emulator_exit` (process and any `qemu-system*`), written to `RUNNER_TEMP` by the boot step; 900 s after recording, 120 s in "Stop the emulator". At the limit: end of the log, warning, green step, no save. `push` paths gained `core/crypto` and `core/protocol`.
- Lock files are not excluded: a clean exit leaves an empty `multiinstance.lock`, and the next warm boot loaded the snapshot.
- A failed save shows as a warning "Virtual device of API N not saved" and a line in the job summary (`lookup-only` restore after the save).
- Tried locally with a real API 19 emulator: stop 2 s, archive complete, warm boot loaded the snapshot; frozen emulator: 121 s, exit 0, no save; two stand-ins waited for.
- Run 52456175699 (before this change): API 19 saved, API 37 failed again (`file changed as we read it`).
- To see after the push, run 1, each leg: `Cache not found for input keys`, `Cache saved with key`, `Cache found and can be restored from key`, no `tar:` line. Run 2: `Cache restored from key`, `Successfully loaded snapshot 'default_boot'` in the emulator log.
