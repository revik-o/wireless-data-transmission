# WP-0.5h: The emulator workflow saves its virtual devices and runs for crypto and protocol changes

- Owner agent: wdt-devops-engineer
- Lane: E (exclusive; nothing runs in A or B)
- Path scope: `.github/`
- Tags: none
- Depends on: WP-0.5g, WP-1.4b3
- Size: at most 80 changed lines

## Goal

`.github/workflows/android-emulator.yml` saves the virtual device with its boot snapshot when the tests passed, so later runs start warm; and a push that changes Kotlin crypto or protocol code runs the tests on both emulators.

## What is known

- Run 52401782603: both jobs green, but the save step failed on both legs (`snapshot.lock.lock: File removed`). The step "Stop the emulator" sends `kill` and does not wait, so the archive is made while the emulator still removes its files. Run 52424011311 missed the save again.
- The boot step already has a loop that waits for the exit after the snapshot is recorded.
- Since WP-1.4b3 the crypto tests run on both emulators. The `push` paths lack `android/core/crypto/**` and `android/core/protocol/**`.

## Scope

1. "Stop the emulator" waits until the process has exited, with a time limit. At the limit: print the end of the emulator log and make sure no half-written device is saved, and do not turn a job with green tests red. Leftover child processes (`qemu-system-*`) that still hold files count as running. Use one definition of the wait, not a second copy, if that stays simple.
2. Lock files that the emulator leaves behind must not be in the saved entry, or must do no harm in the next run: say which, with evidence.
3. A failed save must be visible: at present `actions/cache/save` only warns. Say what a reader sees; no new red job for a cache.
4. Add the two paths to `push`.
5. The key hashes the workflow file, so this change makes a new key: confirm, and say what the first and the second run must show in the log.

No new action, no retry, no change of the tests.

## Acceptance

- `actionlint`, the tests under `.github/scripts/tests`, style gate on `.github`.
- The stop step tried locally with a real emulator (API 19 AVD `WDT_API_19`, a copy of the device folder in the scratchpad, never the owner's own device), or with a stand-in process that needs several seconds to exit and one that never does; the outcome of each.
- What only a push can prove, with the exact log lines.
- No git writes, no `gh cache delete`, no run started or repeated. Report under 25 lines, CHANGED PATHS.
