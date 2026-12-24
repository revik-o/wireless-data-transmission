use crate::{BoundedInteger, ProtocolLimits};

pub type EntryIndex = BoundedInteger<0, { ProtocolLimits::MAXIMUM_ENTRY_INDEX }>;
pub type EntryCount = BoundedInteger<0, { ProtocolLimits::MAXIMUM_ENTRIES_PER_TRANSFER }>;
pub type ItemIndex = BoundedInteger<0, { ProtocolLimits::MAXIMUM_ITEM_INDEX }>;
pub type ItemCount = BoundedInteger<1, { ProtocolLimits::MAXIMUM_OFFER_ITEM_COUNT }>;
pub type FileItemCount = BoundedInteger<1, { ProtocolLimits::MAXIMUM_CLIPBOARD_FILE_ITEM_COUNT }>;
pub type ChunkIndex = BoundedInteger<0, { ProtocolLimits::MAXIMUM_CHUNK_INDEX }>;
pub type ChunkCount = BoundedInteger<1, { ProtocolLimits::MAXIMUM_UNSIGNED_THIRTY_TWO_BIT_INTEGER }>;
pub type RestartCount = BoundedInteger<0, { ProtocolLimits::MAXIMUM_ENTRY_RESTARTS }>;
pub type PositiveRestartCount = BoundedInteger<1, { ProtocolLimits::MAXIMUM_ENTRY_RESTARTS }>;
pub type ParallelStreamCount = BoundedInteger<1, { ProtocolLimits::MAXIMUM_PARALLEL_STREAMS }>;
pub type TransferStreamIndex = BoundedInteger<0, { ProtocolLimits::MAXIMUM_TRANSFER_STREAM_INDEX }>;
pub type ProtocolVersionNumber = BoundedInteger<1, { ProtocolLimits::MAXIMUM_PROTOCOL_VERSION }>;
pub type TcpPort = BoundedInteger<1, { ProtocolLimits::MAXIMUM_TCP_PORT }>;
pub type AnnouncementSequence = BoundedInteger<0, { ProtocolLimits::MAXIMUM_UNSIGNED_THIRTY_TWO_BIT_INTEGER }>;
pub type BatteryPercent = BoundedInteger<0, { ProtocolLimits::MAXIMUM_BATTERY_PERCENT }>;
