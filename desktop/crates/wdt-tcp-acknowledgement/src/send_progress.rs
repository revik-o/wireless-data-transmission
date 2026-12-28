#[derive(Clone, Copy, bon::Builder)]
pub(crate) struct SendProgress {
    bytes_in_flight: u32,
    bytes_out: u64,
    retransmitted_bytes: u32,
}

impl SendProgress {
    pub(crate) fn has_everything_acknowledged(self, written_bytes: u64) -> bool {
        let bytes_sent_once = self.bytes_out.saturating_sub(u64::from(self.retransmitted_bytes));
        self.bytes_in_flight == 0 && bytes_sent_once >= written_bytes
    }
}

#[cfg(test)]
mod tests {
    use super::SendProgress;

    #[test]
    fn everything_is_acknowledged_only_with_nothing_in_flight_and_every_written_byte_sent() {
        for (bytes_in_flight, bytes_out, retransmitted_bytes, is_acknowledged) in [
            (0, 100, 0, true),
            (0, 101, 0, true),
            (0, 99, 0, false),
            (1, 100, 0, false),
            (1, 99, 0, false),
            (0, 118, 18, true),
            (0, 117, 18, false),
            (0, 17, 18, false),
        ] {
            let progress = SendProgress::builder()
                .bytes_in_flight(bytes_in_flight)
                .bytes_out(bytes_out)
                .retransmitted_bytes(retransmitted_bytes)
                .build();

            assert_eq!(
                progress.has_everything_acknowledged(100),
                is_acknowledged,
                "{bytes_in_flight} in flight, {bytes_out} sent, {retransmitted_bytes} of them again"
            );
        }
    }
}
