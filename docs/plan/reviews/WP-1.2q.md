# WP-1.2q reviews

## Engineer report summary (wdt-test-engineer, 2026-12-24)

- All five listed items done. Beyond the revision line only the two named sequences and the README differ under `docs/protocol/vectors/`.
- Both planted defects (an unknown sender gets 1000, a trusted one gets 0) refused by the field checks.
- Rust 672, Kotlin 130 and 40 pass; count pins untouched.
- E1, noticed and not changed: the scenario cases `clipboard-files-offer-with-too-little-storage` and `clipboard-image-offer-with-too-little-storage` expect `maximumParallelStreams` 1 from a paired source; 7.14 `decide` gives the device's value (4 in the other clipboard cases).

Orchestrator rerun: `--check` up to date, 378 generator tests pass, style gate clean, the vector diff is as reported.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES, only for E1

The five listed items are done and right; no unknown sender gets the measured value anywhere. Checks run: `--check`, style gate.

- E1 (blocking), an older wrong expected value: `maximumParallelStreams` must be 4 in `scenarios/clipboard.json` `/cases/16/steps/5/expect/message` (files) and `/cases/17/steps/2/expect/message` (image). The source is in the trust store with `pairing`, and 7.14 `decide` gives this device's `deviceHello` value unless `senderTrust` is `unknown`; a version 1 device sends 4 (section 6). `availableBytes` 1000 is right there. Fix: pass 4 in `scenario_clipboard_extra_cases.py:19` and `:23`; correct "No other expectation changes" in the vectors README line 246. No other file has the pattern wrongly.
- FU-110: `answers.json` gives a paired sender stored decisions with 1 stream, which `decide` would not produce for one. The expected answers only repeat the setup, so they are right.

Orchestrator direction: E1 becomes item 6 of the brief; confirmed from the diff (OR-5 rule 3).
