# WDT — Wireless Data Transmission

Open-source, AirDrop-style app: send files, folders, clipboard and call events directly between devices on the local network. No accounts, no cloud, end-to-end encrypted.

## Platforms

- Android 4.4 (API 19) to Android 17 (API 37), phones and tablets
- Windows 10 and 11
- Linux, X11 and Wayland

## Status

Version 2.0.0 is in development. There is no release yet.

## Documentation

- [Architecture](docs/architecture/ARCHITECTURE.md)
- [Wire protocol](docs/protocol/PROTOCOL.md)
- [Master plan](docs/plan/MASTER_PLAN.md)
- [Coding style](docs/style/CODING_STYLE.md)
- [Transfer reliability](docs/testing/TRANSFER_RELIABILITY.md)

## Repository layout

- `android/`: will hold the Android app in Kotlin, flavors `legacy` and `modern`
- `desktop/`: will hold the Rust workspace, the Tauri 2 app and the Angular frontend
- `design/`: design tokens and icons
- `app-refs/`: Figma screenshots, the visual reference
- `docs/`: plans, architecture, protocol, style guide, research
- `tools/`: style gate, branch guard and the transfer reliability lab
- `spikes/`: Phase 0 experiments

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
