# Reviews: WP-1.2n

## Engineer report summary (wdt-test-engineer, 2026-12-24)
- 19 new shared cases, no existing case changed: report-checks 29 to 36, resumeState 24 to 27, transferOffer 36 to 41, chunkAcknowledgementBatch 13 to 15, paths/rules 32 to 34 (Rust pins: 394 to 404, 25 to 27, 29 to 36).
- 18 defects of `reviews/WP-1.3k.md` planted, all caught by a shared case; with the old vectors 17 of the 18 pass.
- Rust fails only its three count pins. Kotlin fails 10 cases (input for WP-1.4a4): the six `resumeState` cases, `files` with 2 items and 1 entry, and now 10,000 items with 9,999 entries, the third partial entry out of order, the second partial entry at the count.
- Not possible as a shared case: a journal count error (Rust unit test).
- Confirmed together with the fix round of WP-1.3k.

## wdt-code-reviewer (opus): confirmed with WP-1.3k round 2 (2026-12-24)
All 19 expected values are right by the specification, each invalid or declined case breaks exactly one rule. Two more cases for B3 (`resumeState` 27 to 29), named by the reviewer with their expected result; both defects fail them.
