# Vector generator

Python 3, standard library only. `python3 tools/vector-generator/generate_vectors.py` writes the conformance vectors to `docs/protocol/vectors/`; `--check` fails when a file is missing, stale or no longer generated. Tests: `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`.

## Reference primitives and official vectors

The generator needs no dependency and does not call the Kotlin or Rust code. `blake3_reference.py` (hash mode with extended output), `x25519_reference.py`, `chacha20_poly1305_reference.py` and `noise_handshake_reference.py` with `noise_symmetric_reference.py` (`Noise_XX_25519_ChaChaPoly_SHA256`, Noise revision 34) are plain Python written from the specifications; SHA-256, HMAC and HKDF use `hashlib` and `hmac`. `official_vector_checks.py` runs each of them against the official vectors in `official_vectors/`: `generate_vectors.py` runs it before it builds any document, with `--check` as well, and stops with `OfficialVectorMismatch` when a value differs, and `tests/test_official_primitive_vectors.py` runs it as unit tests:

| Primitive | Official vectors | Source and checksum | License |
|---|---|---|---|
| BLAKE3 | all 35 cases of `test_vectors.json`, the 131-byte extended output and the 32-byte hash, 0 to 102,400 bytes (`blake3_test_vectors.json`, verbatim) | https://raw.githubusercontent.com/BLAKE3-team/BLAKE3/master/test_vectors/test_vectors.json, SHA-256 `dcb91ea8accc77e6d6e632af7cdc1a99a9f3ae78cf648da595c7d064db32f624` | CC0 1.0 or Apache-2.0 |
| X25519 | RFC 7748 section 5.2 (two vectors, 1 and 1,000 iterations) and section 6.1 | https://www.rfc-editor.org/rfc/rfc7748.txt, SHA-256 `279ca0ecc5e92e2962e27b846986aeb74729d9dd34bd4a04a362f80dcb596ad3` | IETF Trust, test vectors of an RFC |
| ChaCha20-Poly1305 | RFC 8439 section 2.5.2 (Poly1305), 2.8.2 and appendix A.5 (AEAD) | https://www.rfc-editor.org/rfc/rfc8439.txt, SHA-256 `25bef70fbf7a07ff45c2fe4cb7c6ce954eac687413d8610603268b4e4415324c` | IETF Trust, test vectors of an RFC |
| Noise XX | The `Noise_XX_25519_ChaChaPoly_SHA256` vector of noise-c and the one of cacophony: three handshake messages, the handshake hash and three transport messages each (`noise_xx_25519_chachapoly_sha256_vectors.json`, from which the generator writes `docs/protocol/vectors/noise/official-noise-vectors.json` with the license notices) | https://raw.githubusercontent.com/rweather/noise-c/master/tests/vector/noise-c-basic.txt, SHA-256 `e826749cf90efda26be85410381f4b1f75552c61c7c0dcad7f9ffb4d639e4e45`; https://raw.githubusercontent.com/centromere/cacophony/master/vectors/cacophony.txt, SHA-256 `3bde7c09a6f349ee11c825c50fcc02649f8f02a47c857a459206b357f9386cae` | MIT (noise-c), Unlicense (cacophony) |
| HKDF-SHA256 | RFC 5869 test cases 1 to 3, written into `sas/hkdf-rfc5869.json` | RFC 5869 appendix A | IETF Trust |

`official_vectors/noise_xx_25519_chachapoly_sha256_vectors.json` holds the entries named `Noise_XX_25519_ChaChaPoly_SHA256` of the two source files, unchanged, selected once by name; `rfc_7748_and_8439_vectors.json` holds the values of the RFC sections above as lowercase hex. BLAKE3 keyed hash and key derivation are not implemented, because the protocol uses the default hash mode only. The reference also reproduces every case of the architect's hostile public key file of 2026-12-14 byte for byte, which is a second check of X25519 and of the Noise code, and the unchecked X25519 gives the all-zero result for every low-order input, as the file's provenance states.

## Transition tables

`transition_tables.json` holds the PROTOCOL.md 7.14 sender and receiver tables as data: the verbatim source lines, the rows transcribed from them, the procedures they name, and the `(state, input)` pairs that the default rule ignores (`ignoredPairs`, with the reason `ignoredByDefault` or `ambiguous`). `transition_completeness.py` fails on a pair with no row, an undefined state, input, action, timer, trace event, message type or journal record, a terminal state that can be left, and a source line that differs from PROTOCOL.md. `generate_vectors.py` runs it on every run and `--check`. `transition_walker.py` walks a sequence of steps through the tables; the `reliability_*_cases.py` files hold the sequences, and every generated sequence must walk. When PROTOCOL.md 7.14 changes, edit the JSON in the same change.

A row or branch can carry `checks`, for a condition that depends on the history of the sequence and that the table text cannot decide: `pauseRate` (`past`), `writeCount` (`low`, `third`), `stall` (`none`, `another`, `third`), `growth` (`notCounted`, `settling`, `rejected`, `opens`, `atMaximum`), `manifestBatch` (`repeat`, `new`), `hash` (`outstanding`, `notOutstanding`), `entry` (`done`, `open`), `connectAttempt` (`runs`, `none`), `outcome` (`has`, `none`), `space` (`below`, `enough`), `lost` (`none`, `some`: entries without an outcome that a check after a storage return lost), `entryRestart` (`stale`, `applied`, `limit`), `pendingCancel` (the reason of a cancel that waits for its answer, `none` without one), `named` (`some`, `none`: an acknowledgement or rejection names a chunk that is unacknowledged on the stream of its session), `counted` (`some`, `none`: an `entryCompletionBatch`, `entryRestartRequest`, `entryEndBatch` or `entryUnavailable` has an element that counts, 7.14 names in messages) and `owedExchange` (the restart request that the first report after a start sends). `walk_ledger.py` is a facade over one class per concern, all in `ledger_*.py` and sharing the `LedgerPart` interface: `ledger_sessions` (closed sessions, so that an input of such a session is stale), `ledger_pause_rate`, `ledger_chunk_batches` (open, flushing and committing batches, the committed chunks and the check of the disposition `compare` against `write`), `ledger_write_failures`, `ledger_manifest` (entry sizes, restart counts, repeated batches and the size sum of a restart, checked against the outputs of a source change) `ledger_stream_growth` (stalls and the growth window), `ledger_resume_report` (the sender's side of a resume report: the driver's check of each page, the outstanding `hashChunk`, what the report acknowledges and confirms, and which entries the receiver has been told of) `ledger_committed_restarts` (the restart counts that the receiver has committed, against its `resumeState` pages), `ledger_committed_outcomes` (which entries have an outcome, committed or not, and the entries and chunk ranges of each report), `ledger_pending_opens` (every `openSession` waits for exactly one answer), `ledger_done_entries` (the sender's done entries, of which no chunk is started or hashed), `ledger_free_space` (the comparison with the capped need, and the `freeSpaceCheck` of a start during a pause), `ledger_commit_order` (the order in which commits are written and answered in both roles, the held and dropped ones, and the commits that a lifted storage pause repeats), `ledger_record_checks` (below), `ledger_message_names` (which entries and chunks of a message count, and the records and traces of those elements), `ledger_pause_reasons` (the order of the reasons of each side and the reason of a `transferPause`), `ledger_sender_chunks` (where each chunk is: queued, held, in progress or unacknowledged), `ledger_chunk_schedule` (which chunk `schedule` starts on which free stream), `ledger_listing` (the open listings), `ledger_restart_backoff` (the backoff of a requested restart), `ledger_retention_end` (the end of the retention time against what the committed records owe), `ledger_pending_cancel` (the reason of a pending cancel), `ledger_owed_work` (what the first report after a start owes), `ledger_digest_requests` (`computeEntryDigest` for every entry that is ready for it), `ledger_sender_waits` and `ledger_receiver_waits` (the waits of the rule 6 table of each role) and `ledger_storage_repeats` (work that a storage reason stopped is done again at the lift of that reason and not before, and the look of a resume). The ledger computes each value from the steps that came before, and `transition_walker.py` accepts only the row or branch whose `checks` equal it; a pair with no matching row and no output is accepted only for a key in `DEFAULT_CHECKS` (the pause rate). The `reliability_growth_cases.py`, `reliability_rate_cases.py`, `reliability_retention_cases.py`, `reliability_moved_cases.py` and `reliability_write_cases.py` files hold the WP-1.2e sequences, `scenario_*_cases.py` the scenarios, and `resume_journal_digest_cases.py` the journal states with digests.

## Record and message references

`first_record_cases.py` (`messages/first-record.json`) covers the first record of each side of 4.3, which `control_message_classifier.py` limits to 4,096 bytes before parsing.

`record_reference.py` checks a DataSegment or ChunkEnd in the order of PROTOCOL.md section 5: fixed limits, session, stream order, listing, entry. `classify_record` checks one record without the stream order, as on a data stream; `classify_stream` takes the stream index, because only streams 1 to 3 wait for an unlisted entry. `strict_json.py` keeps an unpaired surrogate as itself, so a name that contains one equals no name of the protocol, and `readable_transfer_identifier` in `control_message_classifier.py` applies PROTOCOL.md 6.2 rule 5 to the result of the same pass.

## Own closes of the state machines

`reliability_control_sessions.py` checks after every step of every reliability sequence the two conditions of PROTOCOL.md 7.14 rule 3: the sender has an open control session in `offering`, `resuming`, `sending`, `paused` and `cancelling`; the receiver has one in `resuming`, `receiving` and `paused`, and in `waitingForSender` has one or its `retention` timer runs. `ledger_record_checks.py` holds the rules of section 5 that the driver applies before the machine: it refuses a sequence that hands the receiver `chunkStarted` for a refused record, that does not end a refused waiting session as the next input (ascending stream index, one at a time), or that hands a waiting session a later record or a second `chunkStarted`; `ledger_manifest.py` lists an entry for the receiver only from the `commitJournal` of `manifestEntriesReceived`, and `ledger_chunk_batches.py` requires one `flushFiles` for each batch with written chunks that a stream's end closes.

## Discovery parsing and peer text references

`discovery_parsing_reference.py` is the parsing limit of PROTOCOL.md section 3 rule 8 with a small live list for `scenario_discovery_parsing_cases.py`; each scenario expectation is declared by hand and compared with the reference, which also refuses a case that would reach a limit of the live list. `peer_text_reference.py` is the cleaning of 10.1 for `peer_text_cases.py` (`text/peer-text.json`), whose expected strings are declared by hand and compared with it.

`report_check_reference.py` is the check of a resume report of PROTOCOL.md 7.3 step 10, one function per rule, for `report_check_cases.py` (`resume/report-checks.json`), which declares for each failing case the one rule that its page breaks, and for `ledger_resume_report.py`.

`tests/test_reliability_fields.py` derives from the inputs the fields that the table walk does not compare, over every sequence, with one class per concern in `tests/field_counter_checks.py` (commit and flush identifiers, timer delays), `tests/field_chunk_checks.py` (chunk records, acknowledgement batches, chunk dispositions, flushes and write rejections) and `tests/field_content_checks.py` (sessions, traces, manifest, decision, entry, pause, resume and end fields). Not compared: the mode, reason and session of `closeSession`; which chunk and stream the sender's schedule picks (only that the stream is open and idle and the chunk neither in progress nor acknowledged) and which stream the growth rule opens; the entry index of `computeEntryDigest`, `hashChunk`, `inspectSource`, `publishEntry`, `deletePartFiles` and `checkPartialEntries` and of some entry traces; the outcome of a repeated `transferEnded` record; the reason of a restart record. The walk itself also requires that every `startChunk` and `hashChunk` names a listed file entry and a chunk below its count after restarts.

## Admission and listener references

`responder_admission_reference.py` models the responder's admission after the responder check (PROTOCOL.md 4.3, section 8): 1 unknown session per fingerprint and 4 in total, a `connectionIntent` with the valid shown token admitted beyond them and not counted, the token's 120,000 ms and single use, the same token required in the `pairingRequest` of such a session, and the identity generation that closes a handshake which raced "Reset identity". `scenario_admission_script.py` drives a scenario and the reference together, so the `scenario_admission_cases.py` expectations come from the reference. The reference also holds the token-admitted session rules (pairing only, one per valid token, the binding deadline until `pairingRequest` and then the pairing timer, the responder's close at the end of the attempt), the decision deadline of an unknown device's offer (`answered_busy`), and `advance` returns the sessions that a deadline closes. `session_binding_reference.py` answers a binding message that an initiator receives before it has sent one (4.9) for `scenario_binding_cases.py`. `listener_reference.py` decides whether the listener is open and which local addresses it binds (4.6), for `scenario_listener_cases.py` and `listener_cases.py` (`qr/listener-addresses.json`, whose declared addresses must equal the reference's).

`unicode_16_0_0_simple_case_folding.json` holds the mappings of status C (common) and S (simple) of `CaseFolding.txt` from Unicode 16.0.0, as PROTOCOL.md 7.9 requires for `windowsCompatible` collisions. It is extracted by `extract_case_folding.py` and used by `name_mapping_reference.py` and by the vector files under `paths/`. The generator never calls `str.casefold` or `str.upper` for names.

- Source: https://www.unicode.org/Public/16.0.0/ucd/CaseFolding.txt
- SHA-256 of the source file: `6f1f9c588eb4a5c718d9e8f93b782685e5c7fec872cf05e8e6878053599e09bb`
- Regenerate the table: download the file, check the checksum, then `python3 tools/vector-generator/extract_case_folding.py <CaseFolding.txt> tools/vector-generator/unicode_16_0_0_simple_case_folding.json`.
- License: Unicode License V3 (SPDX `Unicode-3.0`), https://www.unicode.org/license.txt. The notice below applies to the data file and to the table derived from it.

```
UNICODE LICENSE V3

COPYRIGHT AND PERMISSION NOTICE

Copyright (c) 1991-2026 Unicode, Inc.

Permission is hereby granted, free of charge, to any person obtaining a
copy of data files and any associated documentation (the "Data Files") or
software and any associated documentation (the "Software") to deal in the
Data Files or Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, and/or sell
copies of the Data Files or Software, and to permit persons to whom the
Data Files or Software are furnished to do so, provided that either (a)
this copyright and permission notice appear with all copies of the Data
Files or Software, or (b) this copyright and permission notice appear in
associated Documentation.

THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY
KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF
THIRD PARTY RIGHTS.

IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE
BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES,
OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS,
WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION,
ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA
FILES OR SOFTWARE.

Except as contained in this notice, the name of a copyright holder shall
not be used in advertising or otherwise to promote the sale, use or other
dealings in these Data Files or Software without prior written
authorization of the copyright holder.
```
