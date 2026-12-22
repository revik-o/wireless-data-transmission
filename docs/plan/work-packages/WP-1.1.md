# WP-1.1: Protocol v1 final

- Owner agent: wdt-architect
- Lane: Docs
- Path scope: `docs/protocol/` (PROTOCOL.md, `docs/protocol/vectors/` README or vector list only, schemas under `docs/protocol/schemas/` if you add them), `docs/architecture/` (DECISIONS.md status notes or a proposed superseding decision, ARCHITECTURE.md), `docs/features/` where a feature text must follow the protocol
- Tags: protocol, security (the security reviewer reads the result)
- Depends on: Phase 0 (done 2026-12-22)
- Size estimate: L (documentation). If it does not fit one pass, finish sections 1 to 8 first and report the rest as WP-1.1b.

You do not commit. The orchestrator commits after the reviews.

## Goal

PROTOCOL.md becomes the frozen v1 contract that WP-1.2 (conformance vectors), WP-1.3 (Rust) and WP-1.4 (Kotlin) implement. No TODO-like gaps, no "proposed" numbers left, and an exact JSON schema per message.

## Scope (MASTER_PLAN.md WP-1.1 plus the notes collected since)

1. Resolve every open point in PROTOCOL.md using the spike results in `docs/research/spike-S*.md`. Add the exact JSON schema per message (inline or `docs/protocol/schemas/*.schema.json`) and the complete vector list that WP-1.2 builds.
2. Reliability rules, sections 7.1 to 7.9 and 8:
   - confirm or adjust them with the S3 numbers;
   - define the ports and the input and output events of the transfer state machine (D-25) as a contract both languages implement;
   - define the trace schema, consistent with `tools/transfer-lab/schemas/` and TRANSFER_RELIABILITY.md section 6.
   - D-35 option B, MASTER_PLAN amendment line 501: apply it to 7.3 steps 4 and 5, section 7 step 11, 7.5 step 1 and the section 8 rows.
   - The D-60 status (DECISIONS.md around line 1170): write the batch, the window and the growth rule into the state machine contract, and check the legacy memory budget (24 MiB) against four streams.
3. FU-72: the full-destination behaviour.
   - At transfer start, an insufficient-space decision ends `failed` with `insufficientStorage`.
   - On disk full mid-transfer, the receiver pauses with `transferPaused` reason `insufficientStorage`, then resumes within the I3 re-send limit.
   - 7.6: the per-entry `fileTooLargeForDestination` outcome and its trace event (the S3 prototype had no per-entry terminal event).
4. Clipboard: freeze `clipboardContentKind`, the `files` clipboard item, `clipboardFilesRequest` and section 7.11 (D-68, D-71). Settle the D-71 point 5 limits first. List every `transferCancel` reason, including `superseded`, `limitExceeded`, `clipboardItemUnavailable` and `clipboardSyncDisabled`.
5. Phone alerts: freeze the phone alert messages and section 6.1 (D-73, with the owner answers Q-56 to Q-61 recorded in batch 7). Keep the section 12 extension path for the post-v2.0 SMS reply.
6. Hardening (FU-16, MASTER_PLAN amendment line 516): review PROTOCOL.md 4.2 to 4.7, 5, 8 and 10. Confirm or set the numbers marked "proposed":
   - 5 s per handshake frame;
   - 10 connections per 10 s per address;
   - 4 and 16 pending handshakes;
   - 1 and 4 unknown sessions.
   Also define the pairing confirmation timeout (D-35 note; 120 s proposed, DECISIONS.md around line 264).
7. G4 (ARCHITECTURE.md line 206): state the letter case of the `deviceFingerprint` text form (spike S2). Drop `silenceRinger` from `callCommand` and its vectors (FU-28, S4a).
8. G1 (ARCHITECTURE.md line 203): decide the home of the API 19 instrumented conformance vectors, a `core/conformance` module that the APK never contains, consistent with D-56. Use a status note or a proposed decision.
9. The unknown-capability rule added in batch 7 (section 1) gets its vectors in the list.

## Acceptance criteria

1. A search of PROTOCOL.md for TODO, TBD, "proposed", "open point", "to be decided" or "?" in normative text finds nothing open.
2. Every message has a schema, and every schema has at least one valid and one invalid vector in the vector list.
3. No contradiction with DECISIONS.md. Where a decision must change, propose a superseding decision with reasons; never edit an accepted decision's points in place.
4. The protocol version stays `1`. Bump the PROTOCOL.md revision note.

## Notes from the orchestrator

- The security reviewer (opus) and the code reviewer read the result. Keep a change list at the end of your report.
- Report under 30 lines: sections changed, numbers fixed (with sources), decisions touched or proposed, the vector count, and anything you could not settle. Put owner questions in the report as questions with a proposed default; do not edit DECISIONS_NEEDED.md.
