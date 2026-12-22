use std::io::{Read, Write};
use std::net::{Shutdown, TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Duration;

use wdt_spike_s3::contract::{BYTES_PER_MEBIBYTE, RESUME_WINDOW};
use wdt_spike_s3::flush_mode::FlushMode;
use wdt_spike_s3::payload::payload_byte;
use wdt_spike_s3::receiver::run_receiver_traced;
use wdt_spike_s3::sender::{SenderSettings, run_sender};
use wdt_spike_s3::trace_writer::TraceWriter;

const TOTAL_BYTES: u64 = 32 * BYTES_PER_MEBIBYTE;
const CUT_AFTER_BYTES: u64 = 20 * BYTES_PER_MEBIBYTE;
const DIGEST_FRAME_BYTES: usize = 2 + 32 + 16;
const CHUNK_COUNT: usize = 32;

#[derive(Clone, Copy)]
enum CutPolicy {
    AfterForwardedBytes,
    InsteadOfDigestFrame,
}

struct CuttingProxy {
    policy: CutPolicy,
    upstream: String,
    forwarded_bytes: AtomicU64,
    has_cut: AtomicBool,
    open_streams: Mutex<Vec<TcpStream>>,
}

impl CuttingProxy {
    fn start(upstream: String, policy: CutPolicy) -> String {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap().to_string();
        let proxy = Arc::new(Self {
            policy,
            upstream,
            forwarded_bytes: AtomicU64::new(0),
            has_cut: AtomicBool::new(false),
            open_streams: Mutex::new(Vec::new()),
        });
        thread::spawn(move || {
            for client in listener.incoming().flatten() {
                proxy.pump_connection(client);
            }
        });
        address
    }

    fn pump_connection(self: &Arc<Self>, client: TcpStream) {
        let Ok(upstream) = TcpStream::connect(&self.upstream) else {
            return;
        };
        let mut streams = self.open_streams.lock().unwrap();
        streams.push(client.try_clone().unwrap());
        streams.push(upstream.try_clone().unwrap());
        drop(streams);
        for (source, destination, towards_client) in [
            (
                client.try_clone().unwrap(),
                upstream.try_clone().unwrap(),
                false,
            ),
            (upstream, client, true),
        ] {
            let proxy = Arc::clone(self);
            thread::spawn(move || proxy.pump(source, destination, towards_client));
        }
    }

    fn should_cut(&self, read: usize, towards_client: bool) -> bool {
        let is_cut_point = match self.policy {
            CutPolicy::AfterForwardedBytes => {
                self.forwarded_bytes
                    .fetch_add(read as u64, Ordering::SeqCst)
                    + read as u64
                    >= CUT_AFTER_BYTES
            }
            CutPolicy::InsteadOfDigestFrame => towards_client && read == DIGEST_FRAME_BYTES,
        };
        is_cut_point && !self.has_cut.swap(true, Ordering::SeqCst)
    }

    fn pump(&self, mut source: TcpStream, mut destination: TcpStream, towards_client: bool) {
        let mut buffer = vec![0u8; 64 * 1024];
        while let Ok(read) = source.read(&mut buffer) {
            if read == 0 {
                break;
            }
            if self.should_cut(read, towards_client) {
                for stream in self.open_streams.lock().unwrap().iter() {
                    let _ = stream.shutdown(Shutdown::Both);
                }
                break;
            }
            if destination.write_all(&buffer[..read]).is_err() {
                break;
            }
        }
        let _ = source.shutdown(Shutdown::Both);
        let _ = destination.shutdown(Shutdown::Both);
    }
}

fn scratch_path(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(format!("resume-{}-{name}", std::process::id()))
}

fn read_trace(path: &Path) -> Vec<serde_json::Value> {
    let text = std::fs::read_to_string(path).unwrap();
    let events = text
        .lines()
        .map(|line| serde_json::from_str(line).unwrap())
        .collect();
    std::fs::remove_file(path).unwrap();
    events
}

struct Outcome {
    sender_succeeded: bool,
    receiver_succeeded: bool,
    sender_events: Vec<serde_json::Value>,
    receiver_events: Vec<serde_json::Value>,
    output_path: PathBuf,
}

fn run_cut_transfer(
    name: &str,
    resumable: bool,
    policy: CutPolicy,
    resume_window: Duration,
) -> Outcome {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let proxy_address = CuttingProxy::start(listener.local_addr().unwrap().to_string(), policy);
    let output_path = scratch_path(&format!("{name}-output"));
    let receiver_trace_path = scratch_path(&format!("{name}-receiver"));
    let sender_trace_path = scratch_path(&format!("{name}-sender"));
    let receiver_trace = Arc::new(
        TraceWriter::builder()
            .path(&receiver_trace_path)
            .build()
            .unwrap(),
    );
    let receiver_output = output_path.clone();
    let receiver = thread::spawn(move || {
        run_receiver_traced(&listener, &receiver_output, &receiver_trace).is_ok()
    });
    let sender_succeeded = run_sender(
        &SenderSettings::builder()
            .address(proxy_address)
            .total_bytes(TOTAL_BYTES)
            .chunk_bytes(BYTES_PER_MEBIBYTE as u32)
            .stream_count(2)
            .batch_chunks(2)
            .flush_mode(FlushMode::Batch)
            .resumable(resumable)
            .trace(Arc::new(
                TraceWriter::builder()
                    .path(&sender_trace_path)
                    .build()
                    .unwrap(),
            ))
            .resume_window(resume_window)
            .build(),
    )
    .is_ok();
    let receiver_succeeded = receiver.join().unwrap();
    Outcome {
        sender_succeeded,
        receiver_succeeded,
        sender_events: read_trace(&sender_trace_path),
        receiver_events: read_trace(&receiver_trace_path),
        output_path,
    }
}

fn count(events: &[serde_json::Value], name: &str) -> usize {
    events.iter().filter(|event| event["event"] == name).count()
}

fn assert_terminal_event_is_last(events: &[serde_json::Value], name: &str) {
    let tail: Vec<String> = events
        .iter()
        .rev()
        .take(6)
        .map(|event| event.to_string())
        .collect();
    assert_eq!(count(events, name), 1, "last events: {tail:#?}");
    assert_eq!(
        events.last().unwrap()["event"],
        name,
        "last events: {tail:#?}"
    );
}

#[test]
fn resumes_after_the_connection_is_cut_and_delivers_the_payload() {
    let outcome = run_cut_transfer(
        "resumes",
        true,
        CutPolicy::AfterForwardedBytes,
        RESUME_WINDOW,
    );

    assert!(outcome.sender_succeeded);
    assert!(outcome.receiver_succeeded);
    let content = std::fs::read(&outcome.output_path).unwrap();
    std::fs::remove_file(&outcome.output_path).unwrap();
    assert_eq!(content.len() as u64, TOTAL_BYTES);
    assert!(
        content
            .iter()
            .enumerate()
            .all(|(index, byte)| *byte == payload_byte(index as u64))
    );
    assert!(count(&outcome.sender_events, "reconnectSucceeded") >= 1);
    assert!(count(&outcome.sender_events, "transferResumed") >= 1);
    assert!(count(&outcome.receiver_events, "transferResumed") >= 1);
    assert!(count(&outcome.sender_events, "chunkSent") < 2 * CHUNK_COUNT);
    assert_terminal_event_is_last(&outcome.sender_events, "transferCompleted");
    assert_terminal_event_is_last(&outcome.receiver_events, "transferCompleted");
}

#[test]
fn fails_with_one_terminal_event_per_side_when_resume_is_disabled() {
    let outcome = run_cut_transfer(
        "disabled",
        false,
        CutPolicy::AfterForwardedBytes,
        RESUME_WINDOW,
    );

    assert!(!outcome.sender_succeeded);
    assert!(!outcome.receiver_succeeded);
    assert_terminal_event_is_last(&outcome.sender_events, "transferFailed");
    assert_terminal_event_is_last(&outcome.receiver_events, "transferFailed");
    assert_eq!(count(&outcome.sender_events, "reconnectScheduled"), 0);
    std::fs::remove_file(&outcome.output_path).unwrap();
}

#[test]
fn a_cut_that_swallows_the_digest_leaves_the_sender_failing_after_the_receiver_completed() {
    let outcome = run_cut_transfer(
        "digest",
        true,
        CutPolicy::InsteadOfDigestFrame,
        Duration::from_secs(1),
    );

    assert!(outcome.receiver_succeeded);
    assert!(!outcome.sender_succeeded);
    assert_terminal_event_is_last(&outcome.receiver_events, "transferCompleted");
    assert_terminal_event_is_last(&outcome.sender_events, "transferFailed");
    assert_eq!(
        outcome.sender_events.last().unwrap()["errorCode"],
        "peerNotReachable"
    );
    std::fs::remove_file(&outcome.output_path).unwrap();
}

#[test]
fn a_first_connection_that_closes_before_the_header_does_not_fail_the_receiver() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap().to_string();
    drop(TcpStream::connect(&address).unwrap());
    let output_path = scratch_path("early-close-output");
    let receiver_output = output_path.clone();
    let receiver = thread::spawn(move || {
        run_receiver_traced(
            &listener,
            &receiver_output,
            &Arc::new(TraceWriter::disabled()),
        )
        .is_ok()
    });

    let sender_succeeded = run_sender(
        &SenderSettings::builder()
            .address(address)
            .total_bytes(4 * BYTES_PER_MEBIBYTE)
            .chunk_bytes(BYTES_PER_MEBIBYTE as u32)
            .stream_count(2)
            .batch_chunks(2)
            .flush_mode(FlushMode::Batch)
            .resumable(true)
            .build(),
    )
    .is_ok();

    assert!(sender_succeeded);
    assert!(receiver.join().unwrap());
    std::fs::remove_file(&output_path).unwrap();
}
