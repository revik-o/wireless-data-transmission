use std::net::{SocketAddr, TcpListener, TcpStream, ToSocketAddrs};

use crate::contract::SOCKET_TIMEOUT;
use crate::contract_script::{run_initiator_script, run_responder_script};
use crate::error::SpikeError;
use crate::handshake_role::HandshakeRole;
use crate::noise_handshake::{build_fresh_handshake_state, perform_handshake};

pub struct SessionReport {
    pub handshake_hash: Vec<u8>,
}

pub fn run_initiator(address: impl ToSocketAddrs) -> Result<SessionReport, SpikeError> {
    let stream = TcpStream::connect(address)?;
    configure_stream(&stream)?;
    let mut channel = perform_handshake(
        stream,
        build_fresh_handshake_state(HandshakeRole::Initiator)?,
    )?;
    run_initiator_script(&mut channel)?;
    Ok(SessionReport {
        handshake_hash: channel.handshake_hash().to_vec(),
    })
}

pub fn run_responder(listener: &TcpListener) -> Result<SessionReport, SpikeError> {
    let (stream, _remote_address) = listener.accept()?;
    configure_stream(&stream)?;
    let mut channel = perform_handshake(
        stream,
        build_fresh_handshake_state(HandshakeRole::Responder)?,
    )?;
    run_responder_script(&mut channel)?;
    Ok(SessionReport {
        handshake_hash: channel.handshake_hash().to_vec(),
    })
}

pub fn bind_listener(address: impl ToSocketAddrs) -> Result<(TcpListener, SocketAddr), SpikeError> {
    let listener = TcpListener::bind(address)?;
    let local_address = listener.local_addr()?;
    Ok((listener, local_address))
}

pub fn configure_stream(stream: &TcpStream) -> Result<(), SpikeError> {
    stream.set_nodelay(true)?;
    stream.set_read_timeout(Some(SOCKET_TIMEOUT))?;
    stream.set_write_timeout(Some(SOCKET_TIMEOUT))?;
    Ok(())
}
