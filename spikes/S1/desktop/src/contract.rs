use std::time::Duration;

pub const NOISE_PROTOCOL_NAME: &str = "Noise_XX_25519_ChaChaPoly_SHA256";
pub const PROLOGUE: &[u8] = b"WDT-spike-S1";
pub const MAXIMUM_NOISE_MESSAGE_BYTES: usize = 65535;
pub const BULK_MESSAGE_COUNT: usize = 1000;
pub const BULK_MESSAGE_BYTES: usize = 60000;
pub const PING_MESSAGE: &[u8] = b"ping";
pub const PONG_MESSAGE: &[u8] = b"pong";
pub const DONE_MESSAGE: &[u8] = b"done";
pub const DIGEST_BYTES: usize = 32;
pub const SOCKET_TIMEOUT: Duration = Duration::from_secs(30);
