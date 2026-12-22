use thiserror::Error;

#[derive(Debug, Error)]
pub enum SpikeError {
    #[error("input or output failure: {0}")]
    InputOutput(#[from] std::io::Error),
    #[error("storage failure: {0}")]
    Storage(std::io::Error),
    #[error("noise failure: {0}")]
    Noise(#[from] snow::Error),
    #[error("report serialization failure: {0}")]
    ReportSerialization(#[from] serde_json::Error),
    #[error("frame of {length} bytes exceeds the maximum of {maximum} bytes")]
    FrameTooLarge { length: usize, maximum: usize },
    #[error("handshake message carried a payload of {length} bytes but payloads must be empty")]
    UnexpectedHandshakePayload { length: usize },
    #[error("{description} has {received_length} bytes instead of {expected_length}")]
    UnexpectedMessageLength {
        description: &'static str,
        received_length: usize,
        expected_length: usize,
    },
    #[error("invalid session header: {reason}")]
    InvalidSessionHeader { reason: &'static str },
    #[error("stream {stream_index} announced a session header that differs from the first stream")]
    InconsistentSessionHeader { stream_index: u16 },
    #[error("stream {stream_index} was announced twice or is out of range")]
    InvalidStreamIndex { stream_index: u16 },
    #[error(
        "expected chunk {expected_index} of {expected_length} bytes but received a header for chunk {received_index} of {received_length} bytes"
    )]
    UnexpectedChunkHeader {
        expected_index: u64,
        expected_length: u32,
        received_index: u64,
        received_length: u32,
    },
    #[error("chunk {chunk_index} carried more bytes than its announced length")]
    ChunkOverrun { chunk_index: u64 },
    #[error("chunk {chunk_index} contained an empty segment")]
    EmptyChunkSegment { chunk_index: u64 },
    #[error("acknowledged chunk {received_index} but expected {expected_index}")]
    AcknowledgementMismatch {
        expected_index: u64,
        received_index: u64,
    },
    #[error("output file has {actual_bytes} bytes instead of {expected_bytes}")]
    OutputFileLength {
        expected_bytes: u64,
        actual_bytes: u64,
    },
    #[error("digest returned by the receiver does not match the digest of the data sent")]
    DigestMismatch,
    #[error("no connection arrived within the accept deadline")]
    AcceptDeadlineElapsed,
    #[error("address {address} did not resolve")]
    UnresolvedAddress { address: String },
    #[error("the completion mark was read before every stream finished")]
    StreamsNotFinished,
    #[error("a stream thread panicked")]
    StreamThreadPanicked,
    #[error("unreadable process statistics")]
    UnreadableProcessStatistics,
    #[error("the peer reported resume position {position} but the stream has {chunk_count} chunks")]
    InvalidResumePosition { position: u64, chunk_count: u64 },
    #[error("the connection was not restored before the resume window elapsed")]
    ResumeWindowElapsed,
}

impl SpikeError {
    pub fn trace_code(&self) -> &'static str {
        match self {
            SpikeError::InputOutput(_) => "connectionLost",
            SpikeError::Storage(_) => "storageFailure",
            SpikeError::DigestMismatch => "digestMismatch",
            SpikeError::ResumeWindowElapsed | SpikeError::AcceptDeadlineElapsed => {
                "peerNotReachable"
            }
            _ => "protocolViolation",
        }
    }

    pub fn is_connection_loss(&self) -> bool {
        matches!(self, SpikeError::InputOutput(_))
    }
}
