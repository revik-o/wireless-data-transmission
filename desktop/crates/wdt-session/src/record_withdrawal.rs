use tokio::sync::broadcast::{self, error::RecvError};
use wdt_protocol::ErrorCode;

use crate::{CloseSignal, DisplacementSignal, SessionDisplacement, SessionEndReason, SessionStanding, TrustRevocation};

#[derive(Clone, bon::Builder)]
pub(crate) struct RecordWithdrawal {
    standing: SessionStanding,
    displacement: Option<DisplacementSignal>,
    close: CloseSignal,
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
        self.close
            .is_asked_by_owner()
            .then_some(SessionEndReason::ClosedLocally)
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
            () = Self::trust_removed(revocations, &self.standing) => {
                SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer)
            }
            displacement = Self::displaced(&mut self.displacement) => Self::reason_of_displacement(displacement),
            () = self.close.requested() => SessionEndReason::ClosedLocally,
        };
        self.reason().unwrap_or(woken_by)
    }

    async fn trust_removed(revocations: &mut broadcast::Receiver<TrustRevocation>, standing: &SessionStanding) {
        loop {
            if matches!(revocations.recv().await, Err(RecvError::Closed)) {
                std::future::pending::<()>().await;
            }
            if standing.is_lost() {
                return;
            }
        }
    }

    async fn displaced(displacement: &mut Option<DisplacementSignal>) -> SessionDisplacement {
        match displacement {
            Some(signal) => signal.displaced().await,
            None => std::future::pending().await,
        }
    }
}
