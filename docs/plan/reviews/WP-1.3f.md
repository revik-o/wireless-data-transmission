# Reviews: WP-1.3f

## wdt-code-reviewer (opus)
- Round 1 REQUEST_CHANGES: initiator never bound on send; standing read after deviceHello (revocation window); uncounted token session never closed; pairing.json not run.
- Round 2 REQUEST_CHANGES: stale skip list for pairing cases 2 and 3.
- Round 3: mechanical fix confirmed by tests (21/44 pairing cases).

## wdt-security-reviewer (opus)
- Round 1 APPROVE. Non-blocking items in FU-85.

Architect answers under PROTOCOL revision WP-1.3c: token session pairing-only, one per token, closed after the result; initiator binds on send. Size about 3,300 lines, accepted.
