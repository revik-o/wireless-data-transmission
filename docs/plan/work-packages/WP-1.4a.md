# WP-1.4a: Kotlin `core/protocol`: records, control messages, strict JSON, limits, error codes

- Owner agent: wdt-android-engineer
- Lane: A (android)
- Path scope: `android/core/protocol/`, `android/core/conformance/` (protocol suites only), `android/gradle/libs.versions.toml` (only for this module's dependencies)
- Tags: protocol, security
- Depends on: WP-1.2d (ee2c36b), WP-1.3a (Rust counterpart, for reference only)
- Size: cap 1,500 changed lines of logic and tests.

WP-1.4 is split: 1.4a protocol (this), 1.4b crypto, 1.4c session, 1.4d eventstream check and remaining items.

## Scope (PROTOCOL.md sections 5, 6, 8, 9, 11; D-76, D-78; `docs/protocol/schemas/`; MASTER_PLAN amendment for WP-1.4)

1. Binary record encoding and decoding (section 5): layout, the 8 MiB rule, `entryIndex` below 10,000,000, chunk index below 2^30.
2. Control message types (section 6) with the strict RFC 8259 rules and the mandatory lexical pass (repeated names, unknown members, lone surrogates, number rules, UTF-8 byte limits, cross-field rules). Use kotlinx.serialization json 1.13.0 (VERSION_BASELINE) or a hand-written decoder if strictness requires it; either way the lexical pass is our own code. `connectionIntent` including `pairingToken` (control only).
3. Limits (section 8) and error codes (section 9) as typed values. Builders for types with three or more fields. Named lambda parameters, no `it`.
4. API 19: only APIs the animalsniffer check allows; no `java.time`, no `java.util.function`, no streams.
5. Conformance suites in `core/conformance` (consumed by `core/protocol` `testImplementation`, D-77) for `messages/`, `records/`, `noise/connection-intent.json`, `discovery/` (decoding only) and `qr/`. Every case passes as written; report counts per file and any case you believe is wrong.

## Acceptance

`cd android && ./gradlew :core:protocol:test :core:conformance:test detektMain detektTest ktlintCheck animalsnifferMain`; style gate clean on `android/core`. No emulator run in this WP (WP-1.4d runs the suites on API 19 through CI). New dependencies at latest stable, matching VERSION_BASELINE. Report under 15 lines: CHANGED PATHS, vector counts, commands, NEW DEPENDENCIES, spec questions.
