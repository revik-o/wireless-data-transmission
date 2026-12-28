# WP-0.5f reviews

## Engineer report summary (wdt-devops-engineer, 2026-12-28)

- Cause confirmed: the basic cache key is `setup-java-Linux-x64-gradle-<build file hash>`, with no workflow or job part. In run 51513712790 the API 37 emulator job saved the entry (787 MiB; the earlier full entry was 1122 MiB), the Android run 51513712792 failed with "Unable to reserve cache", and both attempts of 51707063354 hit that entry exactly, skipped the save and got the 429.
- Fix: `jdk-gradle-setup` writes the workflow name to `gradle-cache-scope/versions.properties`, a documented key input, so each workflow has its own key. Robolectric's `android-all` jars download at test time into `~/.m2`, outside the Gradle cache; `android.yml` caches them in two steps, only the integration branch saves.
- Size: 9076 MiB of 10240 now. The new entries add about 3.2 GiB (supply chain part estimated); LRU should evict the superseded `*-16cf0023` Rust entries (2277 MiB), leaving at most about 9975 MiB. Each later Gradle file change writes up to about 3 GiB.
- Risks: a failed first run still saves a partial entry, cleared only by deleting it or by a build file change. The two emulator legs share one entry.
- Checks: actionlint 1.7.12, YAML parse, 41 script tests, style gate (0 files checked) clean.
- Proof 1: Android green, no Gradle entry found, a new key saved, `robolectric-...` saved. Proof 2, no Gradle file change: exact hit on the key of run 1, save skipped, Robolectric cache hit, green.

## Code review round 1 (wdt-code-reviewer, sonnet, 2026-12-28): APPROVE

No blocking finding. The scoping works at the pinned SHA, the workflow name is written safely, no poisoning path from pull requests, only the integration branch saves. Cause checked again in the job logs. actionlint not rerun (not installed for the reviewer).

Non-blocking, tracked as FU-120:

- `action.yml:27`: both emulator legs share one key, so the leg that saves second downloads its own dependencies every run; a 429 is still possible there. Fix: add `strategy.job-index`, at about 1 GiB more cache.
- `android.yml:60`: the Robolectric key follows the catalog, not the SDK level in the test sources (`sdk=[34]` today). A new level with an unchanged catalog downloads its jar every run.
- `action.yml:30-34`, older behaviour: a failed first run saves a partial Gradle entry that an exact hit never replaces.
- Size: about 9968 MiB of 10240 after eviction, about 270 MiB spare; the next entry in line is `virtual-device-37` (1108 MiB). Current Rust entries are in use.
- Proof 2 must be judged by the two "restored" log lines, because unchanged tests can come from the build cache.
