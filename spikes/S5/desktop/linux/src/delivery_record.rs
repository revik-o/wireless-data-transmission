use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::ffi::OsStrExt;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

use crate::spike_error::SpikeError;

pub const DATA_HOME_VARIABLE: &str = "XDG_DATA_HOME";
const RECORD_FOLDER_NAME: &str = "wdt-spike-s5";
const RECORD_FILE_NAME: &str = "deliveries.jsonl";

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum DeliverySource {
    Direct,
    Forwarded,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RecordedPath {
    pub display_text: String,
    pub bytes_hexadecimal: String,
}

impl RecordedPath {
    pub fn from_path(path: &Path) -> Self {
        let bytes = path.as_os_str().as_bytes();
        Self {
            display_text: String::from_utf8_lossy(bytes).into_owned(),
            bytes_hexadecimal: bytes.iter().map(|byte| format!("{byte:02x}")).collect(),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct DeliveryRecord {
    source: DeliverySource,
    process_identifier: u32,
    working_directory: String,
    paths: Vec<RecordedPath>,
}

impl DeliveryRecord {
    pub fn source(&self) -> DeliverySource {
        self.source
    }

    pub fn paths(&self) -> &[RecordedPath] {
        &self.paths
    }

    pub fn working_directory(&self) -> &str {
        &self.working_directory
    }
}

#[derive(Clone, Debug)]
pub struct DeliveryRecordFile {
    location: PathBuf,
}

impl DeliveryRecordFile {
    pub fn in_data_home(data_home: &Path) -> Self {
        Self {
            location: data_home.join(RECORD_FOLDER_NAME).join(RECORD_FILE_NAME),
        }
    }

    pub fn from_environment() -> Result<Self, SpikeError> {
        let data_home = std::env::var_os(DATA_HOME_VARIABLE)
            .ok_or(SpikeError::MissingEnvironmentVariable(DATA_HOME_VARIABLE))?;
        Ok(Self::in_data_home(Path::new(&data_home)))
    }

    pub fn append(&self, record: &DeliveryRecord) -> Result<(), SpikeError> {
        if let Some(folder) = self.location.parent() {
            std::fs::create_dir_all(folder)?;
        }
        let mut file = OpenOptions::new()
            .create(true)
            .append(true)
            .open(&self.location)?;
        let mut line = serde_json::to_vec(record)?;
        line.push(b'\n');
        file.write_all(&line)?;
        file.sync_data()?;
        Ok(())
    }

    pub fn read_all(&self) -> Result<Vec<DeliveryRecord>, SpikeError> {
        let content = match std::fs::read_to_string(&self.location) {
            Ok(content) => content,
            Err(failure) if failure.kind() == std::io::ErrorKind::NotFound => String::new(),
            Err(failure) => return Err(failure.into()),
        };
        content
            .lines()
            .map(|line| serde_json::from_str(line).map_err(SpikeError::from))
            .collect()
    }

    pub fn location(&self) -> &Path {
        &self.location
    }
}

#[cfg(test)]
mod tests {
    use std::path::{Path, PathBuf};

    use super::{DeliveryRecord, DeliveryRecordFile, DeliverySource, RecordedPath};

    fn unique_folder(label: &str) -> PathBuf {
        let folder =
            std::env::temp_dir().join(format!("s5-record-test-{label}-{}", std::process::id()));
        std::fs::create_dir_all(&folder).unwrap();
        folder
    }

    #[test]
    fn records_non_utf8_bytes_in_hexadecimal_next_to_the_display_text() {
        use std::os::unix::ffi::OsStrExt;

        let path = Path::new(std::ffi::OsStr::from_bytes(b"/a\xffb"));
        let recorded = RecordedPath::from_path(path);

        assert_eq!(recorded.bytes_hexadecimal, "2f61ff62");
        assert_eq!(recorded.display_text, "/a\u{fffd}b");
    }

    #[test]
    fn appends_and_reads_back_records_in_order() {
        let folder = unique_folder("order");
        let file = DeliveryRecordFile::in_data_home(&folder);
        for source in [DeliverySource::Direct, DeliverySource::Forwarded] {
            let record = DeliveryRecord::builder()
                .source(source)
                .process_identifier(7)
                .working_directory("/work".to_owned())
                .paths(vec![RecordedPath::from_path(Path::new("/a b"))])
                .build();
            file.append(&record).unwrap();
        }

        let records = file.read_all().unwrap();

        assert_eq!(records.len(), 2);
        assert_eq!(records[0].source(), DeliverySource::Direct);
        assert_eq!(records[1].source(), DeliverySource::Forwarded);
        assert_eq!(records[1].paths()[0].display_text, "/a b");
        std::fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn reads_an_absent_file_as_no_records() {
        let folder = unique_folder("absent");
        let file = DeliveryRecordFile::in_data_home(&folder);

        assert!(file.read_all().unwrap().is_empty());
        std::fs::remove_dir_all(folder).unwrap();
    }
}
