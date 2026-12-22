use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Condvar, Mutex, MutexGuard};
use std::time::Duration;

use crate::error::SpikeError;

#[derive(bon::Builder)]
struct ProgressState {
    acknowledged_positions: Vec<u64>,
    finished_streams: Vec<bool>,
    #[builder(default)]
    flush_duration: Duration,
    #[builder(default)]
    digest_delivered: bool,
}

pub struct ConnectionGuard {
    progress: Arc<ResumeProgress>,
}

impl Drop for ConnectionGuard {
    fn drop(&mut self) {
        self.progress
            .active_connections
            .fetch_sub(1, Ordering::SeqCst);
    }
}

pub struct ResumeProgress {
    state: Mutex<ProgressState>,
    changed: Condvar,
    active_connections: AtomicUsize,
}

impl ResumeProgress {
    pub fn new(stream_count: usize) -> Self {
        Self {
            state: Mutex::new(
                ProgressState::builder()
                    .acknowledged_positions(vec![0; stream_count])
                    .finished_streams(vec![false; stream_count])
                    .build(),
            ),
            changed: Condvar::new(),
            active_connections: AtomicUsize::new(0),
        }
    }

    fn locked(&self) -> MutexGuard<'_, ProgressState> {
        self.state
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }

    pub fn acknowledged_position(&self, stream_index: u16) -> u64 {
        self.locked().acknowledged_positions[usize::from(stream_index)]
    }

    pub fn record_acknowledged(&self, stream_index: u16, position: u64) {
        let mut state = self.locked();
        let slot = &mut state.acknowledged_positions[usize::from(stream_index)];
        *slot = (*slot).max(position);
    }

    pub fn add_flush_duration(&self, duration: Duration) {
        self.locked().flush_duration += duration;
    }

    pub fn flush_duration(&self) -> Duration {
        self.locked().flush_duration
    }

    pub fn record_stream_finished(&self, stream_index: u16) -> bool {
        let mut state = self.locked();
        let newly_finished = !state.finished_streams[usize::from(stream_index)];
        state.finished_streams[usize::from(stream_index)] = true;
        self.changed.notify_all();
        newly_finished
    }

    pub fn await_all_streams_finished(&self, timeout: Duration) -> Result<(), SpikeError> {
        let state = self.locked();
        let (_state, wait_result) = self
            .changed
            .wait_timeout_while(state, timeout, |state| {
                !state.finished_streams.iter().all(|finished| *finished)
            })
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if wait_result.timed_out() {
            Err(SpikeError::ResumeWindowElapsed)
        } else {
            Ok(())
        }
    }

    pub fn record_digest_delivered(&self) {
        self.locked().digest_delivered = true;
    }

    pub fn is_digest_delivered(&self) -> bool {
        self.locked().digest_delivered
    }

    pub fn open_connection(self: &Arc<Self>) -> ConnectionGuard {
        self.active_connections.fetch_add(1, Ordering::SeqCst);
        ConnectionGuard {
            progress: Arc::clone(self),
        }
    }

    pub fn has_active_connections(&self) -> bool {
        self.active_connections.load(Ordering::SeqCst) > 0
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn acknowledged_positions_only_move_forward() {
        let progress = ResumeProgress::new(2);

        progress.record_acknowledged(1, 8);
        progress.record_acknowledged(1, 4);

        assert_eq!(progress.acknowledged_position(1), 8);
        assert_eq!(progress.acknowledged_position(0), 0);
    }

    #[test]
    fn waiting_succeeds_once_every_stream_finished() {
        let progress = ResumeProgress::new(2);
        assert!(progress.record_stream_finished(0));
        assert!(!progress.record_stream_finished(0));
        progress.record_stream_finished(1);

        assert!(
            progress
                .await_all_streams_finished(Duration::from_secs(1))
                .is_ok()
        );
    }

    #[test]
    fn waiting_fails_when_a_stream_never_finishes() {
        let progress = ResumeProgress::new(2);
        progress.record_stream_finished(0);

        assert!(matches!(
            progress.await_all_streams_finished(Duration::from_millis(20)),
            Err(SpikeError::ResumeWindowElapsed)
        ));
    }

    #[test]
    fn a_panicking_connection_thread_still_releases_its_guard() {
        let progress = Arc::new(ResumeProgress::new(1));
        let guard = progress.open_connection();

        let outcome = std::thread::spawn(move || {
            let _guard = guard;
            panic!("connection thread failure");
        })
        .join();

        assert!(outcome.is_err());
        assert!(!progress.has_active_connections());
    }

    #[test]
    fn tracks_active_connections_until_the_guard_is_dropped() {
        let progress = Arc::new(ResumeProgress::new(1));
        assert!(!progress.has_active_connections());

        let guard = progress.open_connection();
        assert!(progress.has_active_connections());
        drop(guard);
        assert!(!progress.has_active_connections());
    }
}
