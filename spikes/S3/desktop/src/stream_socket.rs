use std::net::{SocketAddr, TcpListener, TcpStream, ToSocketAddrs};
use std::time::{Duration, Instant};

use crate::contract::{ACCEPT_POLL_INTERVAL, CONNECT_TIMEOUT, SOCKET_TIMEOUT};
use crate::error::SpikeError;

pub fn configure_stream(stream: &TcpStream) -> Result<(), SpikeError> {
    stream.set_nodelay(true)?;
    stream.set_read_timeout(Some(SOCKET_TIMEOUT))?;
    stream.set_write_timeout(Some(SOCKET_TIMEOUT))?;
    Ok(())
}

pub fn connect_stream(address: &str) -> Result<TcpStream, SpikeError> {
    let resolved: SocketAddr =
        address
            .to_socket_addrs()?
            .next()
            .ok_or_else(|| SpikeError::UnresolvedAddress {
                address: address.to_string(),
            })?;
    let stream = TcpStream::connect_timeout(&resolved, CONNECT_TIMEOUT)?;
    configure_stream(&stream)?;
    Ok(stream)
}

pub fn accept_stream(listener: &TcpListener) -> Result<TcpStream, SpikeError> {
    let (stream, _remote_address) = listener.accept()?;
    stream.set_nonblocking(false)?;
    configure_stream(&stream)?;
    Ok(stream)
}

pub fn accept_stream_within(
    listener: &TcpListener,
    deadline_after: Duration,
) -> Result<TcpStream, SpikeError> {
    let deadline = Instant::now() + deadline_after;
    listener.set_nonblocking(true)?;
    let outcome = loop {
        match listener.accept() {
            Ok((stream, _remote_address)) => break Ok(stream),
            Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                if Instant::now() >= deadline {
                    break Err(SpikeError::AcceptDeadlineElapsed);
                }
                std::thread::sleep(ACCEPT_POLL_INTERVAL);
            }
            Err(error) => break Err(SpikeError::InputOutput(error)),
        }
    };
    listener.set_nonblocking(false)?;
    let stream = outcome?;
    stream.set_nonblocking(false)?;
    configure_stream(&stream)?;
    Ok(stream)
}
