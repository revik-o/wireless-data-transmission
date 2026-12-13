# desktop

Cargo workspace of the WDT desktop app for Windows 10 and 11 and for Linux (X11 and Wayland).

It will hold the Rust crates in `crates/*` (for example protocol, crypto, session, discovery, transfer, storage, clipboard, telephony, shell integration, node and the reference `wdt-cli`), the Tauri 2 app in `src-tauri/` and the Angular frontend in `frontend/`.

The crate list and the responsibility of each one are in `docs/architecture/ARCHITECTURE.md`, section 3.

Work package WP-0.4 creates the contents of this folder.
