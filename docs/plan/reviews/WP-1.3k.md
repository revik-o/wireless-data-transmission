# Reviews: WP-1.3k

## Engineer report summary (wdt-rust-engineer, 2026-12-24)
- All five scope items and `UncheckedRelativePath` done; about 820 changed lines. All 29 report cases and the 10 formerly failing cases pass.
- Interface: `ResumeReportCheck::default().check_page(self, page, &journal) -> Result<ResumePageVerdict, Journal::Failure>`; verdict `Malformed`, `Continues { accepted_page, next_page_check }` or `Completes { accepted_page }`. The check is consumed, so nothing follows a rejected or last page; only the check builds `AcceptedResumePage`, from which entries with a lower restart count are removed. `SenderJournalLookup`: `listed_entry_count()`, `journaled_entry(index)`. No range is expanded, one lookup per partial entry.
- `StorageSpaceCheck::new(expected_bytes, free_bytes)` adds the reserve and caps both sides.
- Rule for the engine: after a journal read error the check is gone; end the session and never treat later pages as unchecked.
- Planted defects 48 of 48 caught. The shared vectors alone miss two real gaps: no `image` offer with 1 item and 2 entries; no case where an entry with a lower restart count still counts for the page order (both covered by Rust unit tests).
- 676 workspace tests, clippy, fmt, cargo deny, fuzz build, 62 s of `control_message_decoder` without findings, style gate pass.
- Not done: `savedRelativePath` keeps its type.
- Orchestrator rerun: 676 workspace tests passed, 0 failed, 0 ignored; clippy, fmt, cargo deny, style gate clean.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES (tests only: B1, B2; no full re-review, show the new tests failing on the named defects)
No wrong behavior: own oracle on 400,000 random reports of up to 4 pages and 300,000 random paths, no difference, at most one lookup per partial entry. Own planted defects 27 of 42 caught; 13 survivors change a result.

Blocking, a case for each (paths in `desktop/crates/wdt-protocol/`):
- B1 every `malformedMessage` case has at most one partial entry per page with at most one chunk range:
  - B1a `journaled_entry.rs:21` `last()` to `first()`: `[[0,0],[5,1073741823]]` on a one-chunk file is accepted (the hash flood D-84 stops)
  - B1b `resume_report_check.rs:96`: a bad partial entry (higher count, or range past the end) after a good one on the same page
  - B1c `:88`: an unknown entry with `restartCount` 0 is skipped instead of refused
  - B1d `:33`: `manifestEntryCount` grows on page 2 (only 6 to 5 is tested)
  - B1e `resume_state.rs:36`: a partial entry inside a failed range
  - B1f `:47`: three partial entries, the last out of order
  - B1g `:58`: a later partial entry with ranges at or above the count
- B2 `transfer_offer.rs:46,50,59`: 10,000 items (100 listed) with 9,999 and 10,000 entries; `image` with two items and 1 entry; `image` with a folder and 1 entry

Non-blocking:
- N1 `index_range_list.rs:31`, `resume_state.rs:32-41`: `intersects` and `contains` are quadratic and run in decoding and again at `resume_report_check.rs:22`. Worst page 4.5 ms and 4.0 ms in release; a hostile report over 10,000,000 entries about 10 s of CPU (computed). One linear merge fixes it, before Kotlin copies the shape.
- N2 duties of the engine with an accepted page: entries with a journaled `entryOutcomeReceived` pass through unmarked, the machine keeps the known outcome; `transferIdentifier` is compared by the session binding (4.9); only the engine decides when a new check starts.
- N3 Kotlin has no move: the same sealed verdict, but a check object that refuses a second call, also after a journal exception.
- N4 `unchecked_relative_path.rs`: add a multi-byte path over 4,096 bytes and `" a "`. By 7.8 `b\..` and `C:` are valid components, so on Windows the store takes only names mapped by 7.9.
- N5 `savedRelativePath`: a display-only type, or keep the path of the store separate.
- N6 no case for 33 ranges in one acknowledgement; a journal count error is swallowed when the page has no partial entries.
- N7 `check_page` is 46 lines, move `fits_the_report` out; `resume_report_vectors.rs:149` asserts the exact page count.
- N8 `StorageSpaceCheck::new` takes two `u64` that can be swapped unnoticed.

## wdt-security-reviewer (opus), round 1: APPROVE
D-84 closes S1, S2, S5, S6 and Q1 to Q3 of WP-1.4a3. Hostile pages verified: repeated page, empty later page, changed count, range past the file, higher restart count are all `Malformed`.
- N1 rated higher: the cost is already in decoding, so any peer with an open session can send such bodies; about 15 MB/s fills one core. Fixed in this round. Kotlin sorts and searches already (`ResumeState.kt`) and must not copy the Rust shape.
- T1 (computed): "about 16 bytes per element" holds only for ranges; a `PartialEntry` is 40 bytes plus 16 per range plus one allocation. 10,000,000 with one range each take 560 MB or more; the 24 MiB budget is passed near 450,000 entries, not 800,000. Correct the text; the engine keeps the report in the journal or in plain number arrays. (FU-103)
- T2 (inferred), 7.13 step 2 and section 8: a restart reconnects with no backoff, and the receiver can request three for each entry: 10,000 entries allow 30,000 immediate reconnects, each with a full report. Allow one immediate reconnect, then the normal backoff until a session has been stable for 60 s. (FU-103)
- T3: the input of the state machine takes `AcceptedResumePage`, never `ResumeState`; exactly one check per `transferResumeRequest` sent. (WP-1.6)
- T4, N4 rated higher: `C:\Windows\x`, `..\..\x` and `\\server\share` each are one valid component; on Windows a join leaves the save folder. The WP that writes the 7.9 mapping needs a type that only the mapping can build, and the destination store accepts only that type.
- `savedRelativePath`: low risk; display-only type in Kotlin in WP-1.4a4.
- Log the kind of a verdict, not the verdict: a full page prints thousands of ranges.

## Fix round 1 (engineer, 2026-12-24)
- B1, B2, N1, N4 to N8 done. The shared cases of WP-1.2n cover B1 and B2; two unit tests for what they cannot show.
- N1 measured in release on the worst page (65,504 bytes): decoding 4.71 ms to 0.49 ms, check 4.25 ms to 100 ns. New comparison against the old one: 1,000,000 random pairs and 119,797,314 lookups, 0 differences.
- `check_page` no longer reruns the message rules and relies on a decoded page.
- Planted defects 71 of 71 caught. 671 workspace tests (repeated unit tests removed), clippy, fmt, cargo deny, fuzz build and 62 s, style gate pass; rerun by the orchestrator except fuzzing.

## wdt-code-reviewer (opus), round 2: REQUEST_CHANGES (one test case, B3; no further review, show it failing)
WP-1.2n is correct: all 19 expected values right, each invalid case breaks one rule. N1 is correct: own oracle on 400,000 reports, no difference; worst decode 0.8 to 1.1 ms (was 4.5 ms). All 13 earlier survivors fail now; 57 of 59 in total. N5, N7, N8 done.
- B3 (blocking) `resume_state.rs:55-56`: `list.ranges().last()` to `first()`, or `range.last()` to `range.first()`, passes every test. `[[0,0],[2,5]]` with `manifestEntryCount` 5 is then accepted. Add it as completed and as failed ranges, as shared cases.
- Undecoded page (non-blocking, not reachable from the network today): `check_page` accepts a hand-built page that breaks the rules of its own message. Put `page.check_cross_field_rules()` back at the start of `check_page`, with its removed test; 3.9 microseconds on the worst page. Orchestrator: accepted, this replaces "the rules do not run twice" of Amendment 1.

## Fix round 2 (2026-12-24), WP approved
The message rules are checked again at the start of `check_page`; without the call the restored test fails. Both B3 defects fail the new shared cases (`resumeState` 27 to 29, Rust pin 406). Orchestrator rerun: 672 workspace tests passed, 0 failed, 0 ignored; clippy, fmt, cargo deny, style gate and vector check clean.
