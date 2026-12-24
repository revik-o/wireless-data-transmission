# WP-1.2p reviews

## wdt-architect, D-86, revision "2026-12-24, FU-106" (2026-12-24)

Read from the text only: no engine or model has run it. No message, field or schema change, and no change to the shipped Rust or Kotlin message code.

Rules:

- FU-106: `entryEndBatch`, `entryUnavailable`, `entryRestart` or `entryRestartRequest` naming a listed directory ends the transfer with `malformedMessage`; `createEntry` alone decides a directory's outcome. An unlisted entry still gives nothing.
- P1, P2, P3, S1, S7: one bound on entries without an outcome replaces the limits (4,096, 16,384) and places (500 + 500) of D-85. The receiver allows 2,048 unfinished entries, one more gives `limitExceeded`. The sender lists further only while fewer than 1,024 entries have no outcome, so an honest one has at most 1,523. Holding ends back (P1) would pile up verified files without an end; kept digest places (P2) would block good files; P3 has no case left, because `entryCreated` always releases the chunk.
- S1: a request for a done entry, or with another count, gives nothing; one `inspectSource` for each entry. "One at a time" also covers `createEntry`, `computeEntryDigest`, `publishEntry`; an answer overtaken by a restart counts for nothing.
- S2: a failure that meets unanswered file work is kept, and the answer decides. The file store works in output order. Hole found and closed: a flush from before a restart could mark an old chunk as verified, so a file with a hole could be published; chunks of an entry that starts over leave every batch whose commit is not written yet.
- S3: `transferEnded` keeps the three counts on both sides, a repeated `transferCompleted` carries them.
- S4: only the latest `pauseChanged` of each side and the latest `retentionConsumed` are kept.
- S5: `entryRestart` gives nothing for an entry with an outcome or an unanswered `publishEntry`.
- Added: the sender journals outcomes that a report lists.

Changed rows: sender 28, 42, 45, 46; receiver 15, 25, 26, 28, 31, 32, 33, 35. Prose: `schedule`, `closeBatch`, `removePause`, `failEntry`, `checkPartialEntries`, 7.14 rule 5, the table of waits; sections 6.2, 7, 7.3, 7.5, 7.13, 8, 9, 10, 11 item 12, 13.
Records: `transferEnded` (+3 counts); `entryOutcomeReceived` (no `errorCode` when it comes from a report); `entryRestartApplied` removes chunks and end, `entryProgressLost` chunks only; the latest `entryRestartRequested` counts.

Existing sequences that change:

- Counts in `transferEnded`: `receiver-ending-retries-the-commit-90-times`, `receiver-ending-stopped-by-the-user`, `receiver-happy-path`, `receiver-restart-with-every-outcome-ends-completed`, `receiver-retention-end-with-a-failed-entry-completes`, `receiver-retention-end-with-every-entry-verified-completes`, `receiver-start-after-a-stop-does-the-work-that-it-owes`, `sender-cancel-meets-transferCompleted`, `sender-happy-path`, `sender-resume-request-answered-with-transferCompleted`.
- New `entryOutcomeReceived` at the report, later commit numbers shift: `sender-names-of-an-entry-the-receiver-was-not-told-of-give-nothing`, `sender-pending-restarts-are-confirmed-by-completed-and-failed-ranges`, `sender-resume-lists-the-manifest-from-the-lowest-entry-without-an-outcome`, `sender-resume-pages-and-a-receiver-pause-in-force`.
- `computeEntryDigest` written twice unanswered: `sender-pause-survives-a-reconnect` (step 13), `sender-second-restart-that-the-receiver-asks-for-waits-for-the-backoff` (steps 12, 18). Add an ignored digest answer in `connecting`, or drop the repeated output.
- Digest answers without an output: rebuild `receiver-entry-digest-mismatch-restart-then-failure` (steps 8, 9).

New sequences: PROTOCOL.md section 11 item 12, "Entries (D-86)". Vectors README line 225 names the old limits.

Memory (computed, not measured): (4,096 + 4,096 + about 700 estimated) = 8,892 bytes x 2,048 = 17.4 MiB, plus 2.4 MiB for the outcomes of 10,000,000 entries. Kotlin 11.3 + 17.4 + 2.4 = 31.1 MiB, about 7 MiB over the 24 MiB legacy budget; Rust 55.1 of 64 MiB. Owner question Q-68, default accept.

For WP-1.6 and WP-1.7: measure small-file throughput early; the effect of the 1,024 window on target T5 is unmeasured.
