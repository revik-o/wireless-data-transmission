# WP-0.5g: CI caches stay under 10 GiB, and a failed run saves no partial Gradle entry

- Owner agent: wdt-devops-engineer
- Lane: E (exclusive; nothing runs in A or B)
- Path scope: `.github/`
- Tags: none
- Depends on: WP-0.S7, the shared push of 2026-12-29
- Size: at most 300 changed lines; stop with a report before passing it

## Goal

A change of `Cargo.lock` or of a Gradle file no longer pushes the Gradle and Robolectric caches out, and a job that failed cannot leave a cache that later runs restore as complete.

## What is known

- FU-120 in STATUS.md; `docs/plan/reviews/WP-0.5f.md`. Run 52320763521 failed with 429 from Maven Central, because the caches were gone. The failed run then saved a partial Gradle entry of 129 MiB under the final key; later runs restore it as an exact hit.
- Measured with `gh cache list` on 2026-12-29 before the push of that day, in MiB. One generation of the Rust caches: 1,850 (Windows), 1,161 to 1,234 (Linux), 585 to 625 (Linux packages), 531 (Windows installers), 110 (Cargo). Two generations lay side by side, one for each `Cargo.lock`. Beside them: Gradle 1,122 and the partial 129, Playwright 307, Robolectric 133, npm 186, small ones about 30. GitHub evicts above 10 GiB in total, the entry that was used least recently first.
- `Cargo.lock` changes with almost every Rust work package, so a new generation comes several times a week.

## Scope

1. The space: choose the smallest change with which two generations of everything stay under 9 GiB, or with which one generation is enough. Look at least at: caching the dependencies only and not the target directories of the largest jobs, one shared entry for jobs that build the same thing, saving only from one job, a smaller target (no incremental data, debug information limited for dependencies). Show the numbers before and after, measured where possible, and the cost in job time.
2. The Gradle entry: a failed or cancelled job saves none. `cache-provider: basic` of `gradle/actions` saves in its post step, whatever the result; find out whether it has a switch, and otherwise restore and save with `actions/cache/restore` and `actions/cache/save` under `if: success()`, as the Robolectric step does.
3. The partial entry of 129 MiB must not be restored any more: a new key is enough. Do not delete caches; name for the orchestrator which ones are useless.
4. The two emulator legs share one Gradle entry, and the Robolectric key does not follow the SDK level of the tests: fix it if it costs little, otherwise say why not.
5. Leftover: the cache of the spike `windows-shell-spike` and its workflow, if it still exists: say whether anything needs it.

6. `desktop-windows.yml` and `desktop-linux.yml`: `cargo test` runs with `--no-fail-fast`, so that one failing crate does not hide the results of the others (run 52401782044). The job still fails.

No retry that hides a 429, no pinned action without a full commit SHA, no new third-party action without a reason, and no secret in a key.

## Acceptance

- `actionlint` and the tests under `.github/scripts/tests` pass; style gate on `.github`.
- A table: each cache, its key, who saves it, its size, before and after, with the sum for one and for two generations.
- What only a push can prove, with the exact lines of the logs or the `gh` commands to look at after the first and after the second run.
- No git writes, no `gh cache delete`, no run started or repeated. Report under 30 lines, NEW DEPENDENCIES, CHANGED PATHS.
