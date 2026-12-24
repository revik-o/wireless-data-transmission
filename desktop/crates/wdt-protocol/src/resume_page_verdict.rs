use crate::{AcceptedResumePage, ResumeReportCheck};

#[derive(Debug, PartialEq, Eq)]
pub enum ResumePageVerdict {
    Malformed,
    Continues {
        accepted_page: AcceptedResumePage,
        next_page_check: ResumeReportCheck,
    },
    Completes {
        accepted_page: AcceptedResumePage,
    },
}
