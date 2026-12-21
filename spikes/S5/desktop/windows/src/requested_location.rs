use std::path::PathBuf;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RejectionReason {
    NameCouldNotBeRead,
    NotLocal,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RejectedLocation {
    displayed_text: String,
    reason: RejectionReason,
}

impl RejectedLocation {
    pub fn new(displayed_text: impl Into<String>, reason: RejectionReason) -> Self {
        Self {
            displayed_text: displayed_text.into(),
            reason,
        }
    }

    pub fn displayed_text(&self) -> &str {
        &self.displayed_text
    }

    pub fn reason(&self) -> RejectionReason {
        self.reason
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum RequestedLocation {
    Path(PathBuf),
    Rejected(RejectedLocation),
}
