# Reviews: WP-0.5d, CI extended checks, Android: emulators on API 19 and 37, interop and reliability placeholders

## wdt-code-reviewer (sonnet), 2026-12-21

VERDICT: APPROVE. Blocking: none.
Non-blocking:
- `android-emulator.yml:11-17`: the PR path filter would make a required emulator check wait forever on PRs without android paths (consistent with android.yml; revisit when required checks are set before P1).
- `android-emulator.yml:105-110`: two AVD caches of about 2.6 GB each against the 10 GB repo quota, and PR-scoped copies. (fixed in round 2: restore and save split, save only on main and the agent branch after a cache miss and a green job)
- `android-emulator.yml:156`: the wait after `emu kill` had no deadline. (fixed in round 2: 900 s)
- About 35 lines of SDK setup copied from android.yml; a composite action under `.github/actions/` would remove it. (FU-59)
- The cold-run snapshot survival is unproven until the second (warm) run; check its emulator log for "Successfully loaded snapshot". (watch item)
- VERSION_BASELINE rows for the emulator package and the two system images. (added)
Verified: boot wait loop, snapshot logic, `ANDROID_SERIAL`, matrix variables, the Q-42 opt-out copied verbatim, SDK pins, KVM fail-fast, AVD edits checked, uploads with `if: always()` and 7 days, pins, permissions, no secrets, placeholders as briefed, FU-47 checklist wording. Checks: actionlint 0 findings, YAML loads, scope 4 files. Round 2 confirmed by the orchestrator with grep.
