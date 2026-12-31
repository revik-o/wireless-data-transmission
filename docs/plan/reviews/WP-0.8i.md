# WP-0.8i reviews

## Engineer report, 2026-12-31

`zbus` and `zbus_macros` 5.19.1 to 5.19.2, `zvariant` 5.15.1 to 5.15.2, `zvariant_utils` 4.2.0 to 4.2.1; 540 packages before and after. `cargo update --precise` also re-pointed edges of unrelated crates, so only the four version and checksum pairs were applied by hand. `cargo deny` ok in all four sections; 805 tests, 0 failed, 0 ignored; clippy and fmt clean (Linux). `spikes/S4`, `S5` (Linux part) and `S6` hold affected `zbus` 6.x versions; no CI job builds them and nothing ships from them.

The orchestrator compared the checksums with crates.io: all match, none yanked.

## Code review (sonnet), 2026-12-31: APPROVED

No blocking finding. Only the four entries changed, no edge changed, no ignore entry; the manifests of the new versions differ only in version numbers and are satisfied by the lock. The wording of the baseline rows was corrected as asked.
