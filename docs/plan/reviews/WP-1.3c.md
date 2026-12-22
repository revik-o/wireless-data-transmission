# Reviews: WP-1.3c

## wdt-code-reviewer (opus)
- Round 1 REQUEST_CHANGES: abort sent FIN before RST; 12 tamper vectors could not fail; trusted transferData accepted for any transfer; trust removal did not skip the writer queue, Lagged ignored; struct literals instead of builders.
- Round 2 APPROVE.

## wdt-security-reviewer (opus)
- Round 1 REQUEST_CHANGES: pre-auth file-descriptor exhaustion (permit dropped before the 5 s drain).
- Round 2 APPROVE. Probe: 16 sockets held at the global limit.

Deferred to WP-1.3d (FU-83). PROTOCOL revision "2026-12-23, WP-1.3c" and the D-06 notes came out of these reviews. Size about 5,100 lines, accepted.
