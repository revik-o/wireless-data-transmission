use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll, ready};

use tokio::sync::{mpsc, oneshot};
use tokio_stream::Stream;

use crate::{
    AdmissionPermit, CloseMode, CloseSignal, RecordWithdrawal, SessionBinding, SessionEndReason, SessionInbound,
    TransportFailure,
};

#[derive(bon::Builder)]
#[builder(start_fn(vis = "pub(crate)"))]
pub struct SessionInboundStream {
    records: mpsc::Receiver<SessionInbound>,
    end: Option<oneshot::Receiver<SessionEndReason>>,
    withdrawal: RecordWithdrawal,
    close: CloseSignal,
    binding: SessionBinding,
    admission_permit: Option<AdmissionPermit>,
}

impl Stream for SessionInboundStream {
    type Item = SessionInbound;

    fn poll_next(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Option<SessionInbound>> {
        while let Some(record) = ready!(self.records.poll_recv(context)) {
            if self.withdrawal.reason().is_none() {
                return Poll::Ready(Some(record));
            }
        }
        let Some(end) = self.end.as_mut() else {
            return Poll::Ready(None);
        };
        let reason = ready!(Pin::new(end).poll(context));
        self.end = None;
        let reason = reason.unwrap_or_else(|_| {
            self.close.request(CloseMode::Abort);
            SessionEndReason::Failed(TransportFailure::Unexpected)
        });
        self.admission_permit = None;
        Poll::Ready(Some(SessionInbound::Ended(reason)))
    }
}

impl Drop for SessionInboundStream {
    fn drop(&mut self) {
        if self.admission_permit.is_some() {
            self.binding.release_registration();
            self.close.request(CloseMode::Graceful(None));
        }
    }
}
