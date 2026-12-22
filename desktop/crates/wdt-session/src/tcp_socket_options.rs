use std::io;
use std::time::Duration;

use socket2::{SockRef, TcpKeepalive};
use tokio::net::TcpStream;

const KEEPALIVE_IDLE_TIME: Duration = Duration::from_secs(30);
const KEEPALIVE_PROBE_INTERVAL: Duration = Duration::from_secs(10);

pub struct TcpSocketOptions;

impl TcpSocketOptions {
    pub fn configure_session_socket(stream: &TcpStream) -> io::Result<()> {
        stream.set_nodelay(true)?;
        let keepalive = TcpKeepalive::new()
            .with_time(KEEPALIVE_IDLE_TIME)
            .with_interval(KEEPALIVE_PROBE_INTERVAL);
        SockRef::from(stream).set_tcp_keepalive(&keepalive)
    }
}
