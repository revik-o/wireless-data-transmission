# Reviews: WP-0.8f, Android release builds with R8, unsigned release APKs in CI, legacy single-dex check

## wdt-code-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. No blocking findings.

R8 needs no keep file:
- The AAPT rules and `seeds.txt` keep WdtApplication, LauncherActivity, the startup initializers and the inflated views.
- `mapping.txt` shows the Metro graph, `$Impl` and the factories survive.
- There is no reflection, ServiceLoader or serialization.

Dex parsing is correct: only root `classes*.dex`, the magic is checked, and method_ids_size is read at offset 88. The script's numbers match the real outputs:

| APK | Dex files | Method references |
|---|---|---|
| Legacy release | 1 | 8,078 |
| Modern release | 1 | 9,928 |
| Legacy debug | 2 | 44,902 |
| Modern debug | 11 | 124,587 |

The workflow paths and artifact names are correct.

Non-blocking findings:
- Clean `FAILED:` errors instead of tracebacks, plus CLI tests. Fixed in round 1 and confirmed by the orchestrator: 32 tests OK.
- The one-letter name `d`. Fixed in round 1.
- Watch item: `LauncherActivity$MetroMembersInjector` is removed because nothing calls `inject` yet.
- The first WP that adds reflection or serialization must check `usage.txt`.

## wdt-security-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. No blocking findings.

Verified:
- No signing material is present.
- The release manifests have no `debuggable`, cleartext or `testOnly` settings.
- `allowBackup="false"`, and the data extraction rules exclude all app data.
- Exported components are minimal.
- Permissions stay at `contents: read`, and actions are pinned by full sha.
- Only the unsigned APKs are uploaded; `mapping.txt` is not uploaded.
- The script reads at most 92 bytes per dex entry.

Non-blocking findings (FU-71):
- The script detects only v1 signatures. Check for the v2 or v3 "APK Sig Block 42" magic too.
- `mapping.txt` belongs with signed releases in a private place, not a public artifact. This goes in the signing WP brief.
- `vcsInfo.include=false` is optional.
- When crypto, Noise, Keystore or serialization code arrives, add a release-build R8 check: an instrumented smoke test or a keep-rule test. Also verify the debug-only key logging rule against the release build.
