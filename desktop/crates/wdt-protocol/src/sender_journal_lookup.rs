use crate::{EntryIndex, JournaledEntry};

pub trait SenderJournalLookup {
    type Failure;

    fn listed_entry_count(&self) -> Result<u64, Self::Failure>;

    fn journaled_entry(&self, entry_index: EntryIndex) -> Result<Option<JournaledEntry>, Self::Failure>;
}
