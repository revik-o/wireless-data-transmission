#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RecordDisposition {
    Accepted,
    WaitsForEntry,
    ChunkVerified,
    ChunkDigestMismatch,
}
