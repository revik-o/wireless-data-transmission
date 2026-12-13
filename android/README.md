# android

Gradle root of the WDT Android app, written in pure Kotlin. No Rust and no NDK.

It will hold the convention plugins in `build-logic/`, the shared modules `core/*`, `data/persistence`, `platform` and `presentation`, the two UI modules `ui-modern` and `ui-legacy`, and the `app` module with the product flavors `legacy` (API 19) and `modern` (API 24 and newer).

The module list and the dependency direction are in `docs/architecture/ARCHITECTURE.md`, section 2.

Work package WP-0.3 creates the contents of this folder.
