use crate::{ChunkGeometry, ChunkIndexRangeList, EntryKind, RestartCount};

#[derive(Clone, Copy, Debug, PartialEq, Eq, bon::Builder)]
pub struct JournaledEntry {
    pub entry_kind: EntryKind,
    pub size_bytes: u64,
    pub restart_count: RestartCount,
}

impl JournaledEntry {
    pub fn chunk_count(self) -> u64 {
        match self.entry_kind {
            EntryKind::File => ChunkGeometry::chunk_count(self.size_bytes),
            EntryKind::Directory => 0,
        }
    }

    pub fn has_all_chunks_of(self, chunk_index_ranges: &ChunkIndexRangeList) -> bool {
        chunk_index_ranges
            .ranges()
            .last()
            .is_none_or(|range| range.last() < self.chunk_count())
    }
}
