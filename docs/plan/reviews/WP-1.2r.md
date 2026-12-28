# WP-1.2r reviews

## Engineer report summary (wdt-test-engineer, 2026-12-28)

- All 299 vector files regenerated; only the revision line differs, proven over all files byte by byte. Generator unchanged.
- `vectors/README.md` names items 31 to 34: 31 to 33 session layer, 34 node tests of WP-1.6 and WP-1.7. `TRANSFER_RELIABILITY.md` section 4: the row "Permanent" is split; malformed messages and repeated digest failures unchanged.
- No copy of the label in tests would fail.
- `--check` clean, 378 generator tests, 720 Rust workspace tests, 40 + 130 Android tests of `core:conformance` and `core:protocol`, all pass.
- Open, not changed: section 7 gives "Version mismatch" the action "none", but D-89 point 5 offers a cancel, and it has no row for an untrusted peer; section 4 calls repeated digest failures permanent, PROTOCOL.md section 9 classes `digestMismatch` per entry.
