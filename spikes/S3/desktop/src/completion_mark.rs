use std::sync::Mutex;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Instant;

use crate::cpu_usage::CpuUsage;
use crate::error::SpikeError;

pub struct CompletionMark {
    unfinished_streams: AtomicUsize,
    mark: Mutex<Option<Result<(Instant, CpuUsage), SpikeError>>>,
}

impl CompletionMark {
    pub fn new(stream_count: usize) -> Self {
        let mark = if stream_count == 0 {
            Some(Self::sample())
        } else {
            None
        };
        Self {
            unfinished_streams: AtomicUsize::new(stream_count),
            mark: Mutex::new(mark),
        }
    }

    pub fn record_stream_finished(&self) {
        if self.unfinished_streams.fetch_sub(1, Ordering::SeqCst) == 1 {
            *self
                .mark
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner) = Some(Self::sample());
        }
    }

    pub fn take(&self) -> Result<(Instant, CpuUsage), SpikeError> {
        self.mark
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .take()
            .unwrap_or(Err(SpikeError::StreamsNotFinished))
    }

    fn sample() -> Result<(Instant, CpuUsage), SpikeError> {
        let instant = Instant::now();
        CpuUsage::sample().map(|usage| (instant, usage))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_mark_exists_only_after_the_last_stream_finished() {
        let mark = CompletionMark::new(3);

        mark.record_stream_finished();
        mark.record_stream_finished();
        assert!(matches!(mark.take(), Err(SpikeError::StreamsNotFinished)));
        mark.record_stream_finished();
        assert!(mark.take().is_ok());
    }
}
