# WP-0.8h: Lock update for the zbus advisory and the yanked field-offset

- Owner agent: wdt-devops-engineer
- Lane: E exclusive (the change crosses `desktop/` and `docs/architecture/`; lanes A and B are idle)
- Path scope: `desktop/Cargo.lock`, `docs/architecture/SUPPLY_CHAIN.md`
- Tags: supply chain
- Depends on: FU-116 research, `docs/research/FU-116-zbus-advisory.md`
- Size: S, under 80 changed lines

## Goal

The desktop app no longer contains the `zbus` version with RUSTSEC-2026-0724 nor the yanked `field-offset` 0.3.6.

## Known

- `zbus` 5.19.1 (2026-12-28, published by the project's own release workflow) ignores unknown header fields and flags and satisfies the plugin's `^5.9`. No other release of the plugin is needed.
- The advisory still names only `>=6.9.0` as fixed, so `cargo deny` keeps reporting 0724 until rustsec/advisory-db#3841 is merged. That is expected and no reason for an ignore entry.
- `field-offset` 0.3.8 (2026-12-27) replaces the yanked 0.3.6; it comes in through `gtk` 0.19.0.

## Scope

1. In `desktop/`: `cargo update -p zbus --precise 5.19.1` and `cargo update -p field-offset`.
2. Read the whole lock diff. List every package that changes, with old and new version, and say why. Keep changes that cargo needs for these two updates; undo unrelated ones with `--precise` where cargo allows it, and name those that stay.
3. For `field-offset` 0.3.8: compare the published crate with 0.3.6 (files, build script, dependencies, owner on crates.io) and say what changed. It is two days old and replaces a yanked version, so say why 0.3.6 was yanked if that can be found out.
4. `docs/architecture/SUPPLY_CHAIN.md`: every place that names `zbus` 5.19.0. The three ignores for unmaintained crates stay as they are.
5. No change of any `Cargo.toml` or `desktop/deny.toml`.

## Acceptance

`cd desktop && cargo test --locked --workspace && cargo clippy --locked --workspace --all-targets -- -D warnings`; `cargo deny --locked check` reports 0724 as its only error, or nothing if the advisory has been updated; `python3 -B -m unittest discover -s .github/scripts/tests -p test_policy_list_consistency.py`; the build of `desktop/fuzz`, whose own lock is checked for the same two crates (report, do not change). Windows is judged by CI. No git writes. Report under 20 lines with CHANGED PATHS.
