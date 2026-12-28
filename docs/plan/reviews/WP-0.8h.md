# WP-0.8h reviews

## Engineer report summary (wdt-devops-engineer, 2026-12-28)

- `desktop/Cargo.lock`: `zbus` and `zbus_macros` 5.19.0 to 5.19.1, `field-offset` 0.3.6 to 0.3.8, which drops its `rustc_version` edge. Nothing else. `cargo update` also re-picked unrelated edges (`windows-sys`, `getrandom` of `tempfile`); the engineer put cargo's three new package blocks into the old lock by script, and `cargo metadata`, locked and unlocked, accepts it unchanged.
- `field-offset`: same owner and publisher for both versions; the build script is gone; `lib.rs` and `Cargo.toml.orig` match upstream commit b9e952d. Yank reason: use-after-free in safe code through `apply_mut` (Diggsey/rust-field-offset issue 31), versions 0.3.2 to 0.3.7. Corrects `docs/research/FU-116-zbus-advisory.md`, which says the reason is not stated. Only `gtk` 0.19.0 uses the crate.
- 720 workspace tests, clippy, fmt, consistency test and the fuzz build pass. `cargo deny` reports RUSTSEC-2026-0724 as its only error, as expected until rustsec/advisory-db#3841 is merged.
- Orchestrator check: the three checksums equal the crates.io index, none is yanked. `VERSION_BASELINE.md` rows changed to 5.19.1.

## Code review round 1 (wdt-code-reviewer, sonnet, 2026-12-28): APPROVE

No blocking finding. `cargo metadata --locked` accepts the lock, the dependency lists match the published manifests, `gtk` 0.19.0 never calls the changed `apply` functions of `field-offset`, no ignore entry added. The wording findings in `VERSION_BASELINE.md` are fixed by the orchestrator. Left for the next architect and researcher batch: dated status notes of D-70 that name 5.19.0, and the yank reason in `docs/research/FU-116-zbus-advisory.md`.
