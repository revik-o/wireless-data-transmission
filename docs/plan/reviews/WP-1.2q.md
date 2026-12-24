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

## Item 6 (E1), confirmed by the orchestrator from the diff

`scenarios/clipboard.json` differs in exactly the two values (1 to 4) and the revision line; `--check` up to date, style gate clean. The engineer's run: 378 generator tests, Rust 672, Kotlin 130 and 40 pass; no test pins the old value.

## wdt-security-reviewer (opus), text of D-87 (commit 0b891d9): APPROVE

Run: `--check` and a scan of every `insufficientStorage` decision (0 to the unknown sender, 1000 to paired ones). The rest is reading. No blocking finding. Follow-ups (FU-112), short text fixes in PROTOCOL.md that change no vector content:

- S1, section 10: a fit does not end the search, because the sender can cancel the prompt and offer again. After one acceptance it can also list a huge file, read `transferPause`, withdraw it with `entryUnavailable`, wait for `transferContinue` and repeat, outside the offer limit. State both as accepted.
- S2, 7.6 step 6: a "begun" note written before the create can name a file that WDT did not make; the next look would delete it. Rule: note the name, create exclusively, flush "begun", then write the first byte. Without "begun", delete only an empty file. A noted name counts as taken for other transfers.
- S3, line 765 and D-87 point 3: "never named lost" must cover only entries without a verified chunk. Otherwise an entry whose moved file the user deleted before the outcome commit pauses until someone cancels.
- S4: opening a part file for a write or a flush never creates it; only `createEntry` does. A MediaStore update of 0 rows means missing.
- S5: hash the staging file while copying it and compare with the journaled digests; it costs no extra read.
