use serde::Serialize;

use crate::contract::BYTES_PER_MEBIBYTE;
use crate::cpu_usage::CpuMilliseconds;
use crate::error::SpikeError;
use crate::flush_mode::FlushMode;
use crate::session_header::SessionHeader;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum PeerRole {
    Send,
    Receive,
}

#[derive(Clone, Debug, Serialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct RunReport {
    pub role: PeerRole,
    pub total_bytes: u64,
    pub chunk_bytes: u32,
    pub streams: u16,
    pub batch: u32,
    pub flush: FlushMode,
    pub wall_milliseconds: f64,
    pub mebibytes_per_second: f64,
    pub user_cpu_milliseconds: u64,
    pub system_cpu_milliseconds: u64,
    pub flush_milliseconds: f64,
    pub digest_milliseconds: f64,
}

impl RunReport {
    pub fn from_measurements(
        role: PeerRole,
        header: &SessionHeader,
        wall_seconds: f64,
        cpu: CpuMilliseconds,
        flush_seconds: f64,
        digest_seconds: f64,
    ) -> Self {
        let mebibytes = header.total_bytes as f64 / BYTES_PER_MEBIBYTE as f64;
        RunReport::builder()
            .role(role)
            .total_bytes(header.total_bytes)
            .chunk_bytes(header.chunk_bytes)
            .streams(header.stream_count)
            .batch(header.batch_chunks)
            .flush(header.flush_mode)
            .wall_milliseconds(round_to_thousandths(wall_seconds * 1000.0))
            .mebibytes_per_second(round_to_thousandths(mebibytes / wall_seconds))
            .user_cpu_milliseconds(cpu.user)
            .system_cpu_milliseconds(cpu.system)
            .flush_milliseconds(round_to_thousandths(flush_seconds * 1000.0))
            .digest_milliseconds(round_to_thousandths(digest_seconds * 1000.0))
            .build()
    }

    pub fn to_json_line(&self) -> Result<String, SpikeError> {
        Ok(serde_json::to_string(self)?)
    }
}

fn round_to_thousandths(value: f64) -> f64 {
    (value * 1000.0).round() / 1000.0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn serializes_with_the_contract_field_names() {
        let header = SessionHeader::builder()
            .total_bytes(1 << 30)
            .chunk_bytes(4 << 20)
            .stream_count(2)
            .stream_index(0)
            .batch_chunks(8)
            .flush_mode(FlushMode::Chunk)
            .build();
        let report = RunReport::from_measurements(
            PeerRole::Receive,
            &header,
            2.0,
            CpuMilliseconds {
                user: 120,
                system: 340,
            },
            0.25,
            0.5,
        );

        let value: serde_json::Value =
            serde_json::from_str(&report.to_json_line().unwrap()).unwrap();

        assert_eq!(value["role"], "receive");
        assert_eq!(value["totalBytes"], 1u64 << 30);
        assert_eq!(value["chunkBytes"], 4u64 << 20);
        assert_eq!(value["streams"], 2);
        assert_eq!(value["batch"], 8);
        assert_eq!(value["flush"], "chunk");
        assert_eq!(value["wallMilliseconds"], 2000.0);
        assert_eq!(value["mebibytesPerSecond"], 512.0);
        assert_eq!(value["userCpuMilliseconds"], 120);
        assert_eq!(value["systemCpuMilliseconds"], 340);
        assert_eq!(value["flushMilliseconds"], 250.0);
        assert_eq!(value["digestMilliseconds"], 500.0);
        assert_eq!(value.as_object().unwrap().len(), 12);
    }
}
