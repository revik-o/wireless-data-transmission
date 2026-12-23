use std::io;

use socket2::Socket;

use crate::listening_socket::PlatformListeningSocket;

pub struct LinuxListeningSocket;

impl PlatformListeningSocket for LinuxListeningSocket {
    fn prepare(socket: &Socket) -> io::Result<()> {
        socket.set_reuse_address(true)
    }
}

#[cfg(test)]
mod tests {
    use socket2::{Domain, Protocol, Socket, Type};

    use super::LinuxListeningSocket;
    use crate::listening_socket::PlatformListeningSocket;

    #[test]
    fn allows_rebinding_a_port_in_time_wait_without_sharing_the_port() {
        let socket = Socket::new(Domain::IPV4, Type::STREAM, Some(Protocol::TCP)).unwrap();

        LinuxListeningSocket::prepare(&socket).unwrap();

        assert!(socket.reuse_address().unwrap());
        assert!(!socket.reuse_port().unwrap());
    }
}
