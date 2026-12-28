# WP-1.2r reviews

## Engineer report summary (wdt-test-engineer, 2026-12-28)

- All 299 vector files regenerated; only the revision line differs, proven over all files byte by byte. Generator unchanged.
- `vectors/README.md` names items 31 to 34: 31 to 33 session layer, 34 node tests of WP-1.6 and WP-1.7. `TRANSFER_RELIABILITY.md` section 4: the row "Permanent" is split; malformed messages and repeated digest failures unchanged.
- No copy of the label in tests would fail.
- `--check` clean, 378 generator tests, 720 Rust workspace tests, 40 + 130 Android tests of `core:conformance` and `core:protocol`, all pass.
- Open, not changed: section 7 gives "Version mismatch" the action "none", but D-89 point 5 offers a cancel, and it has no row for an untrusted peer; section 4 calls repeated digest failures permanent, PROTOCOL.md section 9 classes `digestMismatch` per entry.

## Code review round 1 (wdt-code-reviewer, sonnet, 2026-12-28): REQUEST_CHANGES

The vectors and `README.md` are correct (checked over all 299 files). All findings are in `docs/testing/TRANSFER_RELIABILITY.md`.

Blocking:

- B1. Section 7: "none" contradicts PROTOCOL.md section 9, D-89 point 5, I6 and F-U1. Replace the last cell of "Version mismatch" with `Cancel`, and add after it:
  - `| Peer refuses as untrusted | "Pixel 8 does not accept this device. Check its visibility setting, or pair the devices again." | Cancel |`
  - `| Refused for the rate | "Pixel 8 has had too many requests from new devices. The transfer is offered again on its own." | Cancel |`
- B2. Section 4: `digestMismatch` and `entryDigestMismatch` are per entry (PROTOCOL.md section 9, F-R2, F-R3). Replace the two rows with:
  - `| Per entry | Too large for the destination, source unreadable, source keeps changing, repeated digest failures of one entry | Fail that entry only, continue the rest; the transfer never sends a failed entry again |`
  - `| Permanent | Malformed messages | Stop with a clear reason; never retry in a loop |`

Non-blocking, taken now:

- I6 (PROTOCOL.md 7.5 step 9, widened by D-89 point 2): replace "Each side reaches exactly one terminal state, the same one:" with "Each side reaches exactly one terminal state, the same on both sides except in the four cases of PROTOCOL.md 7.5 step 9:"; in its check cell replace "and they agree" with "and they agree outside those cases".
- F-N17 (D-89 point 4): replace "session limits never block a reconnect." with "session limits never block the reconnect of a trusted device; a device unknown to the receiver can get `limitExceeded` (transient) until its earlier session is done."
- F-N2 and the section 7 row "Peer unreachable after 30 minutes": older error, PROTOCOL.md 7.3 step 4 and D-35 say 15. Replace "30 minutes" with "15 minutes" in both.

The orchestrator confirms the fixes by `git diff` (OR-4 rule 3).

## Confirmed (orchestrator, 2026-12-28): APPROVE

All replacement texts checked as exact strings in the file, no "30 minutes" left. Left open as FU-121: row F-R3 names `entryRestart` where PROTOCOL.md 7.2 item 4 says `entryRestartRequest`.
