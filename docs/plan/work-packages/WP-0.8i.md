# WP-0.8i: lock update for the zbus and zvariant advisories

- Owner agent: wdt-devops-engineer
- Lane: E (lanes A and B are idle)
- Path scope: `desktop/Cargo.lock`; `desktop/deny.toml` only if an entry there becomes unneeded
- Tags: none
- Size: lock file only

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit.

## Problem

Supply chain run 52931585703 (accc963) is red: RUSTSEC-2026-0740 (`zbus` 5.19.1) and RUSTSEC-2026-0741 (`zvariant` 5.15.1). Both come from `tauri-plugin-single-instance` 2.5.5 on Linux. Fixed versions are published: `zbus` 5.19.2 and `zvariant` 5.15.2 (both 2026-12-29), inside the version ranges of the plugin.

## Scope

1. Update these two crates, and only what they need to move with them (`zbus_macros`, `zvariant_derive`, `zvariant_utils`, `zbus_names`), with `cargo update --precise` or the narrowest equivalent. No other crate changes.
2. No ignore entry for an advisory.
3. Look whether other lock files in the repository (`spikes/*/desktop`, `desktop/fuzz`) hold affected versions, and report them; change nothing there. Say which of them a CI job builds.

## Acceptance

- `cd desktop && cargo deny --locked check`: all four sections ok.
- `cargo test --workspace --locked`, `cargo clippy --workspace --all-targets --locked -- -D warnings`, `cargo fmt --all --check`: green, with numbers.
- The complete list of crates whose version changed in the lock, before and after.
- Report under 15 lines, with CHANGED PATHS and proposed rows for `docs/research/VERSION_BASELINE.md` if it lists one of these crates.
