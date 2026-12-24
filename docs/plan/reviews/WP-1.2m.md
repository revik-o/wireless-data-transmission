# Reviews: WP-1.2m

## Engineer report summary (wdt-test-engineer, 2026-12-24)
- 219 files, 1,887 cases. New `resume/report-checks.json` (27 cases) and 9 reliability sequences; two sequences beyond the list (failed hashes, sender side of `insufficientStorage` at 2^53-1). No expected value changed beyond the brief's list.
- One-rule proof: each of 17 rules switched off changes only its own cases. Planted defects 58 of 58 caught.
- 292 generator tests, `--check` and style gate pass.
- Rust fails now, for WP-1.3k (10): `chunkAcknowledgementBatch` and `chunkRejection` chunkIndex 2^30; `resumeState` repeated partial, descending partials, completed range at count, failed range at count, partial at count with chunk range, chunk index 2^30; `transferOffer` image with 0 entries, files 2 items 1 entry.
- Kotlin fails now, for WP-1.4a4 (7 and 1): the six `resumeState` cases, `transferOffer` files 2 items 1 entry; `VectorCopySelfCheckTest` loads every `resume/` file as `ResumeVectorCase` and needs a loader for the new shape.
- No Rust or Kotlin test runs `reliability/` or `report-checks.json` yet. `report-checks.json` belongs to WP-1.3k and WP-1.4a4, `reliability/` to WP-1.6.
- Specification questions: Q1 7.6 step 1 compares free space with the uncapped size plus reserve while `availableBytes` is capped, so a device reporting the cap is judged insufficient with equal numbers. Q2 does "leave every queue and window" of `entryUnavailable` also drop reported chunks awaiting `hashChunk`? Q3 after `loseSessions`, does an unanswered `openSession` still count as waiting in `startStreams`? None is encoded.
- To confirm: journal entries in `report-checks.json` carry an optional `outcome`.
