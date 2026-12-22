use std::net::TcpStream;
use std::sync::Arc;
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

use crate::acknowledgement_window::AcknowledgementWindow;
use crate::chunk_header::ChunkHeader;
use crate::completion_mark::CompletionMark;
use crate::contract::{
    ACKNOWLEDGEMENT_BYTES, DIGEST_BYTES, MAXIMUM_PLAINTEXT_BYTES, MAXIMUM_UNACKNOWLEDGED_BATCHES,
    RECONNECT_INITIAL_DELAY, RECONNECT_MAXIMUM_DELAY, RESUME_POSITION_BYTES, RESUME_WINDOW,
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
use crate::trace_writer::{TraceEvent, TraceWriter};

#[derive(Clone, bon::Builder)]
pub struct SenderSettings {
    pub address: String,
    pub total_bytes: u64,
    pub chunk_bytes: u32,
    pub stream_count: u16,
    pub batch_chunks: u32,
    pub flush_mode: FlushMode,
    #[builder(default)]
    pub resumable: bool,
    #[builder(default = Arc::new(TraceWriter::disabled()))]
    pub trace: Arc<TraceWriter>,
    #[builder(default = RESUME_WINDOW)]
    pub resume_window: Duration,
}

type Session = (SecureChannel<TcpStream>, u64);

pub fn run_sender(settings: &SenderSettings) -> Result<RunReport, SpikeError> {
    let outcome = send_transfer(settings);
    let terminal_event = match &outcome {
        Ok(_) => TraceEvent::builder().event("transferCompleted").build(),
        Err(error) => TraceEvent::builder()
            .event("transferFailed")
            .error_code(error.trace_code())
            .build(),
    };
    settings.trace.record_or_report(&terminal_event);
    outcome
}

fn send_transfer(settings: &SenderSettings) -> Result<RunReport, SpikeError> {
    let expected = expected_digest(settings.total_bytes);
    let cpu_before = CpuUsage::sample()?;
    let started = Instant::now();
    let completion_mark = Arc::new(CompletionMark::new(usize::from(settings.stream_count)));
    let workers: Vec<JoinHandle<Result<Option<Vec<u8>>, SpikeError>>> = (0..settings.stream_count)
        .map(|stream_index| {
            let address = settings.address.clone();
            let header = stream_header(settings, stream_index);
            let completion_mark = Arc::clone(&completion_mark);
            let trace = Arc::clone(&settings.trace);
            let resume_window = settings.resume_window;
            thread::spawn(move || {
                send_stream(&address, header, &completion_mark, &trace, resume_window)
            })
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
    Ok(RunReport::from_measurements(
        PeerRole::Send,
        &stream_header(settings, 0),
        wall_seconds,
        cpu,
        0.0,
        digest_seconds,
    ))
}

fn stream_header(settings: &SenderSettings, stream_index: u16) -> SessionHeader {
    SessionHeader::builder()
        .total_bytes(settings.total_bytes)
        .chunk_bytes(settings.chunk_bytes)
        .stream_count(settings.stream_count)
        .stream_index(stream_index)
        .batch_chunks(settings.batch_chunks)
        .flush_mode(settings.flush_mode)
        .resumable(settings.resumable)
        .build()
}

fn stream_event(event: &'static str, header: &SessionHeader) -> TraceEvent {
    TraceEvent::builder()
        .event(event)
        .entry_index(0)
        .stream_index(header.stream_index)
        .build()
}

fn send_stream(
    address: &str,
    header: SessionHeader,
    completion_mark: &CompletionMark,
    trace: &TraceWriter,
    resume_window: Duration,
) -> Result<Option<Vec<u8>>, SpikeError> {
    let mut session = open_first_session(address, &header, trace, resume_window)?;
    let mut finished_recorded = false;
    loop {
        let (channel, start_position) = &mut session;
        match send_over_connection(
            channel,
            &header,
            *start_position,
            (completion_mark, &mut finished_recorded),
            trace,
        ) {
            Ok(digest) => {
                trace.record(
                    &TraceEvent::builder()
                        .event("sessionClosed")
                        .stream_index(header.stream_index)
                        .reason("completed")
                        .build(),
                )?;
                return Ok(digest);
            }
            Err(error) if header.resumable && error.is_connection_loss() => {
                trace.record(
                    &TraceEvent::builder()
                        .event("sessionClosed")
                        .stream_index(header.stream_index)
                        .reason("connectionLost")
                        .build(),
                )?;
                session = reconnect(address, &header, trace, resume_window)?;
            }
            Err(error) => return Err(error),
        }
    }
}

fn reconnect(
    address: &str,
    header: &SessionHeader,
    trace: &TraceWriter,
    resume_window: Duration,
) -> Result<Session, SpikeError> {
    let deadline = Instant::now() + resume_window;
    let mut delay = RECONNECT_INITIAL_DELAY;
    let mut attempt = 0u32;
    loop {
        attempt += 1;
        trace.record(
            &TraceEvent::builder()
                .event("reconnectScheduled")
                .stream_index(header.stream_index)
                .attempt(attempt)
                .delay_milliseconds(delay.as_millis() as u64)
                .build(),
        )?;
        thread::sleep(delay);
        match open_session(address, header, trace) {
            Ok(session) => {
                trace.record(&stream_event("reconnectSucceeded", header))?;
                trace.record(&stream_event("transferResumed", header))?;
                return Ok(session);
            }
            Err(error) if error.is_connection_loss() && Instant::now() < deadline => {
                delay = (delay * 2).min(RECONNECT_MAXIMUM_DELAY);
            }
            Err(error) if error.is_connection_loss() => {
                return Err(SpikeError::ResumeWindowElapsed);
            }
            Err(error) => return Err(error),
        }
    }
}

fn open_first_session(
    address: &str,
    header: &SessionHeader,
    trace: &TraceWriter,
    resume_window: Duration,
) -> Result<Session, SpikeError> {
    let stream = connect_stream(address)?;
    match establish_session(stream, header, trace) {
        Err(error) if header.resumable && error.is_connection_loss() => {
            trace.record(
                &TraceEvent::builder()
                    .event("sessionClosed")
                    .stream_index(header.stream_index)
                    .reason("connectionLost")
                    .build(),
            )?;
            reconnect(address, header, trace, resume_window)
        }
        outcome => outcome,
    }
}

fn open_session(
    address: &str,
    header: &SessionHeader,
    trace: &TraceWriter,
) -> Result<Session, SpikeError> {
    establish_session(connect_stream(address)?, header, trace)
}

fn establish_session(
    stream: TcpStream,
    header: &SessionHeader,
    trace: &TraceWriter,
) -> Result<Session, SpikeError> {
    trace.record(&stream_event("sessionOpened", header))?;
    let mut channel = perform_handshake(
        stream,
        build_fresh_handshake_state(HandshakeRole::Initiator)?,
    )?;
    trace.record(&stream_event("handshakeCompleted", header))?;
    channel.send(&header.encode())?;
    let start_position = if header.resumable {
        receive_resume_position(&mut channel, header)?
    } else {
        0
    };
    Ok((channel, start_position))
}

fn receive_resume_position(
    channel: &mut SecureChannel<TcpStream>,
    header: &SessionHeader,
) -> Result<u64, SpikeError> {
    let message = channel.receive()?;
    let bytes: [u8; RESUME_POSITION_BYTES] =
        message
            .try_into()
            .map_err(|_| SpikeError::UnexpectedMessageLength {
                description: "resume position",
                received_length: message.len(),
                expected_length: RESUME_POSITION_BYTES,
            })?;
    header.validate_resume_position(u64::from_be_bytes(bytes))
}

fn send_over_connection(
    channel: &mut SecureChannel<TcpStream>,
    header: &SessionHeader,
    start_position: u64,
    (completion_mark, finished_recorded): (&CompletionMark, &mut bool),
    trace: &TraceWriter,
) -> Result<Option<Vec<u8>>, SpikeError> {
    let pattern = PayloadPattern::new();
    let mut chunk_buffer = vec![0u8; header.chunk_bytes as usize];
    let mut window = AcknowledgementWindow::starting_at_batch(
        MAXIMUM_UNACKNOWLEDGED_BATCHES,
        start_position / u64::from(header.batch_chunks),
    );
    for position in start_position..header.stream_chunk_count() {
        if position % u64::from(header.batch_chunks) == 0 {
            while window.is_full() {
                await_acknowledgement(channel, header, &mut window, trace)?;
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
        trace.record(
            &TraceEvent::builder()
                .event("chunkSent")
                .entry_index(0)
                .stream_index(header.stream_index)
                .chunk_index(chunk_index)
                .byte_count(u64::from(chunk_length))
                .build(),
        )?;
        if header.is_batch_boundary(position) {
            window.record_batch_sent();
        }
    }
    while window.has_unacknowledged_batches() {
        await_acknowledgement(channel, header, &mut window, trace)?;
    }
    if !*finished_recorded {
        completion_mark.record_stream_finished();
        *finished_recorded = true;
    }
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

fn await_acknowledgement(
    channel: &mut SecureChannel<TcpStream>,
    header: &SessionHeader,
    window: &mut AcknowledgementWindow,
    trace: &TraceWriter,
) -> Result<(), SpikeError> {
    let batch_number = window.next_acknowledged_batch();
    receive_acknowledgement(channel, header, batch_number)?;
    window.record_batch_acknowledged();
    let first_position = header.batch_first_position(batch_number);
    for position in first_position..=header.batch_last_position(batch_number) {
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

fn receive_acknowledgement(
    channel: &mut SecureChannel<TcpStream>,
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
