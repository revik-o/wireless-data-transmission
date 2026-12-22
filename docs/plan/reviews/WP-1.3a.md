# Reviews: WP-1.3a (with WP-1.2h vectors and PROTOCOL revision "2026-12-23, WP-1.3a")

## wdt-code-reviewer (opus)
- Round 1 REQUEST_CHANGES: nested structs accepted a JSON array for an object (serde `visit_seq`); limits written twice. Size about 3,750 lines accepted (one-type files, no split).
- Round 2 APPROVE.

## wdt-security-reviewer (opus)
- Round 1 REQUEST_CHANGES: internally tagged enum let enum fields decode from objects; unpaired surrogate in `type` read as a known type. Spec gaps (QR query syntax, multi-subnet check, chunkIndex 2^30) settled by the architect; WP-1.2h added vectors.
- Round 2 APPROVE. Code reviewer did not re-review the security delta; covered by the security review, 91 crate tests and every vector case passing.

Open: `cargo deny` runs in CI only (FU-80); CI check that serde_json `unbounded_depth` stays out of the runtime graph (FU-80).
