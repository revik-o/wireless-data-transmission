use crate::{ManifestView, ProtocolError, Record, RecordDisposition, SessionKind};

struct OpenChunk {
    entry_index: u32,
    chunk_index: u32,
    received_bytes: u64,
    hasher: blake3::Hasher,
}

pub struct StreamOrderChecker {
    session_kind: SessionKind,
    manifest: ManifestView,
    open_chunk: Option<OpenChunk>,
}

impl StreamOrderChecker {
    pub fn new(session_kind: SessionKind, manifest: ManifestView) -> Self {
        Self {
            session_kind,
            manifest,
            open_chunk: None,
        }
    }

    pub fn accept(&mut self, record: &Record) -> Result<RecordDisposition, ProtocolError> {
        ProtocolError::violation_unless(record.is_allowed_on(self.session_kind))?;
        if self.manifest.check_record(record)? == RecordDisposition::WaitsForEntry {
            return Ok(RecordDisposition::WaitsForEntry);
        }
        match record {
            Record::DataSegment(segment) => {
                let open_chunk = self.open_chunk_for(segment.entry_index, segment.chunk_index)?;
                ProtocolError::violation_unless(u64::from(segment.segment_offset) == open_chunk.received_bytes)?;
                open_chunk.hasher.update(&segment.payload);
                open_chunk.received_bytes += segment.payload.len() as u64;
                Ok(RecordDisposition::Accepted)
            }
            Record::ChunkEnd(chunk_end) => {
                let open_chunk = self.open_chunk_for(chunk_end.entry_index, chunk_end.chunk_index)?;
                ProtocolError::violation_unless(u64::from(chunk_end.chunk_length) == open_chunk.received_bytes)?;
                let is_verified = open_chunk.hasher.finalize().as_bytes() == &chunk_end.blake3_digest;
                self.open_chunk = None;
                Ok(if is_verified {
                    RecordDisposition::ChunkVerified
                } else {
                    RecordDisposition::ChunkDigestMismatch
                })
            }
            Record::ControlMessage { .. } | Record::Ping | Record::Pong => Ok(RecordDisposition::Accepted),
        }
    }

    fn open_chunk_for(&mut self, entry_index: u32, chunk_index: u32) -> Result<&mut OpenChunk, ProtocolError> {
        let open_chunk = self.open_chunk.get_or_insert_with(|| OpenChunk {
            entry_index,
            chunk_index,
            received_bytes: 0,
            hasher: blake3::Hasher::new(),
        });
        ProtocolError::violation_unless(
            open_chunk.entry_index == entry_index && open_chunk.chunk_index == chunk_index,
        )?;
        Ok(open_chunk)
    }
}
