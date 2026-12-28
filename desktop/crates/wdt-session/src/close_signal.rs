use tokio::sync::watch;
use tokio::time::Instant;
use wdt_protocol::{ErrorCode, ProtocolTimeouts, Record};

use crate::{ClosingStranger, DisplacementSignal, RecordCodec, RecordWithdrawal, SessionEndReason, SessionStanding};

#[derive(Clone)]
pub(crate) enum CloseMode {
    Graceful(Option<Record>),
    Revocation,
    PeerEnded,
    Abort,
}

impl CloseMode {
    fn rank(&self) -> u8 {
        match self {
            Self::Graceful(_) => 0,
            Self::Revocation => 1,
            Self::PeerEnded => 2,
            Self::Abort => 3,
        }
    }

    pub(crate) fn after(reason: &SessionEndReason) -> Self {
        match reason {
            SessionEndReason::Failed(_) | SessionEndReason::Superseded => Self::Abort,
            SessionEndReason::PeerClosed => Self::PeerEnded,
            SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer) => Self::Revocation,
            SessionEndReason::RefusedLocally(code) => Self::Graceful(RecordCodec::error_record(*code).ok()),
            SessionEndReason::ClosedLocally
            | SessionEndReason::BindingDeadlineMissed
            | SessionEndReason::PairingFinished => Self::Graceful(None),
        }
    }
}

struct CloseState {
    mode: CloseMode,
    requested_at: Instant,
    is_asked_by_owner: bool,
    is_transfer_cancel_due: bool,
}

#[derive(Clone, bon::Builder)]
pub(crate) struct CloseSignal {
    #[builder(skip)]
    state: watch::Sender<Option<CloseState>>,
    standing: SessionStanding,
    displacement: Option<DisplacementSignal>,
    stranger: Option<ClosingStranger>,
}

impl CloseSignal {
    pub(crate) fn request(&self, mode: CloseMode) {
        self.merge(mode, false);
    }

    pub(crate) fn request_by_owner(&self, mode: CloseMode) {
        self.merge(mode, true);
    }

    fn merge(&self, mode: CloseMode, is_asked_by_owner: bool) {
        let mode = match mode {
            CloseMode::Graceful(last_record) => self.graceful_mode_now(last_record),
            other => other,
        };
        self.state.send_modify(|current| {
            if let Some(state) = current {
                state.is_asked_by_owner |= is_asked_by_owner;
                if mode.rank() > state.mode.rank() {
                    state.mode = mode;
                }
            } else {
                let is_transfer_cancel_due = matches!(mode, CloseMode::Revocation);
                let is_socket_held = matches!(mode, CloseMode::Graceful(_) | CloseMode::Revocation);
                if let (true, Some(stranger)) = (is_socket_held, &self.stranger) {
                    stranger.begin();
                }
                *current = Some(CloseState {
                    mode,
                    requested_at: Instant::now(),
                    is_asked_by_owner,
                    is_transfer_cancel_due,
                });
            }
        });
    }

    fn graceful_mode_now(&self, last_record: Option<Record>) -> CloseMode {
        let displaced = self
            .displacement
            .as_ref()
            .and_then(DisplacementSignal::try_displaced)
            .map(|displacement| CloseMode::after(&RecordWithdrawal::reason_of_displacement(displacement)));
        match displaced {
            Some(CloseMode::Abort) => CloseMode::Abort,
            _ if self.standing.is_lost() => CloseMode::Revocation,
            Some(mode) => mode,
            None => CloseMode::Graceful(last_record),
        }
    }

    pub(crate) fn while_open<Output>(&self, action: impl FnOnce() -> Output) -> Option<Output> {
        let state = self.state.borrow();
        state.is_none().then(action)
    }

    pub(crate) fn is_transfer_cancel_due(&self) -> bool {
        self.state
            .borrow()
            .as_ref()
            .is_some_and(|state| state.is_transfer_cancel_due)
    }

    pub(crate) fn mode(&self) -> Option<CloseMode> {
        self.state.borrow().as_ref().map(|state| state.mode.clone())
    }

    pub(crate) fn is_requested(&self) -> bool {
        self.state.borrow().is_some()
    }

    pub(crate) fn is_asked_by_owner(&self) -> bool {
        self.state
            .borrow()
            .as_ref()
            .is_some_and(|state| state.is_asked_by_owner)
    }

    pub(crate) fn is_of_a_stranger(&self) -> bool {
        self.stranger.is_some()
    }

    pub(crate) fn is_evicted(&self) -> bool {
        self.stranger.as_ref().is_some_and(ClosingStranger::is_evicted)
    }

    pub(crate) async fn evicted(&self) {
        match &self.stranger {
            Some(stranger) => stranger.evicted().await,
            None => std::future::pending().await,
        }
    }

    pub(crate) fn end_closing(&self) {
        if let Some(stranger) = &self.stranger {
            stranger.end();
        }
    }

    pub(crate) async fn requested(&self) {
        let _ = self.state.subscribe().wait_for(Option::is_some).await;
    }

    pub(crate) async fn cuts_the_write(&self) {
        let mut state = self.state.subscribe();
        let is_cutting = |state: &Option<CloseState>| {
            state
                .as_ref()
                .is_some_and(|state| matches!(state.mode, CloseMode::PeerEnded | CloseMode::Abort))
        };
        tokio::select! {
            _ = state.wait_for(is_cutting) => {}
            () = self.evicted() => {}
        }
    }

    pub(crate) async fn write_time_passed(&self, write_started_at: Instant) {
        self.requested().await;
        if let Some(deadline) = self.write_deadline(write_started_at) {
            tokio::time::sleep_until(deadline).await;
        }
    }

    fn write_deadline(&self, write_started_at: Instant) -> Option<Instant> {
        self.state.borrow().as_ref().map(|state| {
            let record_ends_at =
                write_started_at.max(state.requested_at) + ProtocolTimeouts::RECORD_WRITE_AFTER_CLOSE_REQUEST;
            record_ends_at.min(state.requested_at + ProtocolTimeouts::ALL_WRITING_AFTER_CLOSE_REQUEST)
        })
    }
}

#[cfg(test)]
mod tests {
    use wdt_crypto::DeviceFingerprint;

    use super::{CloseMode, CloseSignal};
    use crate::test_support::FakeTrustView;
    use crate::{PeerStanding, SessionStanding};

    fn close_signal() -> CloseSignal {
        let standing = SessionStanding::builder()
            .trust_view(FakeTrustView::arc())
            .remote_fingerprint(DeviceFingerprint::of_public_key(&[1; 32]))
            .admitted_standing(PeerStanding::Unknown)
            .identity_generation(0)
            .revocation_count(0)
            .build();
        CloseSignal::builder().standing(standing).build()
    }

    #[test]
    fn nothing_is_done_for_an_open_session_once_its_close_is_requested() {
        let close = close_signal();
        assert_eq!(close.while_open(|| 1), Some(1));

        close.request(CloseMode::Abort);

        assert_eq!(close.while_open(|| 1), None);
    }

    #[test]
    fn a_revocation_replaces_a_graceful_close_and_only_a_first_one_owes_a_transfer_cancel() {
        for is_graceful_first in [false, true] {
            let close = close_signal();
            if is_graceful_first {
                close.request(CloseMode::Graceful(None));
            }

            close.request(CloseMode::Revocation);

            assert!(matches!(close.mode(), Some(CloseMode::Revocation)));
            assert_eq!(close.is_transfer_cancel_due(), !is_graceful_first);
        }
    }
}
