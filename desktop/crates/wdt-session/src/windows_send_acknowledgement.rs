use std::io;
use std::os::windows::io::AsSocket;

use tokio::net::TcpStream;
use tokio::net::tcp::OwnedWriteHalf;

use crate::send_acknowledgement::PlatformSendAcknowledgement;

pub(crate) struct WindowsSendAcknowledgement;

impl PlatformSendAcknowledgement for WindowsSendAcknowledgement {
    fn is_everything_acknowledged(half: &OwnedWriteHalf, written_bytes: u64) -> io::Result<bool> {
        let socket = AsRef::<TcpStream>::as_ref(half).as_socket();
        wdt_tcp_acknowledgement::is_everything_acknowledged(socket, written_bytes).map_err(io::Error::other)
    }
}
