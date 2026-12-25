use std::time::Duration;

pub struct ProtocolTimeouts;

impl ProtocolTimeouts {
    pub const HANDSHAKE_PHASE: Duration = Duration::from_secs(10);
    pub const HANDSHAKE_FRAME: Duration = Duration::from_secs(5);
    pub const UNKNOWN_DEVICE_BINDING: Duration = Duration::from_secs(10);
    pub const PAIRING_TOKEN: Duration = Duration::from_secs(120);
    pub const PAIRING_ATTEMPT: Duration = Duration::from_secs(120);
    pub const PING_INTERVAL_DURING_TRANSFER: Duration = Duration::from_secs(15);
    pub const PING_INTERVAL_WHEN_IDLE: Duration = Duration::from_secs(30);
    pub const SILENCE_DURING_TRANSFER: Duration = Duration::from_secs(60);
    pub const SILENCE_WHEN_IDLE: Duration = Duration::from_secs(120);
    pub const WRITE_STALL: Duration = Duration::from_secs(60);
    pub const RECORD_WRITE_AFTER_CLOSE_REQUEST: Duration = Duration::from_secs(5);
    pub const ALL_WRITING_AFTER_CLOSE_REQUEST: Duration = Duration::from_secs(30);
    pub const PEER_END_AFTER_OWN_END: Duration = Duration::from_secs(5);
    pub const DATA_STREAM_WITHOUT_PROGRESS: Duration = Duration::from_secs(30);
    pub const CONNECT_ATTEMPT: Duration = Duration::from_secs(5);
    pub const RECONNECT_BACKOFF_START: Duration = Duration::from_secs(1);
    pub const RECONNECT_BACKOFF_CEILING: Duration = Duration::from_secs(30);
    pub const RECONNECT_BACKOFF_RESET: Duration = Duration::from_secs(60);
    pub const TIMED_RECONNECT_WINDOW: Duration = Duration::from_mins(15);
    pub const RESUME_RETENTION: Duration = Duration::from_mins(15);
    pub const OUTCOME_RECORD_RETENTION: Duration = Duration::from_hours(7 * 24);
    pub const ACKNOWLEDGEMENT_BATCH_AGE: Duration = Duration::from_millis(250);
    pub const COMPLETION_BATCH_AGE: Duration = Duration::from_millis(250);
    pub const CLIPBOARD_FILES_REQUEST: Duration = Duration::from_secs(30);
    pub const PHONE_ALERT_RETENTION: Duration = Duration::from_mins(10);
    pub const STORAGE_CHECK_WHILE_PAUSED: Duration = Duration::from_secs(10);
}
