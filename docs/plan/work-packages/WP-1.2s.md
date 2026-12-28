# WP-1.2s: Vectors for the new six-digit code (FU-125 package 1)

- Owner agent: wdt-test-engineer
- Lane: E exclusive (test vectors and their generator; lanes A and B are idle)
- Path scope: `docs/protocol/vectors/`, `tools/vector-generator/`
- Tags: `protocol`
- Depends on: D-91, D-92. Blocks WP-1.3o, WP-1.4d, WP-1.2t.
- Size: at most 1,500 changed lines written by hand; generated vector files do not count

## Goal

The shared vectors describe the exchange of D-91, so that Rust and Kotlin can be built against the same bytes.

## Read first

D-91 and D-92 in `docs/architecture/DECISIONS.md`; PROTOCOL.md 4.3, 4.4, 4.5, 4.7, 4.8, 8 and section 11 items 2, 13, 19, 20, 34 and 35; the lists of vectors in `docs/plan/reviews/FU-125.md` (architect round 1 to 3).

## Scope

1. `sas/codes.json`: handshake hash, both nonces, commitment, SAS bytes and code; both labels as bytes; codes with leading zeros; the worked example of PROTOCOL.md is one of the cases.
2. Wrong commitments: a set in which the reveal does not match, each with the expected failure for pairing (`sasMismatch`) and for an offer (`malformedMessage`): one bit of the nonce, one bit of the commitment, another handshake hash, a commitment of another session, the two nonces exchanged.
3. `messages/sasCommitment.json`, `sasNonce.json`, `sasReveal.json` from their schemas: valid cases, wrong lengths, missing and unknown fields, as the other message vectors do.
4. No SAS fields in `noise/handshakes.json`.
5. The existing cases of `scenarios/pairing.json` and `trust.json` that show a code get the exchange. The harness computes its own side (section 11 item 19). New scenarios for order, place, rates, pause, crossing, release and restart belong to WP-1.2t; do not start them.
6. The revision label of PROTOCOL.md in every file, and the vectors README (messages, counts of schemas).
7. The generator computes everything from the specification, independent of the Rust and Kotlin code. Its tests prove the worked example, and catch a planted swap of the nonces, a missing label and a wrong label.

## Acceptance

- `python3 tools/vector-generator/generate_vectors.py --check` and the tests of the generator pass; the schema test passes.
- `git diff --stat` of the vectors: say which files changed in more than the label.
- The conformance suites of Rust and Kotlin will fail until WP-1.3o and WP-1.4d. Run both once and list what fails, so that those briefs are complete; change no code there.
- Style gate. No git writes. Report under 30 lines with the lists above, open questions about the text of the specification, CHANGED PATHS.
