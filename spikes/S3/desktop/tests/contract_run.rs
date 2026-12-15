use std::net::TcpListener;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::thread;

use wdt_spike_s3::contract::BYTES_PER_MEBIBYTE;
use wdt_spike_s3::flush_mode::FlushMode;
use wdt_spike_s3::payload::payload_byte;
use wdt_spike_s3::receiver::run_receiver;
use wdt_spike_s3::run_report::RunReport;
use wdt_spike_s3::sender::{SenderSettings, run_sender};

const PEER_BINARY: &str = env!("CARGO_BIN_EXE_s3-peer");
const TOTAL_BYTES: u64 = 8 * BYTES_PER_MEBIBYTE;
const CHUNK_BYTES: u32 = BYTES_PER_MEBIBYTE as u32;

struct OutputFile {
    path: PathBuf,
}

impl OutputFile {
    fn named(name: &str) -> Self {
        Self {
            path: output_path(name),
        }
    }
}

impl Drop for OutputFile {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.path);
    }
}

fn output_path(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR"))
        .join(format!("wdt-s3-test-{}-{name}", std::process::id()))
}

fn run_pair(
    name: &str,
    total_bytes: u64,
    chunk_bytes: u32,
    stream_count: u16,
    batch_chunks: u32,
    flush_mode: FlushMode,
) -> (RunReport, RunReport, OutputFile) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap().to_string();
    let output = OutputFile::named(name);
    let receiver_path = output.path.clone();
    let receiver = thread::spawn(move || run_receiver(&listener, &receiver_path));
    let sender_report = run_sender(
        &SenderSettings::builder()
            .address(address)
            .total_bytes(total_bytes)
            .chunk_bytes(chunk_bytes)
            .stream_count(stream_count)
            .batch_chunks(batch_chunks)
            .flush_mode(flush_mode)
            .build(),
    )
    .unwrap();
    let receiver_report = receiver.join().unwrap().unwrap();
    (sender_report, receiver_report, output)
}

fn assert_file_matches_payload(path: &Path, total_bytes: u64) {
    let content = std::fs::read(path).unwrap();
    assert_eq!(content.len() as u64, total_bytes);
    for (index, byte) in content.iter().enumerate() {
        assert_eq!(*byte, payload_byte(index as u64), "byte {index}");
    }
}

#[test]
fn two_streams_with_flush_per_chunk_deliver_the_payload() {
    let (sender, receiver, output) =
        run_pair("chunk", TOTAL_BYTES, CHUNK_BYTES, 2, 1, FlushMode::Chunk);

    assert_file_matches_payload(&output.path, TOTAL_BYTES);
    assert_eq!(sender.total_bytes, TOTAL_BYTES);
    assert_eq!(receiver.streams, 2);
    assert_eq!(receiver.flush, FlushMode::Chunk);
    assert!(receiver.flush_milliseconds > 0.0);
    assert_eq!(sender.flush_milliseconds, 0.0);
}

#[test]
fn two_streams_with_flush_per_batch_deliver_the_payload() {
    let (_sender, receiver, output) =
        run_pair("batch", TOTAL_BYTES, CHUNK_BYTES, 2, 2, FlushMode::Batch);

    assert_file_matches_payload(&output.path, TOTAL_BYTES);
    assert_eq!(receiver.batch, 2);
    assert_eq!(receiver.flush, FlushMode::Batch);
}

#[test]
fn flush_mode_none_never_syncs() {
    let (_sender, receiver, output) =
        run_pair("none", TOTAL_BYTES, CHUNK_BYTES, 2, 4, FlushMode::None);

    assert_file_matches_payload(&output.path, TOTAL_BYTES);
    assert_eq!(receiver.flush_milliseconds, 0.0);
}

#[test]
fn a_short_last_chunk_and_more_streams_than_chunks_are_handled() {
    let total_bytes = 2 * u64::from(CHUNK_BYTES) + 12_345;

    let (_sender, _receiver, output) =
        run_pair("short", total_bytes, CHUNK_BYTES, 4, 3, FlushMode::Batch);

    assert_file_matches_payload(&output.path, total_bytes);
}

#[test]
fn a_single_stream_delivers_the_payload() {
    let (_sender, _receiver, output) =
        run_pair("single", TOTAL_BYTES, CHUNK_BYTES, 1, 8, FlushMode::Batch);

    assert_file_matches_payload(&output.path, TOTAL_BYTES);
}

#[test]
fn the_peer_processes_print_one_json_line_and_ok() {
    let output = OutputFile::named("process");
    let mut receiver = Command::new(PEER_BINARY)
        .args(["receive", "--listen", "127.0.0.1:0", "--output"])
        .arg(&output.path)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let mut standard_error = std::io::BufReader::new(receiver.stderr.take().unwrap());
    let mut announcement = String::new();
    std::io::BufRead::read_line(&mut standard_error, &mut announcement).unwrap();
    let address = announcement
        .trim()
        .strip_prefix("listening ")
        .unwrap()
        .to_string();

    let sender_output = Command::new(PEER_BINARY)
        .args([
            "send",
            "--connect",
            &address,
            "--total-mebibytes",
            "8",
            "--chunk-mebibytes",
            "1",
            "--streams",
            "2",
            "--batch",
            "2",
            "--flush",
            "batch",
        ])
        .output()
        .unwrap();
    let receiver_output = receiver.wait_with_output().unwrap();

    assert!(sender_output.status.success());
    assert!(receiver_output.status.success());
    for (output, role) in [
        (sender_output.stdout, "send"),
        (receiver_output.stdout, "receive"),
    ] {
        let text = String::from_utf8(output).unwrap();
        let lines: Vec<&str> = text.lines().collect();
        assert_eq!(lines.len(), 2, "output was {text:?}");
        assert_eq!(lines[1], "ok");
        let value: serde_json::Value = serde_json::from_str(lines[0]).unwrap();
        assert_eq!(value["role"], role);
        assert_eq!(value["totalBytes"], TOTAL_BYTES);
        assert_eq!(value["chunkBytes"], u64::from(CHUNK_BYTES));
        assert_eq!(value["streams"], 2);
        assert_eq!(value["batch"], 2);
        assert_eq!(value["flush"], "batch");
        assert!(value["digestMilliseconds"].as_f64().unwrap() >= 0.0);
        assert_eq!(value.as_object().unwrap().len(), 12);
    }
    assert_file_matches_payload(&output.path, TOTAL_BYTES);
}

#[test]
fn the_sender_process_fails_when_nothing_listens() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap().to_string();
    drop(listener);

    let output = Command::new(PEER_BINARY)
        .args([
            "send",
            "--connect",
            &address,
            "--total-mebibytes",
            "1",
            "--chunk-mebibytes",
            "1",
            "--streams",
            "1",
            "--batch",
            "1",
            "--flush",
            "none",
        ])
        .output()
        .unwrap();

    assert!(!output.status.success());
    assert!(output.stdout.is_empty());
}
