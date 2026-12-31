# WP-0.5j reviews

## Engineer report, 2026-12-31 (summary)

`jdk-gradle-setup` has the input `cache-series-extension`; the emulator workflow passes `matrix.flavor`. The old-key `case`, `former-key` and the wrapper `restore-keys` are removed. 14 lines added, 11 deleted.

| Leg | Key before | Key after | Restore after |
|---|---|---|---|
| Android | `gradle-Android-1-H` | unchanged | `gradle-Android-1-` |
| Supply chain | `gradle-Supply chain-1-H` | unchanged | `gradle-Supply chain-1-` |
| Emulator, legacy | `gradle-Android emulator-1-H` | `gradle-Android emulator-legacy-1-H` | own series, then `gradle-Android emulator-1-` |
| Emulator, modern | `gradle-Android emulator-1-H` | `gradle-Android emulator-modern-1-H` | own series, then `gradle-Android emulator-1-` |

- Prefixes simulated: neither leg can match the entry of the other. The first modern run still downloads its extra dependencies once and can meet a 429.
- Later the fallback matches nothing once the shared entry is gone: a cold start, never a wrong entry. Remove it in a later lane E package.
- Cache total: 9.91 GB now, limit 10.74 GB. The workflow file is part of the virtual-device key, so this push also saves new devices (1.17 GB): estimate 12.3 to 12.6 GB. Eviction by last use takes live Playwright and Rust entries before the dead ones. Suggested: delete the entries 12898858831, 12906135399 and 12907084578 (dead, 3.14 GB). Nothing was deleted.
- `actionlint` is not on the host. 41 script tests pass, both files parse as YAML; the style gate does not cover YAML.

## Code review (sonnet), round 1, 2026-12-31: APPROVED

No blocking finding. Keys of Android and Supply chain identical before and after; the legs have disjoint series; `actions/cache` drops empty `restore-keys` lines; the removed fallbacks are dead. Confirmed: editing the workflow file changes the virtual-device keys, so both legs create their devices once more (about 1.17 GB) and 12906453495 and 12906488703 are dead after a green run. Keep 12929824523, the source of the fallback.

Non-blocking, in FU-135: remove the fallback `unextended-series` with the second sentence of the input description; `${{ matrix.apiLevel }}` inside `run` at `android-emulator.yml:194, 218, 219` (older than this change) goes to `env`.
