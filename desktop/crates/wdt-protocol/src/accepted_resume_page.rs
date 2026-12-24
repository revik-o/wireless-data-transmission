use crate::ResumeState;

#[derive(Debug, PartialEq, Eq)]
pub struct AcceptedResumePage(pub(crate) ResumeState);

impl AcceptedResumePage {
    pub fn resume_state(&self) -> &ResumeState {
        &self.0
    }
}
