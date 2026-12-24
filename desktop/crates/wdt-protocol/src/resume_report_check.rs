use std::cmp::Ordering;

use crate::{AcceptedResumePage, CrossFieldRules, PartialEntry, ResumePageVerdict, ResumeState, SenderJournalLookup};

#[derive(Debug, Default, PartialEq, Eq)]
pub struct ResumeReportCheck {
    previous_pages: Option<PreviousPages>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct PreviousPages {
    manifest_entry_count: u64,
    highest_entry_index: u64,
}

impl ResumeReportCheck {
    pub fn check_page<Journal: SenderJournalLookup>(
        self,
        mut page: ResumeState,
        journal: &Journal,
    ) -> Result<ResumePageVerdict, Journal::Failure> {
        if page.check_cross_field_rules().is_err() {
            return Ok(ResumePageVerdict::Malformed);
        }
        let entry_index_span = entry_index_span(&page);
        if !self.fits_the_report(&page, entry_index_span, journal)? {
            return Ok(ResumePageVerdict::Malformed);
        }
        let reported_partial_entries = std::mem::take(&mut page.partial_entries);
        let Some(partial_entries) = partial_entries_of_current_content(reported_partial_entries, journal)? else {
            return Ok(ResumePageVerdict::Malformed);
        };
        page.partial_entries = partial_entries;
        let manifest_entry_count = page.manifest_entry_count.get();
        let next_page_check =
            entry_index_span
                .filter(|_| !page.resume_state_complete)
                .map(|(_, highest_entry_index)| Self {
                    previous_pages: Some(PreviousPages {
                        manifest_entry_count,
                        highest_entry_index,
                    }),
                });
        let accepted_page = AcceptedResumePage(page);
        Ok(match next_page_check {
            Some(next_page_check) => ResumePageVerdict::Continues {
                accepted_page,
                next_page_check,
            },
            None => ResumePageVerdict::Completes { accepted_page },
        })
    }

    fn fits_the_report<Journal: SenderJournalLookup>(
        &self,
        page: &ResumeState,
        entry_index_span: Option<(u64, u64)>,
        journal: &Journal,
    ) -> Result<bool, Journal::Failure> {
        let manifest_entry_count = page.manifest_entry_count.get();
        Ok(match self.previous_pages {
            None => {
                (entry_index_span.is_some() || page.resume_state_complete)
                    && manifest_entry_count <= journal.listed_entry_count()?
            }
            Some(previous) => {
                manifest_entry_count == previous.manifest_entry_count
                    && entry_index_span.is_some_and(|(lowest, _)| lowest > previous.highest_entry_index)
            }
        })
    }
}

fn entry_index_span(page: &ResumeState) -> Option<(u64, u64)> {
    let range_lists = [&page.completed_entry_index_ranges, &page.failed_entry_index_ranges];
    let lowest = range_lists
        .iter()
        .filter_map(|list| list.ranges().first())
        .map(|range| range.first())
        .chain(page.partial_entries.first().map(|entry| entry.entry_index.get()))
        .min()?;
    let highest = range_lists
        .iter()
        .filter_map(|list| list.ranges().last())
        .map(|range| range.last())
        .chain(page.partial_entries.last().map(|entry| entry.entry_index.get()))
        .max()?;
    Some((lowest, highest))
}

fn partial_entries_of_current_content<Journal: SenderJournalLookup>(
    reported_partial_entries: Vec<PartialEntry>,
    journal: &Journal,
) -> Result<Option<Vec<PartialEntry>>, Journal::Failure> {
    let mut current_partial_entries = Vec::with_capacity(reported_partial_entries.len());
    for partial_entry in reported_partial_entries {
        let Some(journaled_entry) = journal.journaled_entry(partial_entry.entry_index)? else {
            return Ok(None);
        };
        match partial_entry.restart_count.cmp(&journaled_entry.restart_count) {
            Ordering::Less => {}
            Ordering::Equal if journaled_entry.has_all_chunks_of(&partial_entry.verified_chunk_index_ranges) => {
                current_partial_entries.push(partial_entry);
            }
            Ordering::Equal | Ordering::Greater => return Ok(None),
        }
    }
    Ok(Some(current_partial_entries))
}

#[cfg(test)]
mod tests {
    use std::cell::Cell;

    use serde_json::{Value, json};

    use super::ResumeReportCheck;
    use crate::{
        EntryCount, EntryIndex, EntryKind, JournaledEntry, RestartCount, ResumePageVerdict, ResumeState,
        SenderJournalLookup,
    };

    const LISTED_ENTRY_COUNT: u64 = 10_000_000;

    #[derive(Debug, PartialEq, Eq)]
    struct UnreadableJournal;

    #[derive(Default)]
    struct OneByteFiles {
        entry_lookups: Cell<u64>,
        count_is_unreadable: bool,
        entries_are_unreadable: bool,
    }

    impl SenderJournalLookup for OneByteFiles {
        type Failure = UnreadableJournal;

        fn listed_entry_count(&self) -> Result<u64, UnreadableJournal> {
            (!self.count_is_unreadable)
                .then_some(LISTED_ENTRY_COUNT)
                .ok_or(UnreadableJournal)
        }

        fn journaled_entry(&self, entry_index: EntryIndex) -> Result<Option<JournaledEntry>, UnreadableJournal> {
            self.entry_lookups.set(self.entry_lookups.get() + 1);
            if self.entries_are_unreadable {
                return Err(UnreadableJournal);
            }
            let entry = JournaledEntry::builder()
                .entry_kind(EntryKind::File)
                .size_bytes(1)
                .restart_count(RestartCount::new(1).unwrap())
                .build();
            Ok((entry_index.get() < LISTED_ENTRY_COUNT).then_some(entry))
        }
    }

    fn page(completed: &Value, partial_entries: &Value, is_complete: bool) -> ResumeState {
        serde_json::from_value(json!({
            "transferIdentifier": "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b",
            "manifestEntryCount": LISTED_ENTRY_COUNT,
            "completedEntryIndexRanges": completed,
            "failedEntryIndexRanges": [],
            "partialEntries": partial_entries,
            "resumeStateComplete": is_complete,
        }))
        .unwrap()
    }

    fn partial(entry_index: u64, restart_count: u64, ranges: &Value) -> Value {
        json!({"entryIndex": entry_index, "restartCount": restart_count, "verifiedChunkIndexRanges": ranges})
    }

    #[test]
    fn a_chunk_range_over_every_index_of_a_one_byte_file_is_malformed_after_one_lookup() {
        let journal = OneByteFiles::default();
        let hostile = page(&json!([]), &json!([partial(0, 1, &json!([[0, 1_073_741_823]]))]), true);

        let verdict = ResumeReportCheck::default().check_page(hostile, &journal);

        assert_eq!(verdict, Ok(ResumePageVerdict::Malformed));
        assert_eq!(journal.entry_lookups.get(), 1);
    }

    #[test]
    fn entry_ranges_are_judged_and_handed_on_without_being_expanded() {
        let journal = OneByteFiles::default();
        let every_entry = page(&json!([[0, LISTED_ENTRY_COUNT - 1]]), &json!([]), true);

        let verdict = ResumeReportCheck::default().check_page(every_entry.clone(), &journal);

        let Ok(ResumePageVerdict::Completes { accepted_page }) = verdict else {
            panic!("{verdict:?}");
        };
        assert_eq!(accepted_page.resume_state(), &every_entry);
        assert_eq!(journal.entry_lookups.get(), 0);
    }

    #[test]
    fn a_page_that_breaks_a_rule_of_its_own_message_is_malformed_here_too() {
        let mut overlapping = page(&json!([[0, 1]]), &json!([]), true);
        overlapping.failed_entry_index_ranges = page(&json!([[1, 2]]), &json!([]), true).completed_entry_index_ranges;
        let unordered_partial_entries = json!([
            partial(5, 1, &json!([])),
            partial(2, 1, &json!([])),
            partial(5, 1, &json!([]))
        ]);
        let unordered = page(&json!([]), &unordered_partial_entries, true);
        let mut above_the_count = page(&json!([[0, 0], [2, 5]]), &json!([]), true);
        above_the_count.manifest_entry_count = EntryCount::new(5).unwrap();

        let verdicts = [overlapping, unordered, above_the_count]
            .map(|built_by_hand| ResumeReportCheck::default().check_page(built_by_hand, &OneByteFiles::default()));

        assert_eq!(
            verdicts,
            [
                Ok(ResumePageVerdict::Malformed),
                Ok(ResumePageVerdict::Malformed),
                Ok(ResumePageVerdict::Malformed)
            ]
        );
    }

    #[test]
    fn a_journal_that_cannot_be_read_is_a_failure_and_no_verdict() {
        let unreadable_count = || OneByteFiles {
            count_is_unreadable: true,
            ..OneByteFiles::default()
        };
        let unreadable_entries = OneByteFiles {
            entries_are_unreadable: true,
            ..OneByteFiles::default()
        };
        let one_partial_entry = json!([partial(0, 1, &json!([[0, 0]]))]);
        for (journal, partial_entries) in [
            (unreadable_count(), &one_partial_entry),
            (unreadable_count(), &json!([])),
            (unreadable_entries, &one_partial_entry),
        ] {
            let reported = page(&json!([]), partial_entries, true);

            let verdict = ResumeReportCheck::default().check_page(reported, &journal);

            assert_eq!(verdict, Err(UnreadableJournal), "{partial_entries}");
        }
    }
}
