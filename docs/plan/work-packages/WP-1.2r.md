# WP-1.2r: Vectors for the protocol revision of D-89, and two documents in line with it

- Owner agent: wdt-test-engineer
- Lane: E exclusive (lanes A and B are idle)
- Path scope: `docs/protocol/vectors/` (generated files and `README.md`), `docs/testing/TRANSFER_RELIABILITY.md`; `tools/vector-generator/` only if the generator needs a change
- Tags: protocol
- Depends on: D-89 (committed, not pushed). Blocks the push of D-89 and the lane B WP for it.
- Size: S; besides the generated files under 60 lines

## Goal

CI is green again for PROTOCOL.md revision "2026-12-28, FU-118".

## Scope

1. Run `python3 tools/vector-generator/generate_vectors.py`. Expected: all 299 files change only in the revision line, because D-89 changes no message, field, schema or expected value. Prove it with a check over the whole diff, not a sample. Any other difference: stop and report it.
2. `docs/protocol/vectors/README.md`, the sentence "Section 11 items 31 and 32 have no vector file": name items 33 and 34 too. Read both items first and say who covers them (session layer, or the transfer engine of WP-1.6).
3. `docs/testing/TRANSFER_RELIABILITY.md` section 4, row "Permanent": it says "never retry in a loop" for a version mismatch and an untrusted peer. By PROTOCOL.md section 9 and 7.14 these are permanent for the session or the attempt only, and the sender tries again with backoff in its window. Correct the row, and the class test in the text if it repeats the claim. Do not weaken what it says about malformed messages and repeated digest failures.
4. Look for copies of the revision label or of the changed rules in tests of `tools/`, `android/` and `desktop/` that would fail. Do not edit `android/` or `desktop/`: report them.

## Acceptance

- `python3 tools/vector-generator/generate_vectors.py --check` clean; `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .` passes.
- The consumers of the vectors pass: `cd desktop && cargo test --workspace` and `cd android && ./gradlew :core:conformance:test :core:protocol:test` (say so when a module has another name).
- Style gate on the changed paths. No git writes. Report under 15 lines with the proof of item 1 and CHANGED PATHS.
