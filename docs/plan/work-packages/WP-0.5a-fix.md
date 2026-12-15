# WP-0.5a-fix: Windows CI, IPC tests use the Windows application origin

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `desktop/src-tauri/src/`
- Tags: ci
- Depends on: WP-0.5a (committed 7c66e5b)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Goal

Make the first Windows CI run green. Run 49600767877 ("Desktop Windows", commit 7c66e5b) failed in `cargo test --workspace`. Six tests in `desktop/src-tauri/src/application_state.rs` failed, each with `called Result::unwrap() on an Err value: String("<command> not allowed. Plugin not found")` (lines 101, 119, 139, 165, 181, 198). Linux passes.

Cause, to be confirmed by you: the test helper `invoke` (about line 88) sends the mock request with `url: "tauri://localhost"`. On Windows the application origin is `http://tauri.localhost` (`navigation_policy.rs:44-46` already picks it by platform), so the capability check does not treat the request as coming from the local application and refuses it.

## Scope

1. Give the test helper the platform's application origin. Reuse the existing platform choice in `navigation_policy.rs` or `application_origin.rs` if one is exposed; do not create a second copy of the two strings (DRY). If the choice is private, expose it inside the crate (`pub(crate)`) and use it in both places.
2. Search `desktop/src-tauri/src/` for any other test that hard-codes `tauri://localhost` as the request origin of an accepted call, and fix it the same way. Tests that deliberately use foreign or malformed origins stay as they are.
3. If the run also shows a failure that this does not explain, say so and do not guess: fetch it with `gh run view 49600767877 --log-failed`. You may read GitHub run logs with `gh run view`, but do not push, rerun or trigger workflows.

## Acceptance criteria

1. `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check` passes on Linux.
2. `cargo clippy -p wdt-desktop --all-targets --target x86_64-pc-windows-msvc -- -D warnings` passes, using the stub `llvm-rc` method from WP-0.5a (see its review file, `docs/plan/reviews/WP-0.5a.md`, and LESSONS_LEARNED.md).
3. The style gate is clean on `desktop/src-tauri/src/`.
4. The orchestrator pushes and the next Windows run passes the Tests step.

## Notes from the orchestrator

- Token budget rules: report in under 30 lines: CHANGED PATHS, COMMANDS RUN with results, the cause you confirmed.

## Outcome (filled by the orchestrator after the commit)
