# WP-0.5j: the API 37 emulator leg gets its own Gradle cache entry

- Owner agent: wdt-devops-engineer
- Lane: E (starts only when lanes A and B are idle and WP-1.4c2a is committed)
- Path scope: `.github/actions/jdk-gradle-setup/`, `.github/workflows/android-emulator.yml`
- Tags: none
- Depends on: WP-1.4c2a (lane order only)
- Size: at most 60 changed lines

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit.

## Problem

Run 52756822910 (e57356a) was red on the API 37 leg: Maven Central answered 429 while Gradle resolved `:app:modernDebugRuntimeClasspath` (`org.jspecify:jspecify:1.0.0`, `kotlinx-serialization-core:1.7.3`). The Gradle entry was an exact hit. Both legs of the matrix use the same key; whichever leg saves first keeps it, and an entry is never replaced under the same key. So the other leg downloads its extra dependencies in every run, and every run can meet a 429. Follow-up FU-135 expected this.

## Scope

1. `jdk-gradle-setup` gets an optional input that extends the name of the series, empty by default. The keys of the workflows Android and Supply chain stay byte for byte as they are.
2. `android-emulator.yml` passes the flavor or API level of the leg, so each leg has a series of its own.
3. The first run of each new series must start warm: it falls back to the present shared entry (`gradle-Android emulator-1-`). Check that the new series name and the old one cannot match each other wrongly as a prefix: a leg must never restore the other leg's new entry in place of its own.
4. Remove the old-key `case` with `former-key`, and the wrapper `restore-keys`. Both are dead since the first green runs of WP-0.5i. First prove it with `gh cache list`: every current series has its own entry.
5. Values that reach a shell step go through `env`, never through `${{ }}` inside `run`.

## Acceptance

- The computed keys for all three workflows and both legs, before and after, as a table in the report, produced by running the shell of the step locally with the real hash inputs.
- `actionlint`, if it is already installed on the host; otherwise say so and install nothing.
- An estimate of the cache total after the change against 10 GiB, and which entries are evicted first.
- After the push the orchestrator checks: the first run falls back to the shared entry and saves two new ones; the next run has an exact hit in each leg and downloads nothing from Maven Central.
- Report under 25 lines, with CHANGED PATHS.
