use std::net::{TcpListener, TcpStream};
use std::thread;

use wdt_spike_s1::contract::{
    BULK_MESSAGE_BYTES, BULK_MESSAGE_COUNT, DIGEST_BYTES, DONE_MESSAGE, NOISE_PROTOCOL_NAME,
    PING_MESSAGE, PONG_MESSAGE,
};
use wdt_spike_s1::error::SpikeError;
use wdt_spike_s1::frame_codec::{read_frame, write_frame};
use wdt_spike_s1::handshake_role::HandshakeRole;
use wdt_spike_s1::in_memory_handshake::complete_fresh_in_memory_handshake;
use wdt_spike_s1::noise_handshake::{build_fresh_handshake_state, perform_handshake};
use wdt_spike_s1::peer_session::{bind_listener, configure_stream, run_initiator, run_responder};

fn spawn_dishonest_responder(listener: TcpListener) -> thread::JoinHandle<()> {
    thread::spawn(move || {
        let (stream, _remote_address) = listener.accept().unwrap();
        configure_stream(&stream).unwrap();
        let mut channel = perform_handshake(
            stream,
            build_fresh_handshake_state(HandshakeRole::Responder).unwrap(),
        )
        .unwrap();
        channel.receive().unwrap();
        channel.send(PONG_MESSAGE).unwrap();
        while channel.receive().unwrap() != DONE_MESSAGE {}
        channel.send(&[0u8; DIGEST_BYTES]).unwrap();
    })
}

#[test]
fn initiator_reports_a_digest_mismatch_when_the_responder_returns_the_wrong_digest() {
    let (listener, address) = bind_listener("127.0.0.1:0").unwrap();
    let responder = spawn_dishonest_responder(listener);

    let outcome = run_initiator(address);

    responder.join().unwrap();
    assert!(matches!(outcome, Err(SpikeError::DigestMismatch)));
}

#[test]
fn transport_rejects_a_ciphertext_with_a_flipped_bit() {
    let completed_handshake = complete_fresh_in_memory_handshake().unwrap();
    let mut sender = completed_handshake.initiator_transport;
    let mut receiver = completed_handshake.responder_transport;
    let mut ciphertext = vec![0u8; 128];
    let mut plaintext = vec![0u8; 128];
    let written = sender.write_message(b"authentic", &mut ciphertext).unwrap();
    ciphertext[0] ^= 0x01;

    let outcome = receiver.read_message(&ciphertext[..written], &mut plaintext);

    assert!(outcome.is_err());
}

#[test]
fn transport_rejects_a_replayed_ciphertext() {
    let completed_handshake = complete_fresh_in_memory_handshake().unwrap();
    let mut sender = completed_handshake.initiator_transport;
    let mut receiver = completed_handshake.responder_transport;
    let mut ciphertext = vec![0u8; 128];
    let mut plaintext = vec![0u8; 128];
    let written = sender.write_message(b"once", &mut ciphertext).unwrap();
    receiver
        .read_message(&ciphertext[..written], &mut plaintext)
        .unwrap();

    let outcome = receiver.read_message(&ciphertext[..written], &mut plaintext);

    assert!(outcome.is_err());
}

fn connect_as_initiator(
    address: std::net::SocketAddr,
) -> wdt_spike_s1::secure_channel::SecureChannel<TcpStream> {
    let stream = TcpStream::connect(address).unwrap();
    configure_stream(&stream).unwrap();
    perform_handshake(
        stream,
        build_fresh_handshake_state(HandshakeRole::Initiator).unwrap(),
    )
    .unwrap()
}

#[test]
fn responder_rejects_a_script_with_one_bulk_message_too_few() {
    let (listener, address) = bind_listener("127.0.0.1:0").unwrap();
    let responder = thread::spawn(move || run_responder(&listener));
    let mut channel = connect_as_initiator(address);
    channel.send(PING_MESSAGE).unwrap();
    channel.receive().unwrap();

    for _ in 0..BULK_MESSAGE_COUNT - 1 {
        channel.send(&vec![7u8; BULK_MESSAGE_BYTES]).unwrap();
    }
    channel.send(DONE_MESSAGE).unwrap();

    let outcome = responder.join().unwrap();
    assert!(matches!(
        outcome,
        Err(SpikeError::UnexpectedBulkMessageCount {
            received_count: 999,
            expected_count: 1000
        })
    ));
}

#[test]
fn responder_rejects_a_bulk_message_of_the_wrong_length() {
    let (listener, address) = bind_listener("127.0.0.1:0").unwrap();
    let responder = thread::spawn(move || run_responder(&listener));
    let mut channel = connect_as_initiator(address);
    channel.send(PING_MESSAGE).unwrap();
    channel.receive().unwrap();

    channel.send(&vec![7u8; BULK_MESSAGE_BYTES - 1]).unwrap();

    let outcome = responder.join().unwrap();
    assert!(matches!(
        outcome,
        Err(SpikeError::UnexpectedBulkMessageLength { .. })
    ));
}

#[test]
fn responder_rejects_a_handshake_message_with_a_non_empty_payload() {
    let (listener, address) = bind_listener("127.0.0.1:0").unwrap();
    let responder = thread::spawn(move || run_responder(&listener));
    let mut stream = TcpStream::connect(address).unwrap();
    let mut initiator = build_fresh_handshake_state(HandshakeRole::Initiator).unwrap();
    let mut message = vec![0u8; 65535];

    let written = initiator.write_message(b"not empty", &mut message).unwrap();
    write_frame(&mut stream, &message[..written]).unwrap();

    let outcome = responder.join().unwrap();
    assert!(matches!(
        outcome,
        Err(SpikeError::UnexpectedHandshakePayload { length: 9 })
    ));
}

#[test]
fn handshake_fails_when_the_prologue_differs() {
    let (listener, address) = bind_listener("127.0.0.1:0").unwrap();
    let responder = thread::spawn(move || run_responder(&listener));
    let mut stream = TcpStream::connect(address).unwrap();
    configure_stream(&stream).unwrap();
    let builder = snow::Builder::new(NOISE_PROTOCOL_NAME.parse().unwrap());
    let static_private_key = builder.generate_keypair().unwrap().private;
    let mut initiator = builder
        .prologue(b"WDT-spike-S0")
        .unwrap()
        .local_private_key(&static_private_key)
        .unwrap()
        .build_initiator()
        .unwrap();
    let mut message = vec![0u8; 65535];
    let mut payload = vec![0u8; 65535];
    let mut incoming = Vec::new();

    let written = initiator.write_message(&[], &mut message).unwrap();
    write_frame(&mut stream, &message[..written]).unwrap();
    read_frame(&mut stream, &mut incoming).unwrap();
    let initiator_outcome = initiator.read_message(&incoming, &mut payload);

    assert!(initiator_outcome.is_err());
    drop(stream);
    assert!(responder.join().unwrap().is_err());
}
