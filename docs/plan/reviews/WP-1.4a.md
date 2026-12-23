# Reviews: WP-1.4a

## Engineer report summary (wdt-android-engineer, 2026-12-23)
- PARTIAL at the size cap (about 1,824 added lines). Done: records, frames and stream order, JSON lexical pass, `connectionIntent` decoding, QR and address rules, limits, error codes. Not done: control messages (WP-1.4a2, WP-1.4a3), discovery decoding and `connectionIntent` encoding (WP-1.4a2).
- Vectors passed: records 76/76, frames 7/7, stream-order 31/31, connection-intent 37/37, QR codes 112/112, addresses 46/46, listener-addresses 16/16.
- `:core:protocol:test :core:conformance:test detektMain detektTest ktlintCheck animalsnifferMain`, `checkLicenses`, style gate: pass.
- Hand-written decoder instead of kotlinx.serialization (allowed by the brief). bcprov-jdk15to18 1.87, already in the catalog, becomes a shipped dependency of `core/protocol` for BLAKE3.
- `core/conformance/.../json/JsonObject.kt` got two accessors, outside the suites.

## Open questions for wdt-architect
- A1 Rust against the spec (by reading): `lexical_scan.rs` drops unpaired surrogates from member names, so `"ty\ud800pe"` beside `"type"` counts as a repeated `type` (protocolViolation). By PROTOCOL 1.3 it is a different name.
- A2 Rust against the spec: `chunk_end.rs` refuses `chunkLength` above 8 MiB at layout; section 5 does not list that. Kotlin refuses it at the manifest check, so an unlisted entry waits first. Which is right?
- A3 Is the QR scheme case-sensitive? Both implementations require lowercase `wdt://pair?`.
- A4 PROTOCOL 1.3 and CROSS_LANGUAGE_NETWORKING section 3 describe kotlinx.serialization settings; the Kotlin decoder is hand-written.
