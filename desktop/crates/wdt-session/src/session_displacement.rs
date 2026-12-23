#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum SessionDisplacement {
    Superseded,
    DuplicateSession,
}
