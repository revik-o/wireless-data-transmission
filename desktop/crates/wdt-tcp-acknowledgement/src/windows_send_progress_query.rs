use std::io;
use std::os::windows::io::{AsRawSocket, BorrowedSocket};
use std::ptr;

use windows_sys::Win32::Networking::WinSock::{SIO_TCP_INFO, SOCKET, TCP_INFO_v0, WSAIoctl};

use crate::AcknowledgementError;
#[cfg(feature = "test-support")]
use crate::ConnectionCounters;
use crate::send_progress::SendProgress;

const TCP_INFORMATION_VERSION: u32 = 0;

pub fn is_everything_acknowledged(
    socket: BorrowedSocket<'_>,
    written_bytes: u64,
) -> Result<bool, AcknowledgementError> {
    let information = tcp_information(socket)?;
    let progress = SendProgress::builder()
        .bytes_in_flight(information.BytesInFlight)
        .bytes_out(information.BytesOut)
        .retransmitted_bytes(information.BytesRetrans)
        .build();
    Ok(progress.has_everything_acknowledged(written_bytes))
}

#[cfg(feature = "test-support")]
pub fn read_connection_counters(socket: BorrowedSocket<'_>) -> Result<ConnectionCounters, AcknowledgementError> {
    let information = tcp_information(socket)?;
    Ok(ConnectionCounters::builder()
        .state(information.State)
        .bytes_in_flight(information.BytesInFlight)
        .bytes_out(information.BytesOut)
        .retransmitted_bytes(information.BytesRetrans)
        .received_bytes(information.BytesIn)
        .build())
}

#[expect(unsafe_code)]
fn tcp_information(socket: BorrowedSocket<'_>) -> Result<TCP_INFO_v0, AcknowledgementError> {
    let raw_socket =
        SOCKET::try_from(socket.as_raw_socket()).map_err(|_| io::Error::from(io::ErrorKind::InvalidInput))?;
    let version = TCP_INFORMATION_VERSION;
    let mut information = TCP_INFO_v0::default();
    let version_bytes = byte_count(size_of_val(&version));
    let information_bytes = byte_count(size_of_val(&information));
    let mut returned_bytes = 0_u32;
    let status = unsafe {
        WSAIoctl(
            raw_socket,
            SIO_TCP_INFO,
            ptr::from_ref(&version).cast(),
            version_bytes,
            ptr::from_mut(&mut information).cast(),
            information_bytes,
            &raw mut returned_bytes,
            ptr::null_mut(),
            None,
        )
    };
    if status != 0 {
        return Err(AcknowledgementError::CallFailed(io::Error::last_os_error()));
    }
    if returned_bytes != information_bytes {
        return Err(AcknowledgementError::UnexpectedAnswerLength(returned_bytes));
    }
    Ok(information)
}

fn byte_count(length: usize) -> u32 {
    u32::try_from(length).unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use std::io::{Read, Write};
    use std::mem::{offset_of, size_of};
    use std::net::{Ipv4Addr, TcpListener, TcpStream};
    use std::os::windows::io::AsSocket;
    use std::thread;
    use std::time::{Duration, Instant};

    use socket2::{SockRef, TcpKeepalive};
    use windows_sys::Win32::Networking::WinSock::TCP_INFO_v0;

    use super::{TCP_INFORMATION_VERSION, is_everything_acknowledged};

    const DOCUMENTED_VERSION_AND_LAYOUT: () = {
        assert!(TCP_INFORMATION_VERSION == 0);
        assert!(size_of::<TCP_INFO_v0>() == 88);
        assert!(offset_of!(TCP_INFO_v0, State) == 0);
        assert!(offset_of!(TCP_INFO_v0, BytesInFlight) == 28);
        assert!(offset_of!(TCP_INFO_v0, BytesOut) == 48);
        assert!(offset_of!(TCP_INFO_v0, BytesIn) == 56);
        assert!(offset_of!(TCP_INFO_v0, BytesRetrans) == 68);
    };

    fn connected_pair() -> (TcpStream, TcpStream) {
        let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
        let ours = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        let peer = listener.accept().unwrap().0;
        (ours, peer)
    }

    fn wait_for_the_yes(ours: &TcpStream, written_bytes: u64) {
        let started_at = Instant::now();
        while !is_everything_acknowledged(ours.as_socket(), written_bytes).unwrap() {
            assert!(started_at.elapsed() < Duration::from_secs(5), "no yes");
            thread::sleep(Duration::from_millis(20));
        }
    }

    #[test]
    fn answers_yes_for_bytes_that_the_peer_has_read_and_no_for_bytes_never_written() {
        let () = DOCUMENTED_VERSION_AND_LAYOUT;
        let (mut ours, mut peer) = connected_pair();
        ours.write_all(&[7; 100]).unwrap();
        peer.read_exact(&mut [0; 100]).unwrap();

        wait_for_the_yes(&ours, 100);

        assert!(!is_everything_acknowledged(ours.as_socket(), 1 << 40).unwrap());
    }

    #[test]
    fn after_keepalive_probes_to_an_idle_peer_the_answer_is_still_yes() {
        let (mut ours, mut peer) = connected_pair();
        let keepalive = TcpKeepalive::new()
            .with_time(Duration::from_secs(1))
            .with_interval(Duration::from_secs(1));
        SockRef::from(&ours).set_tcp_keepalive(&keepalive).unwrap();
        ours.write_all(&[7; 100]).unwrap();
        peer.read_exact(&mut [0; 100]).unwrap();

        thread::sleep(Duration::from_secs(5));

        wait_for_the_yes(&ours, 100);
    }
}
