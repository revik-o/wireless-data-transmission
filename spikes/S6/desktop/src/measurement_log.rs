use std::fs::{File, OpenOptions};
use std::io::Write;
use std::sync::Mutex;
use std::time::Instant;

use serde_json::{Value, json};

use crate::error::WindowChromeError;

pub const MEASUREMENT_LOG_VARIABLE: &str = "S6_LOG";

pub struct MeasurementLog {
    started_at: Instant,
    file: Mutex<Option<File>>,
}

impl MeasurementLog {
    pub fn from_environment() -> Result<MeasurementLog, WindowChromeError> {
        let file = match std::env::var_os(MEASUREMENT_LOG_VARIABLE) {
            Some(path) => Some(OpenOptions::new().create(true).append(true).open(path)?),
            None => None,
        };
        Ok(MeasurementLog {
            started_at: Instant::now(),
            file: Mutex::new(file),
        })
    }

    pub fn record(&self, kind: &str, detail: Value) -> Result<(), WindowChromeError> {
        let line = json!({
            "elapsedMilliseconds": self.started_at.elapsed().as_millis(),
            "kind": kind,
            "detail": detail,
        });
        let Ok(mut guard) = self.file.lock() else {
            return Ok(());
        };
        match guard.as_mut() {
            Some(file) => writeln!(file, "{line}")?,
            None => println!("{line}"),
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn writes_one_json_line_per_record_to_the_file() {
        let path = std::env::temp_dir().join(format!("s6-log-{}.jsonl", std::process::id()));
        let _ = std::fs::remove_file(&path);
        let log = MeasurementLog {
            started_at: Instant::now(),
            file: Mutex::new(Some(
                OpenOptions::new()
                    .create(true)
                    .append(true)
                    .open(&path)
                    .unwrap(),
            )),
        };
        log.record("resized", json!({"isMaximized": true})).unwrap();
        log.record("moved", json!({})).unwrap();
        let contents = std::fs::read_to_string(&path).unwrap();
        let lines: Vec<Value> = contents
            .lines()
            .map(|line| serde_json::from_str(line).unwrap())
            .collect();
        assert_eq!(lines.len(), 2);
        assert_eq!(lines[0]["kind"], "resized");
        assert_eq!(lines[0]["detail"]["isMaximized"], true);
        std::fs::remove_file(&path).unwrap();
    }
}
