use std::hint::black_box;
use std::net::TcpStream;
use std::sync::mpsc;
use std::thread;
use std::time::{Duration, Instant};

use snow::HandshakeState;

use crate::contract::BULK_MESSAGE_BYTES;
use crate::error::SpikeError;
use crate::handshake_role::HandshakeRole;
use crate::in_memory_handshake::{complete_fresh_in_memory_handshake, drive_in_memory_handshake};
use crate::noise_handshake::{build_fresh_handshake_state, perform_handshake};
use crate::peer_session::{bind_listener, configure_stream};

pub const HANDSHAKE_SAMPLE_COUNT: usize = 100;
pub const TRANSPORT_MESSAGE_COUNT: usize = 2000;
pub const HASHED_BYTES: usize = 64 * 1024 * 1024;
const BYTES_PER_MEBIBYTE: f64 = 1024.0 * 1024.0;
const TRANSPORT_OVERHEAD_BYTES: usize = 16;

#[derive(Clone, Copy, Debug, bon::Builder)]
pub struct BenchmarkRun {
    pub transport_encrypt_mebibytes_per_second: f64,
    pub transport_decrypt_mebibytes_per_second: f64,
    pub transport_round_trip_mebibytes_per_second: f64,
    pub blake3_mebibytes_per_second: f64,
    pub handshake_setup_median_microseconds: f64,
    pub in_memory_handshake_median_microseconds: f64,
    pub loopback_handshake_median_microseconds: f64,
}

#[derive(bon::Builder)]
struct TransportThroughput {
    encrypt_mebibytes_per_second: f64,
    decrypt_mebibytes_per_second: f64,
    round_trip_mebibytes_per_second: f64,
}

pub fn run_benchmark() -> Result<BenchmarkRun, SpikeError> {
    let transport = measure_transport_throughput()?;
    Ok(BenchmarkRun::builder()
        .transport_encrypt_mebibytes_per_second(transport.encrypt_mebibytes_per_second)
        .transport_decrypt_mebibytes_per_second(transport.decrypt_mebibytes_per_second)
        .transport_round_trip_mebibytes_per_second(transport.round_trip_mebibytes_per_second)
        .blake3_mebibytes_per_second(measure_blake3_throughput())
        .handshake_setup_median_microseconds(median_microseconds(measure_handshake_setup()?))
        .in_memory_handshake_median_microseconds(median_microseconds(
            measure_in_memory_handshakes()?
        ))
        .loopback_handshake_median_microseconds(median_microseconds(measure_loopback_handshakes()?))
        .build())
}

pub fn median_of(values: &[f64]) -> f64 {
    let mut sorted = values.to_vec();
    sorted.sort_by(f64::total_cmp);
    let middle = sorted.len() / 2;
    if sorted.len().is_multiple_of(2) {
        (sorted[middle - 1] + sorted[middle]) / 2.0
    } else {
        sorted[middle]
    }
}

fn measure_transport_throughput() -> Result<TransportThroughput, SpikeError> {
    let completed_handshake = complete_fresh_in_memory_handshake()?;
    let mut sender = completed_handshake.initiator_transport;
    let mut receiver = completed_handshake.responder_transport;
    let mut plaintext = vec![0u8; BULK_MESSAGE_BYTES];
    rand::fill(plaintext.as_mut_slice());
    let mut ciphertexts =
        vec![vec![0u8; BULK_MESSAGE_BYTES + TRANSPORT_OVERHEAD_BYTES]; TRANSPORT_MESSAGE_COUNT];
    let mut ciphertext_lengths = vec![0usize; TRANSPORT_MESSAGE_COUNT];
    let encrypt_start = Instant::now();
    for (ciphertext, ciphertext_length) in ciphertexts.iter_mut().zip(&mut ciphertext_lengths) {
        *ciphertext_length = sender.write_message(black_box(&plaintext), ciphertext)?;
    }
    let encrypt_duration = encrypt_start.elapsed();
    let mut decrypted = vec![0u8; BULK_MESSAGE_BYTES + TRANSPORT_OVERHEAD_BYTES];
    let decrypt_start = Instant::now();
    for (ciphertext, ciphertext_length) in ciphertexts.iter().zip(&ciphertext_lengths) {
        let read =
            receiver.read_message(black_box(&ciphertext[..*ciphertext_length]), &mut decrypted)?;
        black_box(read);
    }
    let decrypt_duration = decrypt_start.elapsed();
    let processed_mebibytes =
        (BULK_MESSAGE_BYTES * TRANSPORT_MESSAGE_COUNT) as f64 / BYTES_PER_MEBIBYTE;
    Ok(TransportThroughput::builder()
        .encrypt_mebibytes_per_second(processed_mebibytes / encrypt_duration.as_secs_f64())
        .decrypt_mebibytes_per_second(processed_mebibytes / decrypt_duration.as_secs_f64())
        .round_trip_mebibytes_per_second(
            processed_mebibytes / (encrypt_duration + decrypt_duration).as_secs_f64(),
        )
        .build())
}

fn measure_blake3_throughput() -> f64 {
    let mut data = vec![0u8; HASHED_BYTES];
    rand::fill(data.as_mut_slice());
    let start = Instant::now();
    let digest = blake3::hash(black_box(&data));
    let duration = start.elapsed();
    black_box(digest);
    (HASHED_BYTES as f64 / BYTES_PER_MEBIBYTE) / duration.as_secs_f64()
}

fn measure_handshake_setup() -> Result<Vec<Duration>, SpikeError> {
    (0..HANDSHAKE_SAMPLE_COUNT)
        .map(|_| {
            let start = Instant::now();
            let initiator = build_fresh_handshake_state(HandshakeRole::Initiator)?;
            let responder = build_fresh_handshake_state(HandshakeRole::Responder)?;
            let duration = start.elapsed();
            black_box((initiator, responder));
            Ok(duration)
        })
        .collect()
}

fn build_fresh_states(role: HandshakeRole) -> Result<Vec<HandshakeState>, SpikeError> {
    (0..HANDSHAKE_SAMPLE_COUNT)
        .map(|_| build_fresh_handshake_state(role))
        .collect()
}

fn measure_in_memory_handshakes() -> Result<Vec<Duration>, SpikeError> {
    build_fresh_states(HandshakeRole::Initiator)?
        .into_iter()
        .zip(build_fresh_states(HandshakeRole::Responder)?)
        .map(|(initiator, responder)| {
            let start = Instant::now();
            let completed_handshake = drive_in_memory_handshake(initiator, responder)?;
            let duration = start.elapsed();
            black_box(completed_handshake);
            Ok(duration)
        })
        .collect()
}

fn measure_loopback_handshakes() -> Result<Vec<Duration>, SpikeError> {
    let (listener, local_address) = bind_listener("127.0.0.1:0")?;
    let (ready_sender, ready_receiver) = mpsc::channel();
    let responder_thread = thread::spawn(move || -> Result<(), SpikeError> {
        let responder_states = build_fresh_states(HandshakeRole::Responder)?;
        let _ = ready_sender.send(());
        for responder_state in responder_states {
            let (stream, _remote_address) = listener.accept()?;
            configure_stream(&stream)?;
            perform_handshake(stream, responder_state)?;
        }
        Ok(())
    });
    let initiator_states = build_fresh_states(HandshakeRole::Initiator)?;
    let durations = ready_receiver
        .recv()
        .map_err(|_| SpikeError::ResponderThreadPanicked)
        .and_then(|()| {
            initiator_states
                .into_iter()
                .map(|initiator_state| {
                    let stream = TcpStream::connect(local_address)?;
                    configure_stream(&stream)?;
                    let start = Instant::now();
                    let channel = perform_handshake(stream, initiator_state)?;
                    let duration = start.elapsed();
                    black_box(channel.handshake_hash());
                    Ok(duration)
                })
                .collect::<Result<Vec<_>, SpikeError>>()
        });
    match responder_thread.join() {
        Ok(responder_outcome) => responder_outcome?,
        Err(_) => return Err(SpikeError::ResponderThreadPanicked),
    }
    durations
}

fn median_microseconds(durations: Vec<Duration>) -> f64 {
    let microseconds: Vec<f64> = durations
        .iter()
        .map(|duration| duration.as_secs_f64() * 1_000_000.0)
        .collect();
    median_of(&microseconds)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn median_of_odd_count_is_the_middle_value() {
        assert_eq!(median_of(&[5.0, 1.0, 3.0]), 3.0);
    }

    #[test]
    fn median_of_even_count_is_the_mean_of_the_middle_values() {
        assert_eq!(median_of(&[4.0, 1.0, 2.0, 3.0]), 2.5);
    }

    #[test]
    fn in_memory_handshake_yields_transports_that_decrypt_each_other() {
        let completed_handshake = complete_fresh_in_memory_handshake().unwrap();
        let mut initiator = completed_handshake.initiator_transport;
        let mut responder = completed_handshake.responder_transport;
        let mut ciphertext = vec![0u8; 64];
        let mut plaintext = vec![0u8; 64];

        let written = initiator.write_message(b"hello", &mut ciphertext).unwrap();
        let read = responder
            .read_message(&ciphertext[..written], &mut plaintext)
            .unwrap();

        assert_eq!(&plaintext[..read], b"hello");
    }
}
