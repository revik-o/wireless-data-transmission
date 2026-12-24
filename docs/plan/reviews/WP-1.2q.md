# WP-1.2q reviews

## Engineer report summary (wdt-test-engineer, 2026-12-24)

- All five listed items done. Beyond the revision line only the two named sequences and the README differ under `docs/protocol/vectors/`.
- Both planted defects (an unknown sender gets 1000, a trusted one gets 0) refused by the field checks.
- Rust 672, Kotlin 130 and 40 pass; count pins untouched.
- E1, noticed and not changed: the scenario cases `clipboard-files-offer-with-too-little-storage` and `clipboard-image-offer-with-too-little-storage` expect `maximumParallelStreams` 1 from a paired source; 7.14 `decide` gives the device's value (4 in the other clipboard cases).

Orchestrator rerun: `--check` up to date, 378 generator tests pass, style gate clean, the vector diff is as reported.
