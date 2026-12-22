use crate::{ChunkGeometry, EntryKind, ManifestEntryView, ProtocolError, Record, RecordDisposition};

#[derive(Clone, Debug, PartialEq, Eq, bon::Builder)]
pub struct ManifestView {
    pub entries: Vec<ManifestEntryView>,
    #[builder(default)]
    pub is_complete: bool,
}

impl ManifestView {
    pub fn check_record(&self, record: &Record) -> Result<RecordDisposition, ProtocolError> {
        let (entry_index, chunk_index) = match record {
            Record::DataSegment(segment) => (segment.entry_index, segment.chunk_index),
            Record::ChunkEnd(chunk_end) => (chunk_end.entry_index, chunk_end.chunk_index),
            _ => return Ok(RecordDisposition::Accepted),
        };
        let Some(entry) = self.entry(entry_index) else {
            ProtocolError::violation_unless(!self.is_complete)?;
            return Ok(RecordDisposition::WaitsForEntry);
        };
        ProtocolError::violation_unless(
            entry.entry_kind == EntryKind::File
                && u64::from(chunk_index) < ChunkGeometry::chunk_count(entry.size_bytes),
        )?;
        let chunk_length = ChunkGeometry::chunk_length(entry.size_bytes, u64::from(chunk_index));
        let fits_chunk = match record {
            Record::DataSegment(segment) => {
                u64::from(segment.segment_offset) + segment.payload.len() as u64 <= chunk_length
            }
            Record::ChunkEnd(chunk_end) => u64::from(chunk_end.chunk_length) == chunk_length,
            _ => true,
        };
        ProtocolError::violation_unless(fits_chunk)?;
        Ok(RecordDisposition::Accepted)
    }

    fn entry(&self, entry_index: u32) -> Option<&ManifestEntryView> {
        let position = usize::try_from(entry_index).ok()?;
        self.entries
            .get(position)
            .filter(|entry| entry.entry_index == entry_index)
    }
}
