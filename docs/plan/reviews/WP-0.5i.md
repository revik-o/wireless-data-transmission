# WP-0.5i reviews

## Engineer report summary (wdt-devops-engineer, 2026-12-29)

- `actions/cache` (already pinned) in `jdk-gradle-setup` with `restore-keys`, on the integration branch only; `setup-java` caches no more. Its post step saves only after a successful job. Rejected: restore and save per workflow (6 steps in 3 files), a restore beside `setup-java` (keys without a workflow name), the cache of `setup-gradle` (saves whatever the result).
- Key `gradle-<workflow>-1-<hash of Gradle files and catalogs>`, fallback `gradle-<workflow>-1-`, then the old `setup-java` key of the workflow, so the first run is warm. Found: the key of `setup-java` ignored `android/gradle/*.versions.toml`.
- MiB: Gradle 2,992, wrapper 128; one generation of everything about 6,500, a second Gradle generation about 9,500 of 10,240. 10,634 stored now, so GitHub evicts old entries.
- Growth: raise the number in the key at each phase exit or above 2,000 MiB per entry.
- To see after the push (Android): `Cache restored from key: setup-java-Linux-x64-gradle-5d534290...`, at the end `Cache saved with key: gradle-Android-1-3668c82b...`.
- Checks: actionlint 1.7.12 (steps of the composite action linted in a temporary workflow), 41 script tests, style gate. Changed path: `.github/actions/jdk-gradle-setup/action.yml`, 53 changed lines.
- Open: the two emulator legs share one entry.

## Code review (wdt-code-reviewer, sonnet, 2026-12-29): APPROVE

No blocking findings. Proven from the sources of `actions/cache`, `setup-java` and the runner: the post step saves only when the whole job succeeded; the cache versions of both paths equal those of the stored entries, so the old entries restore; the key covers every file that decides dependencies; no prefix matches another workflow; runs for `main` are as cold as before.
Follow-ups (FU-135): remove the transitional old keys, raise the number at a phase exit, the API 37 leg. The literal `/home/runner/.gradle/...` paths are on purpose: `~` would change the cache version and orphan the entries.

Push 83fe21a: Android 52460336039, Android emulator 52460335994 and Supply chain 52460336106 green, no 429. Each restored the old entry of its workflow and saved `gradle-<workflow>-1-3668c82b...`. Still to see: a restore from `gradle-<workflow>-1-<old>` after the next changed Gradle file.
