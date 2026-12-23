use std::io;

use socket2::Socket;

use crate::listening_socket::PlatformListeningSocket;

pub struct WindowsListeningSocket;

impl PlatformListeningSocket for WindowsListeningSocket {
    fn prepare(socket: &Socket) -> io::Result<()> {
        socket.set_exclusive_address(true)
    }
}

#[cfg(test)]
mod tests {
    use socket2::{Domain, Protocol, Socket, Type};

    use super::WindowsListeningSocket;
    use crate::listening_socket::PlatformListeningSocket;

    #[test]
    fn claims_the_address_exclusively() {
        let socket = Socket::new(Domain::IPV4, Type::STREAM, Some(Protocol::TCP)).unwrap();

        WindowsListeningSocket::prepare(&socket).unwrap();

        assert!(socket.exclusive_address().unwrap());
    }
}
