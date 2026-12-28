use std::io;

use tokio::net::tcp::OwnedWriteHalf;

use crate::send_acknowledgement::PlatformSendAcknowledgement;

pub(crate) struct LinuxSendAcknowledgement;

impl PlatformSendAcknowledgement for LinuxSendAcknowledgement {
    fn is_everything_acknowledged(_half: &OwnedWriteHalf, _written_bytes: u64) -> io::Result<bool> {
        Ok(true)
    }
}
