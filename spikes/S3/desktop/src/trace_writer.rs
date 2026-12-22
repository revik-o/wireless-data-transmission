use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::sync::Mutex;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

use serde::Serialize;

use crate::error::SpikeError;

#[derive(Clone, Debug, Serialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct TraceEvent {
    event: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    entry_index: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    chunk_index: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    stream_index: Option<u16>,
    #[serde(skip_serializing_if = "Option::is_none")]
    byte_count: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    reason: Option<&'static str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    error_code: Option<&'static str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    attempt: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    delay_milliseconds: Option<u64>,
}

#[derive(Serialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
struct TraceLine<'a> {
    monotonic_milliseconds: u64,
    epoch_milliseconds: u64,
    implementation: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    transfer_identifier: Option<&'a str>,
    #[serde(flatten)]
    event: &'a TraceEvent,
}

pub struct TraceWriter {
    sink: Option<Mutex<std::fs::File>>,
    transfer_identifier: Option<String>,
    started: Instant,
}

#[bon::bon]
impl TraceWriter {
    pub fn disabled() -> Self {
        Self {
            sink: None,
            transfer_identifier: None,
            started: Instant::now(),
        }
    }

    #[builder]
    pub fn new(path: &Path, transfer_identifier: Option<String>) -> Result<Self, SpikeError> {
        let file = OpenOptions::new().create(true).append(true).open(path)?;
        Ok(Self {
            sink: Some(Mutex::new(file)),
            transfer_identifier,
            started: Instant::now(),
        })
    }

    pub fn record(&self, event: &TraceEvent) -> Result<(), SpikeError> {
        let Some(sink) = &self.sink else {
            return Ok(());
        };
        let epoch_milliseconds = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |elapsed| elapsed.as_millis() as u64);
        let mut line = serde_json::to_string(
            &TraceLine::builder()
                .monotonic_milliseconds(self.started.elapsed().as_millis() as u64)
                .epoch_milliseconds(epoch_milliseconds)
                .implementation("rust")
                .maybe_transfer_identifier(self.transfer_identifier.as_deref())
                .event(event)
                .build(),
        )?;
        line.push('\n');
        sink.lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .write_all(line.as_bytes())?;
        Ok(())
    }
}

impl TraceWriter {
    pub fn record_or_report(&self, event: &TraceEvent) {
        if let Err(error) = self.record(event) {
            eprintln!("s3-peer trace failure: {error}");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn trace_path(name: &str) -> std::path::PathBuf {
        std::env::temp_dir().join(format!("trace-{}-{name}", std::process::id()))
    }

    #[test]
    fn writes_one_json_object_per_line_with_the_schema_fields() {
        let path = trace_path("fields");
        let writer = TraceWriter::builder()
            .path(&path)
            .transfer_identifier("transfer-1".to_string())
            .build()
            .unwrap();

        writer
            .record(
                &TraceEvent::builder()
                    .event("chunkSent")
                    .chunk_index(7)
                    .stream_index(1)
                    .byte_count(1024)
                    .build(),
            )
            .unwrap();
        writer
            .record(&TraceEvent::builder().event("transferCompleted").build())
            .unwrap();

        let text = std::fs::read_to_string(&path).unwrap();
        std::fs::remove_file(&path).unwrap();
        let lines: Vec<serde_json::Value> = text
            .lines()
            .map(|line| serde_json::from_str(line).unwrap())
            .collect();
        assert_eq!(lines.len(), 2);
        assert_eq!(lines[0]["event"], "chunkSent");
        assert_eq!(lines[0]["implementation"], "rust");
        assert_eq!(lines[0]["transferIdentifier"], "transfer-1");
        assert_eq!(lines[0]["chunkIndex"], 7);
        assert_eq!(lines[0]["streamIndex"], 1);
        assert_eq!(lines[0]["byteCount"], 1024);
        assert!(lines[0]["epochMilliseconds"].as_u64().unwrap() > 0);
        assert!(lines[1].get("chunkIndex").is_none());
    }

    #[test]
    fn a_disabled_writer_records_nothing_and_succeeds() {
        let writer = TraceWriter::disabled();

        assert!(
            writer
                .record(&TraceEvent::builder().event("sessionOpened").build())
                .is_ok()
        );
    }
}
