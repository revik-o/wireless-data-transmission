use std::io;

use tokio::net::tcp::OwnedWriteHalf;

#[cfg(target_os = "linux")]
pub(crate) use crate::linux_send_acknowledgement::LinuxSendAcknowledgement as PlatformSendAcknowledgementQuery;
#[cfg(target_os = "windows")]
pub(crate) use crate::windows_send_acknowledgement::WindowsSendAcknowledgement as PlatformSendAcknowledgementQuery;

pub(crate) trait PlatformSendAcknowledgement {
    fn is_everything_acknowledged(half: &OwnedWriteHalf, written_bytes: u64) -> io::Result<bool>;
}
