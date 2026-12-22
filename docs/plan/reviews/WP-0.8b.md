# Reviews: WP-0.8b, composite CI actions and the license and permission consistency test

## wdt-code-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. No blocking findings.

Workflow equivalence verified:
- Action shas, versions, `with` values, cache keys, and the save-if and cache-read-only expressions are unchanged.
- String inputs are handled correctly.
- The Windows `runner.os` path expression is valid.
- The SDK step running after setup-gradle has no effect, because setup-gradle does not read ANDROID_HOME.
- No secret or env value was lost.
- Path filters cover the new actions.

Checks run:
- actionlint is clean.
- `.github/scripts` passes 21 tests; `tools/package-check` passes.
- The style gate is clean.

Non-blocking findings (FU-69):
- Unused inputs in rust-toolchain-setup.
- VERSION_BASELINE still named `TAURI_CLI_VERSION`. The orchestrator fixed this in this commit.
- No mutation test yet for a stale exception entry. The behavior was checked by hand and the test fails as it should.

## wdt-security-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. No blocking findings.

Verified:
- No allowlist file changed: deny.toml, license-policy.json, the Gradle license files, release-policy.json, the capability file, build.rs and ipc_command_names.rs.
- The exception table is an explanation layer, compared symmetrically with the real Gradle lists. Stale entries, missing entries and table-only entries all fail the test.
- Every action is pinned by a full sha, and no third-party action is new.
- There is no `pull_request_target`, no secrets and no `github.event` in the composites.
- `run:` scripts use only `env:` values or literals.
- Workflow permissions are unchanged.

Non-blocking findings (FU-69):
- Reject `gradle-shipped` exceptions (none today), or require a reviewer note for them.
- The JMH `.*` exception is the broadest entry in any list and should stay flagged in reviews.
- Put `.github/actions/**` and `.github/workflows/**` under the owner's CODEOWNERS review. This is an owner choice, recorded as Q-62.
