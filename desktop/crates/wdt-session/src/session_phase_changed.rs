use crate::SessionPhase;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct SessionPhaseChanged {
    pub phase: SessionPhase,
}
