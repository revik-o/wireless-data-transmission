# WP-1.4c1b2 reviews

## Engineer report summary (wdt-android-engineer, 2026-12-29): complete

- 1,462 changed lines (1,226 added, 236 deleted). Built: the first record both ways (frame of 17 to 4,113 bytes checked on the header, phase deadline only, version equal to the selected one), trust compared before `deviceHello` and before the return, `EstablishedHandshake` handed over through `exchange(takeOver)`, a wiped key pair copy for each handshake, the preamble refusal of 4.1 rule 4, `RecordCodec` range decode, `FirstRecord` result. A decryption failure maps to protocol violation.
- All 74 limit cases decided: 36 + 16 (crypto) + 22. Planted 38 of 38; the first pass showed two gaps in tests (revoked then trusted again; initiator keeping its key copy), fixed.
- `./gradlew test --rerun-tasks` 459 tests, 0 failed, 0 skipped (session 94, protocol 136, crypto 81, conformance 40); static checks, four assembles, `checkLicenses`, dex report (one dex, 8,078), style gate clean. Emulators left to CI.
- On record: 17 of 93 session tests failed in the first run, one fixture error. A race in `PreambleRefusalTest` and four older tests (the end read right after the test clock moved, before the watchdog had armed the new wait; 27 of 6,000 rounds late), fixed with `awaitEnding()`; test timing only.
- Rust differs: no comparison of trust before its `deviceHello` or before the return; the preamble refusal (WP-1.3u); no wiped key copy (WP-1.3u).
- For 1.4c2: `EstablishedHandshake` holds `connection` and `ciphers`, its `close()` is a plain close; `admission` carries scope, standing, token, generation, count; no subscription yet; `takeOver` runs on the caller's dispatcher and must not block.
- A peer can still: hold a connection refused in the preamble, or one that waits for the first record, for up to 10 s, a refused one after the handshake about 20 s; cause X25519 work; open any number of parallel handshakes (1.4c4).
