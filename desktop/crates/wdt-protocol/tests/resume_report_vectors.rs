#[cfg(test)]
#[path = "support/vector_loader.rs"]
mod vector_loader;

#[cfg(test)]
#[path = "support/vector_mismatches.rs"]
mod vector_mismatches;

#[cfg(test)]
mod resume_report_vectors {
    use std::convert::Infallible;

    use crate::vector_loader::{read_cases, text_of};
    use crate::vector_mismatches::VectorMismatches;
    use serde_json::{Value, json};
    use wdt_protocol::{
        ControlMessage, EntryIndex, EntryKind, JournaledEntry, RestartCount, ResumePageVerdict, ResumeReportCheck,
        ResumeState, SenderJournalLookup,
    };

    struct VectorJournal(Vec<JournaledEntry>);

    impl SenderJournalLookup for VectorJournal {
        type Failure = Infallible;

        fn listed_entry_count(&self) -> Result<u64, Infallible> {
            Ok(self.0.len() as u64)
        }

        fn journaled_entry(&self, entry_index: EntryIndex) -> Result<Option<JournaledEntry>, Infallible> {
            let position = usize::try_from(entry_index.get()).unwrap();
            Ok(self.0.get(position).copied())
        }
    }

    fn journal_of(case: &Value) -> VectorJournal {
        let entries = case["journal"]["entries"].as_array().unwrap();
        VectorJournal(
            entries
                .iter()
                .enumerate()
                .map(|(position, entry)| {
                    assert_eq!(entry["entryIndex"].as_u64(), Some(position as u64));
                    let entry_kind = match text_of(entry, "entryKind") {
                        "directory" => EntryKind::Directory,
                        "file" => EntryKind::File,
                        other => panic!("unknown entry kind {other}"),
                    };
                    JournaledEntry::builder()
                        .entry_kind(entry_kind)
                        .size_bytes(entry["sizeBytes"].as_u64().unwrap())
                        .restart_count(RestartCount::new(entry["restartCount"].as_u64().unwrap()).unwrap())
                        .build()
                })
                .collect(),
        )
    }

    fn decoded_page(page: &Value) -> ResumeState {
        match ControlMessage::decode(page.to_string().as_bytes()) {
            Ok(ControlMessage::ResumeState(resume_state)) => resume_state,
            other => panic!("not a valid resumeState page: {other:?}"),
        }
    }

    fn expected_hand_on(case: &Value, page: &Value) -> Value {
        let mut handed_on = page.clone();
        handed_on.as_object_mut().unwrap().remove("type");
        handed_on["partialEntries"].as_array_mut().unwrap().retain(|partial| {
            let position = usize::try_from(partial["entryIndex"].as_u64().unwrap()).unwrap();
            partial["restartCount"] == case["journal"]["entries"][position]["restartCount"]
        });
        handed_on
    }

    fn check_case(case: &Value, mismatches: &mut VectorMismatches) {
        let subject = text_of(case, "name");
        let journal = journal_of(case);
        let pages = case["pages"].as_array().unwrap();
        let mut report_check = Some(ResumeReportCheck::default());
        let mut malformed_page_index = None;
        for (page_index, page) in pages.iter().enumerate() {
            let check = report_check
                .take()
                .unwrap_or_else(|| panic!("{subject}: no check is left for page {page_index}"));
            let accepted_page = match check.check_page(decoded_page(page), &journal) {
                Ok(ResumePageVerdict::Malformed) => {
                    malformed_page_index = Some(page_index as u64);
                    break;
                }
                Ok(ResumePageVerdict::Continues {
                    accepted_page,
                    next_page_check,
                }) => {
                    report_check = Some(next_page_check);
                    accepted_page
                }
                Ok(ResumePageVerdict::Completes { accepted_page }) => accepted_page,
            };
            mismatches.compare(
                &format!("{subject}: page {page_index} hands on"),
                &expected_hand_on(case, page),
                &serde_json::to_value(accepted_page.resume_state()).unwrap(),
            );
            mismatches.compare(
                &format!("{subject}: page {page_index} is followed by another"),
                &(page_index + 1 < pages.len()),
                &report_check.is_some(),
            );
        }
        let expected = match text_of(case, "expected") {
            "accepted" => json!({"expected": "accepted", "malformedPageIndex": null}),
            other => json!({"expected": other, "malformedPageIndex": case["malformedPageIndex"]}),
        };
        let verdict = if malformed_page_index.is_some() {
            "malformedMessage"
        } else {
            "accepted"
        };
        mismatches.compare(
            subject,
            &expected,
            &json!({"expected": verdict, "malformedPageIndex": malformed_page_index}),
        );
    }

    #[test]
    fn every_report_check_vector_passes() {
        let cases = read_cases("resume/report-checks.json");
        let mut mismatches = VectorMismatches::default();
        for case in &cases {
            check_case(case, &mut mismatches);
        }
        mismatches.assert_none();
        assert_eq!(cases.len(), 36);
    }

    #[test]
    fn every_page_that_a_receiver_vector_expects_is_a_valid_message() {
        let mut checked_pages = 0;
        for relative_path in ["resume/states.json", "resume/journal-digests.json"] {
            for case in read_cases(relative_path) {
                for page in case["expectedPages"].as_array().unwrap() {
                    decoded_page(page);
                    checked_pages += 1;
                }
            }
        }
        assert_eq!(checked_pages, 30);
    }
}
