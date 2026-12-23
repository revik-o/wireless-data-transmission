# Reviews: WP-1.2l

## Engineer report summary (wdt-test-engineer, 2026-12-24)
- Vector files 204 to 209, cases 1,698 to 1,790. New: `messages/first-record.json`, `text/peer-text.json`, three `reliability/` cases. Findings 1 to 4 of the WP-1.2k review addressed.
- Outside the brief: two older reliability vectors expected messages on the closed `control-1` instead of `control-2`; corrected (`receiver-new-control-session-supersedes-the-old-one`, `sender-old-entry-chunks-and-acknowledgements-on-a-superseded-session-are-ignored`).
- Rule 3 ran on 2,143 steps, no violation. 202 planted defects caught, 22 of them only by unit tests.
- Limits: most D-82 driver rules cannot make a vector fail, so the engines need their own driver tests. 154 of 675 output field mutations in the five new or changed reliability cases are not rejected (journal record contents, commit identifiers, batch timer delays, dispositions).
- Expected failures: Rust 10 mismatches, all in `first-record.json`; Kotlin `VectorCopySelfCheckTest` has no loader for the folder `text`, and the Kotlin file list does not include `first-record.json` yet.
- Open for WP-1.10: the parsing limit scenarios need a harness that loses no datagram in a burst of 535 and advances the clock only after the device handled them.
- The engineer staged one deletion with `git rm` against the no git writes rule; content is as briefed.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES
Independent recomputation without differences: 23 first-record, 59 peer text, 7 parsing scenarios; all 265 `sendControlMessage` outputs go to an open session; transition table lines verbatim. The two corrections from control-1 to control-2 are right.

Blocking:
- V1 `reliability/sender-old-entry-chunks-and-acknowledgements-on-a-superseded-session-are-ignored.json`, step 14 (`tools/vector-generator/reliability_moved_cases.py:62`): expects `startChunk` of entry 0, chunk 1, but step 8 restarted the entry with `sizeBytes` 5000, so it has one chunk and chunk 0 already started in step 13. Only `startTimer` `streamProgress1` is right. Older than this WP. Remove the output; add a generator check that every `startChunk` and `hashChunk` names a listed file entry and a chunk below its count after restarts, with a planted defect.

Non-blocking (V2 and V3 in the same round):
- V2 the uncompared fields matter for WP-1.6 and WP-1.7. The reviewer recomputed them in all 138 files, no other wrong value. Add five derivations in `tests/test_reliability_fields.py`: the two counters, delay by timer name, chunk records from `chunkVerified` and `chunkSent`, acknowledgement equals batch, disposition from the row 26 conditions. Prototypes: `inv.py`, `recv.py`, `snd.py` in `~/.cache/wdt-wp12l/code-review`.
- V3 `receiver-storage-that-fails-every-flush-pauses-at-the-third-failed-flush` step 19 (`reliability_write_cases.py:35`): `chunkVerified` has length 2048 for the 4096 byte entry 1. Pass 4096; the trace `byteCount` follows.
- V4 `peer_text_cases.py`: the several-lines cases lack U+2060, U+2065, U+206A, U+206F and most outside neighbours.
- V5 `first_record_cases.py`: no first record of an unknown `type` (`protocolViolation`, not `unsupportedMessageType`). Discovery: no datagram with the own fingerprint, which counts because rule 5 comes after parsing.
- V6 `CONSUMED_BEFORE_THE_SESSION` is defined in two case modules.

For wdt-architect:
- A1 section 3 rule 8: the per-address figure counts each datagram twice (multicast and broadcast), the total once. Counted alike, 256 peers give 1,024, above 512.
- A2 4.3: a malformed first `error` is `internalError`, yet the attempt ends "with the code it read"; for a readable `untrustedPeer` with a lexical fault these differ. The vector uses `internalError`.
- A3 10.1: U+180E, U+180B to U+180D and U+FFF9 to U+FFFB are neither removed nor in the step 4 list, so a name of only U+180E counts as visible.
Not recomputed: growth windows, pause reason sets, `transferEnded` details, entry digests.

## wdt-architect on A1 to A3 (2026-12-24, same revision label)
- A1 limits stay at 16 per address and 512 in total; a sender sends announcements, queries and goodbyes to both the group and the broadcast address. 256 devices reach 512 only if all announce in one second; the rest is dropped and a missed device appears 3 or 10 s later. WP-1.5 measures the cost on API 19.
- A2 a malformed first `error` always ends the attempt with `internalError`. The vector is right.
- A3 final character lists in PROTOCOL.md 10.1, checked against Unicode 17.0.
- `peer-text.json`: U+E01F0 alone becomes "nothing to see", its visible neighbour is U+E1000; add U+180E alone, the ends and outside neighbours of every new range, each visible sign alone.

## Engineer fix round 1 (2026-12-24)
- V1 to V6 fixed; the new chunk check refused the wrong case before the fix. 675 of 675 earlier field mutations are now rejected; over all 138 sequences 472 of 22,341 are accepted. No further wrong value found.
- Still uncompared: `closeSession` mode, reason and session; chunk and stream scheduling and growth windows; some entry indexes; repeated `transferEnded` outcome; restart record reason.
- 209 files, 1,835 cases, 279 generator tests. Expected failures: Rust 12 mismatches in `first-record.json`, Kotlin `VectorCopySelfCheckTest`.
- `setup.identity` is a new member of the scenario format; the WP-1.10 harness must install it.

## wdt-code-reviewer (opus), round 2: APPROVE
V1 and V3 right, the new check refuses the original error. 101 peer text cases recomputed from the text of 10.1, 0 differences; no invisible Unicode 17.0 character is uncovered. All 65 `closeSession` outputs right. Not fully recomputed: growth windows and the choice of stream for `startChunk`.
