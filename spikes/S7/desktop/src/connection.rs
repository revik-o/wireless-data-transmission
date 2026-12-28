use std::io::{self, ErrorKind, Read, Write};
use std::net::{Ipv4Addr, SocketAddr, TcpStream};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;
use std::time::{Duration, Instant};

use socket2::{Domain, SockRef, Socket, Type};

pub const WRITE_BYTES: usize = 16_031;
pub const WRITTEN: usize = 8 * WRITE_BYTES;
pub const LARGE_SEND_BUFFER: usize = 4 << 20;
pub const SMALL_SEND_BUFFER: usize = 8 << 10;
const PEER_RECEIVE_BUFFER: usize = 4_096;
const RETRY_INTERVAL: Duration = Duration::from_millis(5);

pub struct Pair {
    pub ours: TcpStream,
    pub peer: TcpStream,
}

impl Pair {
    pub fn open(send_buffer: Option<usize>) -> io::Result<Pair> {
        let listener = Socket::new(Domain::IPV4, Type::STREAM, None)?;
        listener.bind(&SocketAddr::from((Ipv4Addr::LOCALHOST, 0)).into())?;
        listener.listen(1)?;
        let peer = Socket::new(Domain::IPV4, Type::STREAM, None)?;
        peer.set_recv_buffer_size(PEER_RECEIVE_BUFFER)?;
        peer.connect(&listener.local_addr()?)?;
        let ours = TcpStream::from(listener.accept()?.0);
        ours.set_nodelay(true)?;
        if let Some(bytes) = send_buffer {
            SockRef::from(&ours).set_send_buffer_size(bytes)?;
        }
        ours.set_nonblocking(true)?;
        Ok(Pair { ours, peer: TcpStream::from(peer) })
    }

    pub fn addresses(&self) -> io::Result<(SocketAddr, SocketAddr)> {
        Ok((self.ours.local_addr()?, self.ours.peer_addr()?))
    }
}

pub fn accept_writes(mut ours: &TcpStream, write_bytes: usize, limit: usize, patience: Duration) -> io::Result<usize> {
    let chunk = vec![7; write_bytes];
    let mut accepted = 0;
    let mut last_progress = Instant::now();
    while accepted < limit {
        match ours.write(&chunk[..write_bytes.min(limit - accepted)]) {
            Ok(count) => {
                accepted += count;
                last_progress = Instant::now();
            }
            Err(error) if error.kind() == ErrorKind::WouldBlock => {
                if last_progress.elapsed() >= patience {
                    break;
                }
                thread::sleep(RETRY_INTERVAL);
            }
            Err(error) => return Err(error),
        }
    }
    Ok(accepted)
}

pub fn peer_has_ended(mut ours: &TcpStream) -> bool {
    matches!(ours.read(&mut [0; 64]), Ok(0))
}

pub struct Reading {
    pub bytes: usize,
    pub end: &'static str,
}

pub fn read_until_the_end(mut peer: &TcpStream, idle: Duration, read: &AtomicUsize) -> io::Result<Reading> {
    peer.set_read_timeout(Some(idle))?;
    let mut buffer = [0; 8_192];
    let mut bytes = 0;
    let end = loop {
        match peer.read(&mut buffer) {
            Ok(0) => break "end",
            Ok(count) => {
                bytes += count;
                read.fetch_add(count, Ordering::SeqCst);
            }
            Err(error) => match error.kind() {
                ErrorKind::ConnectionReset | ErrorKind::ConnectionAborted => break "reset",
                ErrorKind::WouldBlock | ErrorKind::TimedOut => break "still-open",
                _ => return Err(error),
            },
        }
    };
    Ok(Reading { bytes, end })
}
