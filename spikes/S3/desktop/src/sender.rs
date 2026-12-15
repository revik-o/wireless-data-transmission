use std::sync::Arc;
use std::thread::{self, JoinHandle};
use std::time::Instant;

use crate::acknowledgement_window::AcknowledgementWindow;
use crate::chunk_header::ChunkHeader;
use crate::completion_mark::CompletionMark;
use crate::contract::{
    ACKNOWLEDGEMENT_BYTES, DIGEST_BYTES, MAXIMUM_PLAINTEXT_BYTES, MAXIMUM_UNACKNOWLEDGED_BATCHES,
};
use crate::cpu_usage::CpuUsage;
use crate::error::SpikeError;
use crate::flush_mode::FlushMode;
use crate::handshake_role::HandshakeRole;
use crate::noise_handshake::{build_fresh_handshake_state, perform_handshake};
use crate::payload::{PayloadPattern, expected_digest};
use crate::run_report::{PeerRole, RunReport};
use crate::secure_channel::SecureChannel;
use crate::session_header::SessionHeader;
use crate::stream_socket::connect_stream;

#[derive(Clone, Debug, bon::Builder)]
pub struct SenderSettings {
    pub address: String,
    pub total_bytes: u64,
    pub chunk_bytes: u32,
    pub stream_count: u16,
    pub batch_chunks: u32,
    pub flush_mode: FlushMode,
}

pub fn run_sender(settings: &SenderSettings) -> Result<RunReport, SpikeError> {
    let expected = expected_digest(settings.total_bytes);
    let cpu_before = CpuUsage::sample()?;
    let started = Instant::now();
    let completion_mark = Arc::new(CompletionMark::new(usize::from(settings.stream_count)));
    let workers: Vec<JoinHandle<Result<Option<Vec<u8>>, SpikeError>>> = (0..settings.stream_count)
        .map(|stream_index| {
            let address = settings.address.clone();
            let header = SessionHeader::builder()
                .total_bytes(settings.total_bytes)
                .chunk_bytes(settings.chunk_bytes)
                .stream_count(settings.stream_count)
                .stream_index(stream_index)
                .batch_chunks(settings.batch_chunks)
                .flush_mode(settings.flush_mode)
                .build();
            let completion_mark = Arc::clone(&completion_mark);
            thread::spawn(move || send_stream(&address, header, &completion_mark))
        })
        .collect();
    let mut received_digest = None;
    let mut first_error = None;
    for worker in workers {
        match worker.join().map_err(|_| SpikeError::StreamThreadPanicked) {
            Ok(Ok(Some(digest))) => received_digest = Some(digest),
            Ok(Ok(None)) => {}
            Ok(Err(error)) | Err(error) => {
                first_error.get_or_insert(error);
            }
        }
    }
    if let Some(error) = first_error {
        return Err(error);
    }
    let (finished_at, cpu_at_finish) = completion_mark.take()?;
    let wall_seconds = finished_at.duration_since(started).as_secs_f64();
    let cpu = cpu_at_finish.since(&cpu_before);
    let digest_seconds = finished_at.elapsed().as_secs_f64();
    if received_digest.as_deref() != Some(expected.as_slice()) {
        return Err(SpikeError::DigestMismatch);
    }
    let header = SessionHeader::builder()
        .total_bytes(settings.total_bytes)
        .chunk_bytes(settings.chunk_bytes)
        .stream_count(settings.stream_count)
        .stream_index(0)
        .batch_chunks(settings.batch_chunks)
        .flush_mode(settings.flush_mode)
        .build();
    Ok(RunReport::from_measurements(
        PeerRole::Send,
        &header,
        wall_seconds,
        cpu,
        0.0,
        digest_seconds,
    ))
}

fn send_stream(
    address: &str,
    header: SessionHeader,
    completion_mark: &CompletionMark,
) -> Result<Option<Vec<u8>>, SpikeError> {
    let stream = connect_stream(address)?;
    let mut channel = perform_handshake(
        stream,
        build_fresh_handshake_state(HandshakeRole::Initiator)?,
    )?;
    channel.send(&header.encode())?;
    let pattern = PayloadPattern::new();
    let mut chunk_buffer = vec![0u8; header.chunk_bytes as usize];
    let stream_chunk_count = header.stream_chunk_count();
    let mut window = AcknowledgementWindow::new(MAXIMUM_UNACKNOWLEDGED_BATCHES);
    for position in 0..stream_chunk_count {
        if position % u64::from(header.batch_chunks) == 0 {
            while window.is_full() {
                receive_acknowledgement(&mut channel, &header, window.next_acknowledged_batch())?;
                window.record_batch_acknowledged();
            }
        }
        let chunk_index = header.stream_chunk_index(position);
        let chunk_length = header.chunk_length(chunk_index);
        let chunk = &mut chunk_buffer[..chunk_length as usize];
        pattern.fill(header.chunk_offset(chunk_index), chunk);
        channel.send(
            &ChunkHeader {
                chunk_index,
                chunk_length,
            }
            .encode(),
        )?;
        for segment in chunk.chunks(MAXIMUM_PLAINTEXT_BYTES) {
            channel.send(segment)?;
        }
        if header.is_batch_boundary(position) {
            window.record_batch_sent();
        }
    }
    while window.has_unacknowledged_batches() {
        receive_acknowledgement(&mut channel, &header, window.next_acknowledged_batch())?;
        window.record_batch_acknowledged();
    }
    completion_mark.record_stream_finished();
    if header.stream_index != 0 {
        return Ok(None);
    }
    let digest = channel.receive()?;
    if digest.len() != DIGEST_BYTES {
        return Err(SpikeError::UnexpectedMessageLength {
            description: "digest",
            received_length: digest.len(),
            expected_length: DIGEST_BYTES,
        });
    }
    Ok(Some(digest.to_vec()))
}

fn receive_acknowledgement(
    channel: &mut SecureChannel<std::net::TcpStream>,
    header: &SessionHeader,
    batch_number: u64,
) -> Result<(), SpikeError> {
    let message = channel.receive()?;
    let bytes: [u8; ACKNOWLEDGEMENT_BYTES] =
        message
            .try_into()
            .map_err(|_| SpikeError::UnexpectedMessageLength {
                description: "acknowledgement",
                received_length: message.len(),
                expected_length: ACKNOWLEDGEMENT_BYTES,
            })?;
    let expected_index = header.stream_chunk_index(header.batch_last_position(batch_number));
    let received_index = u64::from_be_bytes(bytes);
    if received_index != expected_index {
        return Err(SpikeError::AcknowledgementMismatch {
            expected_index,
            received_index,
        });
    }
    Ok(())
}
