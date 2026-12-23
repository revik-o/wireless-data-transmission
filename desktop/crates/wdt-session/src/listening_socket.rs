use std::io;
use std::net::SocketAddrV4;

use socket2::{Domain, Protocol, Socket, Type};
use tokio::net::TcpListener;

#[cfg(target_os = "linux")]
use crate::linux_listening_socket::LinuxListeningSocket as PlatformListeningSocketOptions;
#[cfg(target_os = "windows")]
use crate::windows_listening_socket::WindowsListeningSocket as PlatformListeningSocketOptions;

const LISTEN_BACKLOG: i32 = 1024;

pub(crate) trait PlatformListeningSocket {
    fn prepare(socket: &Socket) -> io::Result<()>;
}

pub(crate) struct ListeningSocket;

impl ListeningSocket {
    pub(crate) fn bind(address: SocketAddrV4) -> io::Result<TcpListener> {
        let socket = Socket::new(Domain::IPV4, Type::STREAM, Some(Protocol::TCP))?;
        PlatformListeningSocketOptions::prepare(&socket)?;
        socket.set_nonblocking(true)?;
        socket.bind(&address.into())?;
        socket.listen(LISTEN_BACKLOG)?;
        TcpListener::from_std(socket.into())
    }
}

#[cfg(test)]
mod tests {
    use std::net::{Ipv4Addr, SocketAddrV4};

    use super::ListeningSocket;

    #[tokio::test]
    async fn a_second_listener_on_the_same_address_and_port_is_refused() {
        let first = ListeningSocket::bind(SocketAddrV4::new(Ipv4Addr::LOCALHOST, 0)).unwrap();
        let bound = socket2::SockRef::from(&first)
            .local_addr()
            .unwrap()
            .as_socket_ipv4()
            .unwrap();

        assert!(ListeningSocket::bind(bound).is_err());
    }
}
