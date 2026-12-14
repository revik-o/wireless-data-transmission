# desktop

Cargo workspace of the WDT desktop app for Windows 10 and 11 and for Linux (X11 and Wayland).

## Layout

- `crates/*`: the Rust crates `wdt-eventstream`, `wdt-protocol`, `wdt-crypto`, `wdt-session`, `wdt-discovery`, `wdt-transfer`, `wdt-simulation`, `wdt-storage`, `wdt-clipboard`, `wdt-telephony`, `wdt-shell-integration`, `wdt-window-chrome`, `wdt-node`, `wdt-cli` and `wdt-ipc-contract`. The responsibility of each one is in `docs/architecture/ARCHITECTURE.md`, section 3.
- `src-tauri/`: the Tauri 2 app (work package WP-0.4c).
- `frontend/`: the Angular app (work package WP-0.4b). `frontend/src/app/bridge/generated/ipc-contract.ts` is generated and is the only file there that Rust writes.

## Commands

| Purpose | Command |
|---|---|
| Tests, lint and format check | `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check` |
| Regenerate the TypeScript bindings | `cd desktop && cargo run -p wdt-ipc-contract --bin export-ipc-contract` |
| Reference peer version | `cd desktop && cargo run -p wdt-cli -- --version` |

`wdt-ipc-contract` has two tests: one fails when the committed bindings differ from a fresh export, the other fails when the file contains `//` or `/*`. Run the regenerate command after changing any type in that crate. Never edit the generated file by hand.
