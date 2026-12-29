# WP-0.5i: A changed Gradle file starts CI from the previous Gradle cache, not from nothing

- Owner agent: wdt-devops-engineer
- Lane: E (exclusive; nothing runs in A or B)
- Path scope: `.github/`
- Tags: none
- Depends on: WP-0.5g, WP-0.5h
- Size: at most 150 changed lines

## Goal

A push that changes a Gradle file, the version catalog or `build-logic` restores the last good Gradle entry of its workflow and downloads only what is new.

## What is known

- Run 52456175661 (f7680861, "Android") is red: Maven Central answered 429 for `org.robolectric:nativeruntime-dist-compat:1.0.20` in `:platform:testDebugUnitTest`. No code or test failed. The same 429 made run 52320763521 red before WP-0.5g.
- That run restored the wrapper entry and the Robolectric entry, but no Gradle entry: WP-1.4b3 changed Gradle files, so the key of `actions/setup-java` was new, and `setup-java` has no `restore-keys` for Gradle. The previous Android entry (1,433 MiB, key `setup-java-Linux-x64-gradle-5d534290...`) lay unused in the cache. The failed run saved nothing, as WP-0.5g intended.
- Gradle files change in many Android work packages, so this repeats until it is solved.
- All caches together are at about 10 GiB, the limit; the evicted ones are those used least recently.

## Scope

1. A fallback for the Gradle entry, for each workflow its own: the exact key first, then the newest entry of the same workflow. The simplest way that is explicit is probably `actions/cache/restore` with `restore-keys` in `jdk-gradle-setup` and `actions/cache/save` as the last step of each workflow under success, as the Robolectric entry does; compare it with the alternatives (a second restore step beside `setup-java`, the caching of `setup-gradle`) and choose with a reason.
2. Growth: an entry built on the previous one keeps old versions. Say how it stays bounded (Gradle's own cleanup of unused files, a new number in the key at a phase exit, or something simpler), with numbers.
3. The rules of WP-0.5g stay: a failed or cancelled job saves nothing, only `v2.0.0-AI-agents` saves, one entry per workflow and state, two generations of Gradle beside the others as far as the 10 GiB allow. Give the sum.
4. The first run after the push must not be cold if an old entry can still be used; if that is impossible or costs a special case that stays in the file, say so.
5. Dependencies must still come only from the declared repositories with the present verification. No mirror, no retry that hides a 429, no new third-party action.

## Acceptance

- `actionlint`, the tests under `.github/scripts/tests`, style gate on `.github`.
- The key and the fallback shown with the real keys of `gh cache list`; the case "Gradle file changed", "nothing changed", "first run", "pull request to main".
- What only a push can prove, with the exact log lines, for the first run and for a later run with a changed Gradle file.
- No git writes, no `gh cache delete`, no run started or repeated. Report under 30 lines, CHANGED PATHS.
