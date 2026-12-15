use std::fs::{File, OpenOptions};
use std::net::{TcpListener, TcpStream};
use std::os::unix::fs::FileExt;
use std::path::Path;
use std::sync::Arc;
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

use crate::chunk_header::ChunkHeader;
use crate::completion_mark::CompletionMark;
use crate::contract::SOCKET_TIMEOUT;
use crate::cpu_usage::CpuUsage;
use crate::error::SpikeError;
use crate::flush_mode::FlushMode;
use crate::handshake_role::HandshakeRole;
use crate::noise_handshake::{build_fresh_handshake_state, perform_handshake};
use crate::run_report::{PeerRole, RunReport};
use crate::secure_channel::SecureChannel;
use crate::session_header::SessionHeader;
use crate::stream_socket::{accept_stream, accept_stream_within};

struct StreamOutcome {
    header: SessionHeader,
    channel: SecureChannel<TcpStream>,
    flush_duration: Duration,
}

pub fn run_receiver(listener: &TcpListener, output_path: &Path) -> Result<RunReport, SpikeError> {
    let first_stream = accept_stream(listener)?;
    let cpu_before = CpuUsage::sample()?;
    let started = Instant::now();
    let (first_channel, first_header) = open_stream(first_stream)?;
    let output_file = Arc::new(
        OpenOptions::new()
            .create(true)
            .truncate(true)
            .read(true)
            .write(true)
            .open(output_path)?,
    );
    let completion_mark = Arc::new(CompletionMark::new(usize::from(first_header.stream_count)));
    let mut workers = vec![spawn_worker(
        first_channel,
        first_header,
        Arc::clone(&output_file),
        Arc::clone(&completion_mark),
    )];
    for _ in 1..first_header.stream_count {
        let stream = accept_stream_within(listener, SOCKET_TIMEOUT)?;
        let output_file = Arc::clone(&output_file);
        let completion_mark = Arc::clone(&completion_mark);
        workers.push(thread::spawn(move || {
            let (channel, header) = open_stream(stream)?;
            if !header.same_session_as(&first_header) {
                return Err(SpikeError::InconsistentSessionHeader {
                    stream_index: header.stream_index,
                });
            }
            receive_stream(channel, header, &output_file, &completion_mark)
        }));
    }
    let mut outcomes = Vec::with_capacity(workers.len());
    for worker in workers {
        outcomes.push(
            worker
                .join()
                .map_err(|_| SpikeError::StreamThreadPanicked)??,
        );
    }
    outcomes.sort_by_key(|outcome| outcome.header.stream_index);
    for (expected_index, outcome) in outcomes.iter().enumerate() {
        if usize::from(outcome.header.stream_index) != expected_index {
            return Err(SpikeError::InvalidStreamIndex {
                stream_index: outcome.header.stream_index,
            });
        }
    }
    let flush_duration: Duration = outcomes.iter().map(|outcome| outcome.flush_duration).sum();
    let actual_bytes = output_file.metadata()?.len();
    if actual_bytes != first_header.total_bytes {
        return Err(SpikeError::OutputFileLength {
            expected_bytes: first_header.total_bytes,
            actual_bytes,
        });
    }
    let (finished_at, cpu_at_finish) = completion_mark.take()?;
    let wall_seconds = finished_at.duration_since(started).as_secs_f64();
    let cpu = cpu_at_finish.since(&cpu_before);
    let digest = digest_of_file(output_path)?;
    let mut first_outcome = outcomes.remove(0);
    first_outcome.channel.send(&digest)?;
    let digest_seconds = finished_at.elapsed().as_secs_f64();
    Ok(RunReport::from_measurements(
        PeerRole::Receive,
        &first_header,
        wall_seconds,
        cpu,
        flush_duration.as_secs_f64(),
        digest_seconds,
    ))
}

fn open_stream(stream: TcpStream) -> Result<(SecureChannel<TcpStream>, SessionHeader), SpikeError> {
    let mut channel = perform_handshake(
        stream,
        build_fresh_handshake_state(HandshakeRole::Responder)?,
    )?;
    let header = SessionHeader::decode(channel.receive()?)?;
    Ok((channel, header))
}

fn spawn_worker(
    channel: SecureChannel<TcpStream>,
    header: SessionHeader,
    output_file: Arc<File>,
    completion_mark: Arc<CompletionMark>,
) -> JoinHandle<Result<StreamOutcome, SpikeError>> {
    thread::spawn(move || receive_stream(channel, header, &output_file, &completion_mark))
}

fn receive_stream(
    mut channel: SecureChannel<TcpStream>,
    header: SessionHeader,
    output_file: &File,
    completion_mark: &CompletionMark,
) -> Result<StreamOutcome, SpikeError> {
    let mut chunk_buffer = Vec::with_capacity(header.chunk_bytes as usize);
    let mut flush_duration = Duration::ZERO;
    for position in 0..header.stream_chunk_count() {
        let chunk_index = header.stream_chunk_index(position);
        let chunk_length = header.chunk_length(chunk_index);
        let announced = ChunkHeader::decode(channel.receive()?)?;
        if announced.chunk_index != chunk_index || announced.chunk_length != chunk_length {
            return Err(SpikeError::UnexpectedChunkHeader {
                expected_index: chunk_index,
                expected_length: chunk_length,
                received_index: announced.chunk_index,
                received_length: announced.chunk_length,
            });
        }
        chunk_buffer.clear();
        while chunk_buffer.len() < chunk_length as usize {
            let segment = channel.receive()?;
            if segment.is_empty() {
                return Err(SpikeError::EmptyChunkSegment { chunk_index });
            }
            if chunk_buffer.len() + segment.len() > chunk_length as usize {
                return Err(SpikeError::ChunkOverrun { chunk_index });
            }
            chunk_buffer.extend_from_slice(segment);
        }
        output_file.write_all_at(&chunk_buffer, header.chunk_offset(chunk_index))?;
        let batch_boundary = header.is_batch_boundary(position);
        let must_flush = match header.flush_mode {
            FlushMode::None => false,
            FlushMode::Chunk => true,
            FlushMode::Batch => batch_boundary,
        };
        if must_flush {
            let flush_started = Instant::now();
            output_file.sync_data()?;
            flush_duration += flush_started.elapsed();
        }
        if batch_boundary {
            channel.send(&chunk_index.to_be_bytes())?;
        }
    }
    completion_mark.record_stream_finished();
    Ok(StreamOutcome {
        header,
        channel,
        flush_duration,
    })
}

fn digest_of_file(path: &Path) -> Result<[u8; 32], SpikeError> {
    let mut hasher = blake3::Hasher::new();
    hasher.update_reader(File::open(path)?)?;
    Ok(*hasher.finalize().as_bytes())
}
