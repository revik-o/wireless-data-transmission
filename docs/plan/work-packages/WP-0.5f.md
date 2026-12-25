# WP-0.5f: Gradle caches in CI hold what each workflow needs

- Owner agent: wdt-devops-engineer
- Lane: E exclusive (starts only when lanes A and B are idle)
- Path scope: `.github/actions/jdk-gradle-setup/`, `.github/workflows/android.yml`, `.github/workflows/android-emulator.yml`, `.github/workflows/supply-chain.yml`
- Tags: none
- Depends on: WP-1.3l committed (lane rule only). Fixes the red Android run 51707063354.
- Size estimate: S, under 80 lines

## Goal

The Android workflow does not download the same dependencies from Maven Central on every run, so a refused download (HTTP 429) no longer turns it red at random.

## What is known

- Run 51707063354 failed twice, on the first attempt and on one restart, on the same file: `org.robolectric:nativeruntime-dist-compat:1.0.20` from `repo.maven.apache.org`, status 429. No test failed.
- Three workflows use `jdk-gradle-setup` with the `basic` cache provider of `setup-gradle`. `gh cache list` shows one Gradle entry (786 MiB, created 2026-12-24T05:04:24Z). The Android run of that push ended at 05:08:32Z.
- Suspected, NOT proven: the entry was saved by another workflow that finished first and does not resolve Robolectric; an exact key hit is never saved again, so Android downloads the missing files every time. Prove or refute this first, from the logs and the action's documentation or source.

## Scope

1. Find the cause and state the evidence.
2. The smallest fix that makes each workflow's entry hold its own dependencies, for example a key part for each workflow. Stay with the `basic` provider; do not change to a provider with other license terms.
3. Keep: only `v2.0.0-AI-agents` writes the cache; pinned action SHAs; no secrets.
4. State the total cache size after the fix against the 10 GiB limit of the repository. The present caches use 8.9 GiB, so say what would be evicted, and prefer a fix that does not evict the emulator images or the Rust caches.
5. Robolectric's `android-all` jars: say whether they are downloaded at test time outside the Gradle cache, and include them only if that is a few lines.

Out of scope: retries that hide other failures, mirrors, `continue-on-error`, dependency updates.

## Acceptance

`actionlint` when available, YAML parse, the existing tests in `.github/scripts/tests`, style gate. The orchestrator pushes; the proof is the next two Android runs: the first saves an entry, the second restores it and downloads no Robolectric file. Report under 15 lines. No git writes.
