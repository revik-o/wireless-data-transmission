#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum RecoveryClass {
    Transient,
    NeedsUser,
    PerEntry,
    Permanent,
}
