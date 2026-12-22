use crate::EntryKind;

#[derive(Clone, Copy, Debug, PartialEq, Eq, bon::Builder)]
pub struct ManifestEntryView {
    pub entry_index: u32,
    pub entry_kind: EntryKind,
    pub size_bytes: u64,
}
