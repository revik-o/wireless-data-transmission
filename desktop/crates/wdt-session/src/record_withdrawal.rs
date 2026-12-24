use tokio::sync::broadcast::{self, error::RecvError};
use tokio::sync::watch;
use wdt_protocol::ErrorCode;

use crate::{DisplacementSignal, SessionDisplacement, SessionEndReason, SessionStanding, TrustRevocation};

#[derive(Clone, bon::Builder)]
pub(crate) struct RecordWithdrawal {
    standing: SessionStanding,
    displacement: Option<DisplacementSignal>,
    close_request: watch::Receiver<bool>,
}

impl RecordWithdrawal {
    pub(crate) fn reason(&self) -> Option<SessionEndReason> {
        let untrusted = || SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer);
        if let Some(displacement) = self.displacement.as_ref().and_then(DisplacementSignal::try_displaced) {
            return Some(Self::reason_of_displacement(displacement));
        }
        if self.standing.is_lost() {
            return Some(untrusted());
        }
        self.is_close_requested().then_some(SessionEndReason::ClosedLocally)
    }

    pub(crate) fn is_close_requested(&self) -> bool {
        *self.close_request.borrow()
    }

    pub(crate) fn reason_of_displacement(displacement: SessionDisplacement) -> SessionEndReason {
        match displacement {
            SessionDisplacement::Superseded => SessionEndReason::Superseded,
            SessionDisplacement::DuplicateSession => SessionEndReason::RefusedLocally(ErrorCode::DuplicateSession),
        }
    }

    pub(crate) async fn occurred(
        &mut self,
        revocations: &mut broadcast::Receiver<TrustRevocation>,
    ) -> SessionEndReason {
        let woken_by = tokio::select! {
            biased;
            () = Self::trust_revoked(revocations, &self.standing) => {
                SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer)
            }
            displacement = Self::displaced(&mut self.displacement) => Self::reason_of_displacement(displacement),
            () = Self::close_requested(&mut self.close_request) => SessionEndReason::ClosedLocally,
        };
        self.reason().unwrap_or(woken_by)
    }

    async fn trust_revoked(revocations: &mut broadcast::Receiver<TrustRevocation>, standing: &SessionStanding) {
        loop {
            match revocations.recv().await {
                Ok(revocation) if revocation.applies_to(standing.remote_fingerprint()) => return,
                Err(RecvError::Lagged(_)) if standing.is_lost() => return,
                Ok(_) | Err(RecvError::Lagged(_)) => {}
                Err(RecvError::Closed) => std::future::pending::<()>().await,
            }
        }
    }

    async fn displaced(displacement: &mut Option<DisplacementSignal>) -> SessionDisplacement {
        match displacement {
            Some(signal) => signal.displaced().await,
            None => std::future::pending().await,
        }
    }

    async fn close_requested(close_request: &mut watch::Receiver<bool>) {
        let _ = close_request.wait_for(|is_requested| *is_requested).await;
    }
}
