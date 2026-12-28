use std::io;
use std::net::{SocketAddr, TcpStream};

pub struct Counters {
    pub state: String,
    pub unacknowledged: u64,
    pub bytes_out: Option<u64>,
    pub retransmitted: Option<u32>,
    pub send_window: Option<u32>,
}

pub type TableEntry = ((SocketAddr, SocketAddr), String);

pub fn socket_state(addresses: (SocketAddr, SocketAddr)) -> io::Result<Option<String>> {
    Ok(socket_table()?.into_iter().find(|entry| entry.0 == addresses).map(|entry| entry.1))
}

pub fn everything_is_acknowledged(ours: &TcpStream, written: usize) -> bool {
    counters(ours).is_ok_and(|now| now.unacknowledged == 0 && now.bytes_out.is_none_or(|bytes| bytes >= written as u64))
}

#[cfg(windows)]
pub use windows::*;

#[cfg(windows)]
mod windows {
    use std::io;
    use std::net::TcpStream;
    use std::process::Command;

    use super::{Counters, TableEntry};
    use crate::windows_calls;

    pub const COUNTER_SOURCE: &str = "SIO_TCP_INFO";
    pub const MEMORY_SOURCE: &str = "nonpaged-pool-bytes";

    pub fn socket_table() -> io::Result<Vec<TableEntry>> {
        let output = Command::new("netstat").args(["-ano", "-p", "TCP"]).output()?;
        if !output.status.success() {
            return Err(io::Error::other(format!("netstat ended with {}", output.status)));
        }
        let table = String::from_utf8_lossy(&output.stdout);
        Ok(table
            .lines()
            .filter_map(|line| match line.split_whitespace().collect::<Vec<_>>()[..] {
                ["TCP", local, remote, state, ..] => {
                    Some(((local.parse().ok()?, remote.parse().ok()?), state.to_owned()))
                }
                _ => None,
            })
            .collect())
    }

    pub fn counters(stream: &TcpStream) -> io::Result<Counters> {
        const STATES: [&str; 11] = [
            "Closed",
            "Listen",
            "SynSent",
            "SynRcvd",
            "Established",
            "FinWait1",
            "FinWait2",
            "CloseWait",
            "Closing",
            "LastAck",
            "TimeWait",
        ];
        let information = windows_calls::tcp_information(stream)?;
        let state = usize::try_from(information.State).ok().and_then(|index| STATES.get(index));
        Ok(Counters {
            state: state.map_or_else(|| information.State.to_string(), |name| (*name).to_owned()),
            unacknowledged: u64::from(information.BytesInFlight),
            bytes_out: Some(information.BytesOut),
            retransmitted: Some(information.BytesRetrans),
            send_window: Some(information.SndWnd),
        })
    }

    pub fn bytes_received(peer: &TcpStream, _already_read: usize) -> io::Result<u64> {
        Ok(windows_calls::tcp_information(peer)?.BytesIn)
    }

    pub fn kernel_memory_bytes() -> io::Result<u64> {
        windows_calls::nonpaged_pool_bytes()
    }
}

#[cfg(target_os = "linux")]
pub use linux::*;

#[cfg(target_os = "linux")]
mod linux {
    use std::io;
    use std::net::{Ipv4Addr, SocketAddr, TcpStream};

    use super::{Counters, TableEntry};

    pub const COUNTER_SOURCE: &str = "proc-net-tcp-as-a-stand-in-for-SIO_TCP_INFO";
    pub const MEMORY_SOURCE: &str = "tcp-pages-of-proc-net-sockstat";

    struct Line {
        addresses: (SocketAddr, SocketAddr),
        state: &'static str,
        unacknowledged: u64,
        unread: u64,
    }

    fn address(field: &str) -> Option<SocketAddr> {
        let (host, port) = field.split_once(':')?;
        let host = Ipv4Addr::from(u32::from_str_radix(host, 16).ok()?.to_ne_bytes());
        Some(SocketAddr::from((host, u16::from_str_radix(port, 16).ok()?)))
    }

    fn lines() -> io::Result<Vec<Line>> {
        const STATES: [&str; 11] = [
            "ESTABLISHED",
            "SYN_SENT",
            "SYN_RECV",
            "FIN_WAIT1",
            "FIN_WAIT2",
            "TIME_WAIT",
            "CLOSE",
            "CLOSE_WAIT",
            "LAST_ACK",
            "LISTEN",
            "CLOSING",
        ];
        let table = std::fs::read_to_string("/proc/net/tcp")?;
        Ok(table
            .lines()
            .filter_map(|line| {
                let fields: Vec<_> = line.split_whitespace().collect();
                let (unacknowledged, unread) = fields.get(4)?.split_once(':')?;
                let state = usize::from_str_radix(fields.get(3)?, 16).ok()?;
                Some(Line {
                    addresses: (address(fields.get(1)?)?, address(fields.get(2)?)?),
                    state: STATES.get(state.checked_sub(1)?)?,
                    unacknowledged: u64::from_str_radix(unacknowledged, 16).ok()?,
                    unread: u64::from_str_radix(unread, 16).ok()?,
                })
            })
            .collect())
    }

    fn line_of(stream: &TcpStream) -> io::Result<Line> {
        let addresses = (stream.local_addr()?, stream.peer_addr()?);
        let found = lines()?.into_iter().find(|line| line.addresses == addresses);
        found.ok_or_else(|| io::Error::other("the socket is not in /proc/net/tcp"))
    }

    pub fn socket_table() -> io::Result<Vec<TableEntry>> {
        Ok(lines()?.into_iter().map(|line| (line.addresses, line.state.to_owned())).collect())
    }

    pub fn counters(stream: &TcpStream) -> io::Result<Counters> {
        let line = line_of(stream)?;
        Ok(Counters {
            state: line.state.to_owned(),
            unacknowledged: line.unacknowledged,
            bytes_out: None,
            retransmitted: None,
            send_window: None,
        })
    }

    pub fn bytes_received(peer: &TcpStream, already_read: usize) -> io::Result<u64> {
        Ok(already_read as u64 + line_of(peer)?.unread)
    }

    pub fn kernel_memory_bytes() -> io::Result<u64> {
        let statistics = std::fs::read_to_string("/proc/net/sockstat")?;
        let mut words = statistics.lines().find(|line| line.starts_with("TCP:")).unwrap_or("").split_whitespace();
        let pages = words.find(|word| *word == "mem").and_then(|_| words.next()?.parse::<u64>().ok());
        pages.map(|count| count * 4_096).ok_or_else(|| io::Error::other("no TCP memory in /proc/net/sockstat"))
    }
}
