# Reviews: WP-1.2a, conformance vector generator and the stdlib-only vector sets

What changed:
- `tools/vector-generator` (stdlib Python, written from PROTOCOL.md alone).
- Generated sets: `messages/`, `qr/`, `paths/`, `sas/`, `trace/`, `discovery/`, `resume/` and `noise/connection-intent.json`.
- The `vector-generator.yml` workflow (unit tests, then `--check` for missing, stale or orphaned files).
- The Unicode 16.0.0 simple case folding table (from CaseFolding.txt, sha256 recorded, Unicode-3.0 notice).
- Architect answers in PROTOCOL.md (revision "2026-12-22, WP-1.2a"), vectors/README.md, and new decision D-78. D-78 covers:
  - the vector format additions;
  - `resumeState` paging;
  - the extension and suffix rules;
  - the QR check order;
  - crashed-run traces;
  - canonical base32 tokens;
  - ASCII-case reserved names and Unicode simple case folding for collisions;
  - the link check before suffixes;
  - the receiver restart rule;
  - the bounded `transferEnded` retry in `ending` (90 attempts, user can stop waiting);
  - the second I6 exception.
- `pairingRequest.schema.json` token pattern `^[A-Z2-7]{25}[AEIMQUY4]$`.

Size: about 1,500 lines of logic and tests plus about 1,480 lines of case tables. The reviewer counts the tables as data, so no split. The overrun is recorded here.

## wdt-code-reviewer (opus), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.

Blocking findings:
1. The base token was not canonical base32, and the spec said nothing on trailing bits.
2. D-78 point 5 rationale contradicted the receiver `endTransfer`. There was also an I6 gap: a cancel after the last outcome could end as completed.

Non-blocking findings:
- The QR cases were not cross-checked.
- The lone-surrogate case only appeared in a UUID field.
- Trace lines were parsed with `json.loads`.
- Case folding was undefined.
- The order of the link check and the suffix was undefined.
- A `qrAddresses` vectorSet was missing.

About 80 cases were recomputed. Apart from the token, all matched.

## Round 2

The architect settled every point and the engineer applied them.

VERDICT: REQUEST_CHANGES:
- Six section 11 item 10 cases were missing.
- 7.5 step 9 named one case only.
- The `ending` retry was unbounded and ignored a user cancel, which breaks I6.
- The README did not document the `nameCollisions` fields.

## Round 3

All fixed. VERDICT: APPROVE.

Non-blocking finding (FU-75): the differing-terminal trace case (completed, then failed) cannot happen for a receiver. Use cancelled, then failed `transferExpired`, or rename it as a generic checker case.

Checks:
- 50 unit tests pass.
- `--check` reports the files up to date.
- The style gate checked 37 files with no problems.
- actionlint is clean.
