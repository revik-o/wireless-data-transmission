use std::time::Duration;

pub const RESUMABLE_FLAG: u32 = 0x100;
pub const FLUSH_MODE_MASK: u32 = 0xFF;
pub const RESUME_POSITION_BYTES: usize = 8;
pub const RECONNECT_INITIAL_DELAY: Duration = Duration::from_millis(200);
pub const RECONNECT_MAXIMUM_DELAY: Duration = Duration::from_secs(2);
pub const RESUME_WINDOW: Duration = Duration::from_secs(120);
pub const ACCEPT_POLL_WINDOW: Duration = Duration::from_millis(100);

pub const NOISE_PROTOCOL_NAME: &str = "Noise_XX_25519_ChaChaPoly_SHA256";
pub const PROLOGUE: &[u8] = b"WDT-spike-S3";
pub const MAXIMUM_NOISE_MESSAGE_BYTES: usize = 65535;
pub const TRANSPORT_TAG_BYTES: usize = 16;
pub const MAXIMUM_PLAINTEXT_BYTES: usize = MAXIMUM_NOISE_MESSAGE_BYTES - TRANSPORT_TAG_BYTES;
pub const SESSION_HEADER_BYTES: usize = 24;
pub const CHUNK_HEADER_BYTES: usize = 12;
pub const ACKNOWLEDGEMENT_BYTES: usize = 8;
pub const DIGEST_BYTES: usize = 32;
pub const MAXIMUM_UNACKNOWLEDGED_BATCHES: u64 = 2;
pub const PAYLOAD_MULTIPLIER: u64 = 31;
pub const PAYLOAD_OFFSET: u64 = 7;
pub const PAYLOAD_MODULUS: u64 = 251;
pub const MAXIMUM_CHUNK_BYTES: u32 = 64 * 1024 * 1024;
pub const MAXIMUM_STREAM_COUNT: u16 = 64;
pub const BYTES_PER_MEBIBYTE: u64 = 1024 * 1024;
pub const SOCKET_TIMEOUT: Duration = Duration::from_secs(60);
pub const CONNECT_TIMEOUT: Duration = Duration::from_secs(5);
pub const ACCEPT_POLL_INTERVAL: Duration = Duration::from_millis(2);
