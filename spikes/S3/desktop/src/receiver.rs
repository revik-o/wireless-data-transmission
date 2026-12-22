use std::fs::{File, OpenOptions};
use std::net::{TcpListener, TcpStream};
use std::os::unix::fs::FileExt;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

use crate::chunk_header::ChunkHeader;
use crate::completion_mark::CompletionMark;
use crate::contract::{ACCEPT_POLL_WINDOW, RESUME_WINDOW, SOCKET_TIMEOUT};
use crate::cpu_usage::CpuUsage;
use crate::error::SpikeError;
use crate::flush_mode::FlushMode;
use crate::handshake_role::HandshakeRole;
use crate::noise_handshake::{build_fresh_handshake_state, perform_handshake};
use crate::resume_progress::ResumeProgress;
use crate::run_report::{PeerRole, RunReport};
use crate::secure_channel::SecureChannel;
use crate::session_header::SessionHeader;
use crate::stream_socket::{accept_stream, accept_stream_within};
use crate::trace_writer::{TraceEvent, TraceWriter};

struct StreamOutcome {
    header: SessionHeader,
    channel: SecureChannel<TcpStream>,
    flush_duration: Duration,
}

#[derive(bon::Builder)]
struct ResumableSession {
    output_file: File,
    output_path: PathBuf,
    first_header: SessionHeader,
    progress: Arc<ResumeProgress>,
    completion_mark: CompletionMark,
    trace: Arc<TraceWriter>,
}

pub fn run_receiver(listener: &TcpListener, output_path: &Path) -> Result<RunReport, SpikeError> {
    run_receiver_traced(listener, output_path, &Arc::new(TraceWriter::disabled()))
}

pub fn run_receiver_traced(
    listener: &TcpListener,
    output_path: &Path,
    trace: &Arc<TraceWriter>,
) -> Result<RunReport, SpikeError> {
    let outcome = receive_transfer(listener, output_path, trace);
    let terminal_event = match &outcome {
        Ok(_) => TraceEvent::builder().event("transferCompleted").build(),
        Err(error) => TraceEvent::builder()
            .event("transferFailed")
            .error_code(error.trace_code())
            .build(),
    };
    trace.record_or_report(&terminal_event);
    outcome
}

fn receive_transfer(
    listener: &TcpListener,
    output_path: &Path,
    trace: &Arc<TraceWriter>,
) -> Result<RunReport, SpikeError> {
    let first_stream = accept_stream(listener)?;
    let cpu_before = CpuUsage::sample()?;
    let started = Instant::now();
    let (first_channel, first_header) = open_first_stream(listener, first_stream, trace)?;
    let output_file = OpenOptions::new()
        .create(true)
        .truncate(true)
        .read(true)
        .write(true)
        .open(output_path)
        .map_err(SpikeError::Storage)?;
    if first_header.resumable {
        let session = Arc::new(
            ResumableSession::builder()
                .output_file(output_file)
                .output_path(output_path.to_path_buf())
                .first_header(first_header)
                .progress(Arc::new(ResumeProgress::new(usize::from(
                    first_header.stream_count,
                ))))
                .completion_mark(CompletionMark::new(usize::from(first_header.stream_count)))
                .trace(Arc::clone(trace))
                .build(),
        );
        return receive_resumably(listener, &session, first_channel, started, cpu_before);
    }
    let output_file = Arc::new(output_file);
    let completion_mark = Arc::new(CompletionMark::new(usize::from(first_header.stream_count)));
    let mut workers = vec![spawn_worker(
        first_channel,
        first_header,
        Arc::clone(&output_file),
        Arc::clone(&completion_mark),
        Arc::clone(trace),
    )];
    let mut first_failure = None;
    for _ in 1..first_header.stream_count {
        match accept_stream_within(listener, SOCKET_TIMEOUT) {
            Ok(stream) => {
                let output_file = Arc::clone(&output_file);
                let completion_mark = Arc::clone(&completion_mark);
                let trace = Arc::clone(trace);
                workers.push(thread::spawn(move || {
                    let (channel, header) = open_stream(stream, &trace)?;
                    if !header.same_session_as(&first_header) {
                        return Err(SpikeError::InconsistentSessionHeader {
                            stream_index: header.stream_index,
                        });
                    }
                    receive_stream(channel, header, &output_file, &completion_mark, &trace)
                }));
            }
            Err(error) => {
                first_failure = Some(error);
                break;
            }
        }
    }
    let mut outcomes = Vec::with_capacity(workers.len());
    for worker in workers {
        match worker
            .join()
            .map_err(|_| SpikeError::StreamThreadPanicked)
            .and_then(|outcome| outcome)
        {
            Ok(outcome) => outcomes.push(outcome),
            Err(error) => {
                first_failure.get_or_insert(error);
            }
        }
    }
    if let Some(error) = first_failure {
        return Err(error);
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
    let actual_bytes = output_file.metadata().map_err(SpikeError::Storage)?.len();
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

fn receive_resumably(
    listener: &TcpListener,
    session: &Arc<ResumableSession>,
    first_channel: SecureChannel<TcpStream>,
    started: Instant,
    cpu_before: CpuUsage,
) -> Result<RunReport, SpikeError> {
    let first_header = session.first_header;
    let mut connections = vec![spawn_connection(session, move || {
        Ok((first_channel, first_header))
    })];
    let accepting = accept_until_digest_delivered(listener, session, &mut connections);
    let mut joined = Ok(());
    for connection in connections {
        if connection.join().is_err() {
            joined = Err(SpikeError::StreamThreadPanicked);
        }
    }
    accepting?;
    joined?;
    let actual_bytes = session
        .output_file
        .metadata()
        .map_err(SpikeError::Storage)?
        .len();
    if actual_bytes != first_header.total_bytes {
        return Err(SpikeError::OutputFileLength {
            expected_bytes: first_header.total_bytes,
            actual_bytes,
        });
    }
    let (finished_at, cpu_at_finish) = session.completion_mark.take()?;
    Ok(RunReport::from_measurements(
        PeerRole::Receive,
        &first_header,
        finished_at.duration_since(started).as_secs_f64(),
        cpu_at_finish.since(&cpu_before),
        session.progress.flush_duration().as_secs_f64(),
        finished_at.elapsed().as_secs_f64(),
    ))
}

fn accept_until_digest_delivered(
    listener: &TcpListener,
    session: &Arc<ResumableSession>,
    connections: &mut Vec<JoinHandle<()>>,
) -> Result<(), SpikeError> {
    let mut idle_since: Option<Instant> = None;
    while !session.progress.is_digest_delivered() {
        match accept_stream_within(listener, ACCEPT_POLL_WINDOW) {
            Ok(stream) => {
                let trace = Arc::clone(&session.trace);
                connections.push(spawn_connection(session, move || {
                    open_stream(stream, &trace)
                }));
            }
            Err(SpikeError::AcceptDeadlineElapsed) => {}
            Err(error) => return Err(error),
        }
        if session.progress.has_active_connections() {
            idle_since = None;
        } else if idle_since.get_or_insert_with(Instant::now).elapsed() > RESUME_WINDOW {
            return Err(SpikeError::ResumeWindowElapsed);
        }
    }
    Ok(())
}

fn spawn_connection<Open>(session: &Arc<ResumableSession>, open: Open) -> JoinHandle<()>
where
    Open:
        FnOnce() -> Result<(SecureChannel<TcpStream>, SessionHeader), SpikeError> + Send + 'static,
{
    let guard = session.progress.open_connection();
    let session = Arc::clone(session);
    thread::spawn(move || {
        let _guard = guard;
        let outcome =
            open().and_then(|(channel, header)| serve_connection(&session, channel, &header));
        let reason = match &outcome {
            Ok(()) => "completed",
            Err(error) => error.trace_code(),
        };
        session.trace.record_or_report(
            &TraceEvent::builder()
                .event("sessionClosed")
                .reason(reason)
                .build(),
        );
    })
}

fn serve_connection(
    session: &ResumableSession,
    mut channel: SecureChannel<TcpStream>,
    header: &SessionHeader,
) -> Result<(), SpikeError> {
    if !header.same_session_as(&session.first_header) {
        return Err(SpikeError::InconsistentSessionHeader {
            stream_index: header.stream_index,
        });
    }
    let position = session.progress.acknowledged_position(header.stream_index);
    channel.send(&position.to_be_bytes())?;
    if position > 0 {
        session.trace.record(
            &TraceEvent::builder()
                .event("transferResumed")
                .stream_index(header.stream_index)
                .build(),
        )?;
    }
    let flush_duration = receive_chunks(
        &mut channel,
        header,
        position,
        &session.output_file,
        &session.trace,
        Some(&session.progress),
    )?;
    session.progress.add_flush_duration(flush_duration);
    if session.progress.record_stream_finished(header.stream_index) {
        session.completion_mark.record_stream_finished();
    }
    if header.stream_index == 0 {
        session.progress.await_all_streams_finished(RESUME_WINDOW)?;
        channel.send(&digest_of_file(&session.output_path)?)?;
        session.progress.record_digest_delivered();
    }
    Ok(())
}

fn open_first_stream(
    listener: &TcpListener,
    first_stream: TcpStream,
    trace: &TraceWriter,
) -> Result<(SecureChannel<TcpStream>, SessionHeader), SpikeError> {
    let deadline = Instant::now() + RESUME_WINDOW;
    let mut stream = first_stream;
    loop {
        match open_stream(stream, trace) {
            Err(error) if error.is_connection_loss() => {
                stream = accept_stream_within(
                    listener,
                    deadline.saturating_duration_since(Instant::now()),
                )?;
            }
            outcome => return outcome,
        }
    }
}

fn open_stream(
    stream: TcpStream,
    trace: &TraceWriter,
) -> Result<(SecureChannel<TcpStream>, SessionHeader), SpikeError> {
    trace.record(&TraceEvent::builder().event("sessionOpened").build())?;
    let mut channel = perform_handshake(
        stream,
        build_fresh_handshake_state(HandshakeRole::Responder)?,
    )?;
    let header = SessionHeader::decode(channel.receive()?)?;
    trace.record(
        &TraceEvent::builder()
            .event("handshakeCompleted")
            .stream_index(header.stream_index)
            .build(),
    )?;
    Ok((channel, header))
}

fn spawn_worker(
    channel: SecureChannel<TcpStream>,
    header: SessionHeader,
    output_file: Arc<File>,
    completion_mark: Arc<CompletionMark>,
    trace: Arc<TraceWriter>,
) -> JoinHandle<Result<StreamOutcome, SpikeError>> {
    thread::spawn(move || receive_stream(channel, header, &output_file, &completion_mark, &trace))
}

fn receive_stream(
    mut channel: SecureChannel<TcpStream>,
    header: SessionHeader,
    output_file: &File,
    completion_mark: &CompletionMark,
    trace: &TraceWriter,
) -> Result<StreamOutcome, SpikeError> {
    let flush_duration = receive_chunks(&mut channel, &header, 0, output_file, trace, None)?;
    completion_mark.record_stream_finished();
    Ok(StreamOutcome {
        header,
        channel,
        flush_duration,
    })
}

fn receive_chunks(
    channel: &mut SecureChannel<TcpStream>,
    header: &SessionHeader,
    start_position: u64,
    output_file: &File,
    trace: &TraceWriter,
    progress: Option<&ResumeProgress>,
) -> Result<Duration, SpikeError> {
    let mut chunk_buffer = Vec::with_capacity(header.chunk_bytes as usize);
    let mut flush_duration = Duration::ZERO;
    for position in start_position..header.stream_chunk_count() {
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
        output_file
            .write_all_at(&chunk_buffer, header.chunk_offset(chunk_index))
            .map_err(SpikeError::Storage)?;
        let batch_boundary = header.is_batch_boundary(position);
        let must_flush = match header.flush_mode {
            FlushMode::None => false,
            FlushMode::Chunk => true,
            FlushMode::Batch => batch_boundary,
        };
        if must_flush {
            let flush_started = Instant::now();
            output_file.sync_data().map_err(SpikeError::Storage)?;
            flush_duration += flush_started.elapsed();
        }
        if batch_boundary {
            if let Some(progress) = progress {
                progress.record_acknowledged(header.stream_index, position + 1);
            }
            channel.send(&chunk_index.to_be_bytes())?;
            record_batch_acknowledged(trace, header, position)?;
        }
    }
    Ok(flush_duration)
}

fn record_batch_acknowledged(
    trace: &TraceWriter,
    header: &SessionHeader,
    last_position: u64,
) -> Result<(), SpikeError> {
    let batch_number = last_position / u64::from(header.batch_chunks);
    for position in header.batch_first_position(batch_number)..=last_position {
        let chunk_index = header.stream_chunk_index(position);
        trace.record(
            &TraceEvent::builder()
                .event("chunkAcknowledged")
                .entry_index(0)
                .stream_index(header.stream_index)
                .chunk_index(chunk_index)
                .byte_count(u64::from(header.chunk_length(chunk_index)))
                .build(),
        )?;
    }
    Ok(())
}

fn digest_of_file(path: &Path) -> Result<[u8; 32], SpikeError> {
    let mut hasher = blake3::Hasher::new();
    hasher
        .update_reader(File::open(path).map_err(SpikeError::Storage)?)
        .map_err(SpikeError::Storage)?;
    Ok(*hasher.finalize().as_bytes())
}
