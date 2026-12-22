# Reviews: WP-0.8c, Desktop cleanup: IPC names from one contract, one platform enum, test temp dirs, dead resize-border code

## wdt-code-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. Blocking: none.

Verified:
- The Rust and frontend checks pass, including 5 new contract coverage tests.
- After `cargo build`, the capability check against `tools/package-check/release-policy.json` passes. The `WITH_HANDLER` change in `build.rs` keeps the same 14 permissions, so `release-policy.json` needs no change.
- The frontend imports IPC names only from the generated `ipc-contract.ts`.
- `wdt-shell-integration` depending on `wdt-ipc-contract` is acceptable layering under D-43 (one enum, no mirror).

Non-blocking, fixed and confirmed by the orchestrator (grep):
- every declared name constant must be reachable from `all()`;
- the source scan is recursive and counts `emit_to` and `emit_filter`;
- `tempfile` order in `Cargo.toml`;
- trailing blank line.

Noted:
- The `COMMANDS_WITHOUT_FRONTEND_CALLER` mark is documentation; WP-3.1 uses `get_application_information` for the version badge and drops the mark.
- `ApplicationPlatform::current()` returns Linux on any non-Windows target.
- `cargo deny` was not installed locally; CI Supply chain confirms it.

## Security review

Not run separately. The IPC permission set is unchanged: the security-reviewed allowlist gate of WP-0.5e passes with the same 14 permissions, and no permission was added, removed or widened.
